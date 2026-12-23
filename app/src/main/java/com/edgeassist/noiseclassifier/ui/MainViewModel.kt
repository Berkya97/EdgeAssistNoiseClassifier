package com.edgeassist.noiseclassifier.ui

import android.app.Application
import android.os.Build
import android.util.Log
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.edgeassist.noiseclassifier.BuildConfig
import com.edgeassist.noiseclassifier.adaptive.AdaptiveDecisionEngine
import com.edgeassist.noiseclassifier.adaptive.CpuLoadGenerator
import com.edgeassist.noiseclassifier.adaptive.CpuMonitor
import com.edgeassist.noiseclassifier.audio.AudioRecorder
import com.edgeassist.noiseclassifier.config.CloudPath
import com.edgeassist.noiseclassifier.config.ConfigStore
import com.edgeassist.noiseclassifier.config.ExperimentConfig
import com.edgeassist.noiseclassifier.data.model.ClassificationMode
import com.edgeassist.noiseclassifier.data.model.InferenceResult
import com.edgeassist.noiseclassifier.data.repository.InferenceRepository
import com.edgeassist.noiseclassifier.metrics.MetricsLogger
import com.edgeassist.noiseclassifier.metrics.RunLogger
import com.edgeassist.noiseclassifier.metrics.SessionLogger
import com.edgeassist.noiseclassifier.ml.MelSpectrogramExtractor
import com.edgeassist.noiseclassifier.ml.TFLiteClassifier
import com.edgeassist.noiseclassifier.ml.TemporalDecisionLayer
import com.edgeassist.noiseclassifier.ml.TemporalDecisionLayer.Companion.LABEL_SILENCE
import com.edgeassist.noiseclassifier.ml.TemporalDecisionLayer.Companion.LABEL_UNKNOWN
import com.edgeassist.noiseclassifier.network.CloudApiClient
import com.google.gson.JsonArray
import com.google.gson.JsonNull
import com.google.gson.JsonObject
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import java.security.MessageDigest

class MainViewModel(application: Application) : AndroidViewModel(application) {

    companion object {
        private const val TAG = "NoiseClassifier"
        private const val DEBUG_LOGS = false
        private const val WINDOW_SECONDS = 1f
        private const val STRIDE_SECONDS = 0.25f
    }

    private val audioRecorder = AudioRecorder(
        windowSeconds = WINDOW_SECONDS,
        strideSeconds = STRIDE_SECONDS
    )
    private val melExtractor = MelSpectrogramExtractor(enableDebugLogs = DEBUG_LOGS)
    private val tfliteClassifier = TFLiteClassifier(application, enableDebugLogs = DEBUG_LOGS)
    private val cloudApiClient = CloudApiClient()
    private val cpuLoad = CpuLoadGenerator()
    private val configStore = ConfigStore(application)
    /** RTT ölçümünün yeri (arka plan ya da karar anı) ayar dosyasından gelir: [reloadConfig]. */
    private val adaptiveEngine = AdaptiveDecisionEngine(application, cloudApiClient)

    private lateinit var repository: InferenceRepository

    private val _isRecording = MutableStateFlow(false)
    val isRecording: StateFlow<Boolean> = _isRecording.asStateFlow()

    private val _selectedMode = MutableStateFlow(ClassificationMode.EDGE)
    val selectedMode: StateFlow<ClassificationMode> = _selectedMode.asStateFlow()

    private val _latestResult = MutableStateFlow<InferenceResult?>(null)
    val latestResult: StateFlow<InferenceResult?> = _latestResult.asStateFlow()

    private val _isProcessing = MutableStateFlow(false)
    val isProcessing: StateFlow<Boolean> = _isProcessing.asStateFlow()

    private val _inferenceCount = MutableStateFlow(0)
    val inferenceCount: StateFlow<Int> = _inferenceCount.asStateFlow()

    private val _logFileName = MutableStateFlow("")
    val logFileName: StateFlow<String> = _logFileName.asStateFlow()

    private val _lastSessionSummary = MutableStateFlow<SessionLogger.SessionSummary?>(null)
    val lastSessionSummary: StateFlow<SessionLogger.SessionSummary?> = _lastSessionSummary.asStateFlow()

    private val _config = MutableStateFlow(ExperimentConfig())
    /** Ayar dosyasındaki değerler; her kaydın başında dosyadan yeniden okunur. */
    val config: StateFlow<ExperimentConfig> = _config.asStateFlow()

    private val _configError = MutableStateFlow<String?>(null)
    /** Ayar dosyası geçersizse açıklaması; bu durumda kayıt başlatılmaz. */
    val configError: StateFlow<String?> = _configError.asStateFlow()

    private var recordingJob: Job? = null
    @Volatile private var sessionId: Long = -1L

    /** Uygulamadaki model dosyasının özeti (run.json için). */
    private val modelSha256: String by lazy {
        application.assets.open("model.tflite").use { input ->
            MessageDigest.getInstance("SHA-256").digest(input.readBytes()).joinToString("") { "%02x".format(it) }
        }
    }

    init {
        reloadConfig()
        MetricsLogger.init(application)
        _logFileName.value = MetricsLogger.getCurrentLogName()
        tfliteClassifier.initialize()
        val temporalLayer = TemporalDecisionLayer(
            labels = tfliteClassifier.getLabels(),
            historySize = 4,
            minWinsToShow = 1,
            baseConfidenceThreshold = 0.25f,
            entropyCoeff = 0.03f,
            entropyThresholdHigh = 2.25f,
            marginThresholdLow = 0.03f,
            uncertainPersistenceFrames = 2,
            stickinessDelta = 0.03f,
            silenceThresholdRms = 0.0003f,
            silenceThresholdMel = -65f,
            enableDebugLogs = DEBUG_LOGS
        )
        repository = InferenceRepository(
            melExtractor, tfliteClassifier, cloudApiClient, adaptiveEngine, temporalLayer
        )
        // Oturum tüketimi akım örneklerinden hesaplanır (1 sn'de bir örnek).
        adaptiveEngine.currentSampleListener = SessionLogger::recordCurrentSample
    }

    fun setMode(mode: ClassificationMode) {
        val wasRecording = _isRecording.value
        val previousMode = _selectedMode.value
        _selectedMode.value = mode
        Log.d(TAG, "Mode changed to: $mode")

        // Kayıt devam ediyorsa: mevcut oturumu bitir, yeni modla yeni oturum başlat.
        if (wasRecording && previousMode != mode) {
            val ctx = getApplication<Application>().applicationContext
            val summary = SessionLogger.endSession(ctx)
            if (summary != null) _lastSessionSummary.value = summary
            RunLogger.end(System.currentTimeMillis(), _inferenceCount.value)
            sessionId = SessionLogger.startSession(ctx, mode.name.lowercase())
            startRunLog(mode)
            // Ping yalnızca uyarlanabilir modda atılır; mod değişince ölçümleri yeniden başlat.
            adaptiveEngine.startMonitoring(pingEnabled = mode == ClassificationMode.ADAPTIVE)
        }
    }

    /** Ayar dosyasını okur. Dosya geçersizse eldeki ayarlar değişmez ve [configError] dolar. */
    fun reloadConfig(): Boolean = try {
        val c = configStore.load()
        _config.value = c
        _configError.value = null
        cloudApiClient.baseUrl = c.serverUrl
        adaptiveEngine.rules = c.rules
        adaptiveEngine.asyncProbing = c.asyncProbing
        true
    } catch (e: Exception) {
        Log.e(TAG, "Config invalid: ${e.message}")
        _configError.value = e.message ?: e.javaClass.simpleName
        false
    }

    /** Arayüzden değişiklik: önce dosyadaki güncel hali okunur (elle değiştirilmiş kurallar ezilmesin). */
    private fun updateConfig(change: (ExperimentConfig) -> ExperimentConfig) {
        if (_isRecording.value || !reloadConfig()) return
        configStore.save(change(_config.value))
        reloadConfig()
    }

    fun setCloudPath(path: CloudPath) = updateConfig { it.copy(cloudPath = path) }

    fun setLoad(threads: Int, dutyPercent: Int) = updateConfig {
        it.copy(
            loadThreads = threads.coerceIn(0, ExperimentConfig.MAX_LOAD_THREADS),
            loadDutyPercent = dutyPercent.coerceIn(1, 100)
        )
    }

    /** Kaydın koşullarını run_<oturum>.json dosyasına yazar; sunucu bilgisi gelince eklenir. */
    private fun startRunLog(mode: ClassificationMode) {
        val id = sessionId
        val c = _config.value
        val ctx = getApplication<Application>().applicationContext
        RunLogger.start(ctx, id, JsonObject().apply {
            addProperty("session_id", id)
            addProperty("mode", mode.name.lowercase())
            addProperty("inference_log", MetricsLogger.getCurrentLogName())
            add("config", c.toJson())
            addProperty("rules_id", c.rules.id)
            addProperty("async_probing", c.asyncProbing)
            add("device", JsonObject().apply {
                addProperty("manufacturer", Build.MANUFACTURER)
                addProperty("model", Build.MODEL)
                addProperty("android", Build.VERSION.RELEASE)
                addProperty("sdk", Build.VERSION.SDK_INT)
                addProperty("cores", Runtime.getRuntime().availableProcessors())
            })
            addProperty("app_version", BuildConfig.VERSION_NAME)
            addProperty("phone_model_sha256", modelSha256)
            add("pipeline", JsonObject().apply {
                addProperty("sample_rate", AudioRecorder.SAMPLE_RATE)
                addProperty("window_seconds", WINDOW_SECONDS)
                addProperty("stride_seconds", STRIDE_SECONDS)
                addProperty("silence_gate", "rms < ${InferenceRepository.SILENCE_RMS_THRESHOLD}")
                addProperty("cpu_pressure_sample_interval_ms", CpuMonitor.SAMPLE_INTERVAL_MS)
                addProperty("cpu_pressure_samples", CpuMonitor.WINDOW)
                addProperty("rtt_probe_interval_ms", AdaptiveDecisionEngine.RTT_PROBE_INTERVAL_MS)
                addProperty("rtt_max_age_ms", AdaptiveDecisionEngine.RTT_MAX_AGE_MS)
                addProperty("battery_probe_interval_ms", AdaptiveDecisionEngine.BATTERY_PROBE_INTERVAL_MS)
            })
        })
        viewModelScope.launch(Dispatchers.IO) {
            RunLogger.put(id, "server", cloudApiClient.info() ?: JsonNull.INSTANCE)
        }
    }

    fun toggleRecording() {
        if (_isRecording.value) {
            stopRecording()
        } else {
            startRecording()
        }
    }

    private fun startRecording() {
        if (_isRecording.value) return
        if (!reloadConfig()) return         // geçersiz ayarla kayıt başlatılmaz
        val runConfig = _config.value

        _isRecording.value = true
        _inferenceCount.value = 0
        _lastSessionSummary.value = null
        repository.resetTemporalLayer()
        sessionId = SessionLogger.startSession(
            getApplication<Application>().applicationContext,
            _selectedMode.value.name.lowercase()
        )
        startRunLog(_selectedMode.value)
        // Yük programı varsa her geçiş run_<oturum>.json dosyasına yazılır (planlanan ve gerçekleşen an).
        val loadSteps = mutableListOf<JsonObject>()     // yalnızca program iş parçacığından kullanılır
        cpuLoad.start(runConfig.loadThreads, runConfig.loadDutyPercent, runConfig.loadSchedule) { tr ->
            loadSteps += JsonObject().apply {
                addProperty("index", tr.index)
                addProperty("threads", tr.level.threads)
                addProperty("duty_percent", tr.level.dutyPercent)
                addProperty("planned_offset_ms", tr.plannedOffsetMs)
                addProperty("actual_offset_ms", tr.actualOffsetMs)
                addProperty("timestamp", tr.wallMs)
            }
            RunLogger.put(sessionId, "load_steps", JsonArray().apply { loadSteps.forEach { add(it) } })
        }
        adaptiveEngine.startMonitoring(
            pingEnabled = _selectedMode.value == ClassificationMode.ADAPTIVE
        )
        Log.d(TAG, "Starting recording (overlapping stride=${STRIDE_SECONDS}s)...")

        recordingJob = viewModelScope.launch(Dispatchers.Default) {
            audioRecorder.audioFlow().collect { window ->
                if (!_isRecording.value) return@collect
                if (window.index == 0L) {
                    RunLogger.put(sessionId, "audio", JsonObject().apply {
                        addProperty("source", audioRecorder.activeSource)
                        addProperty("sample_rate", audioRecorder.activeSampleRate)
                    })
                }

                _isProcessing.value = true
                try {
                    val mode = _selectedMode.value
                    val load = cpuLoad.level          // pencere işlenmeye başlarken geçerli yük düzeyi
                    val result = repository.classify(mode, window, runConfig.cloudPath, sessionId)
                    _latestResult.value = result
                    _inferenceCount.value += 1

                    logMetricRecord(mode, result, load)

                    SessionLogger.recordInference(
                        totalMs = result.totalLatencyMs,
                        inferenceMs = result.inferenceTimeMs,
                        networkMs = result.networkMs,
                        bytesSent = result.bytesSent.toLong(),
                        bytesReceived = result.bytesReceived.toLong(),
                        isSilence = result.label == LABEL_SILENCE
                    )

                    Log.d(TAG, "Inference #${_inferenceCount.value}: ${result.label} (${(result.confidence * 100).toInt()}%) in ${result.totalLatencyMs}ms")
                } catch (e: Exception) {
                    Log.e(TAG, "Inference pipeline error: ${e.message}", e)
                } finally {
                    _isProcessing.value = false
                }
            }
        }
    }

    private fun stopRecording() {
        _isRecording.value = false
        recordingJob?.cancel()
        recordingJob = null
        audioRecorder.stop()
        cpuLoad.stop()
        adaptiveEngine.stopMonitoring()
        repository.resetTemporalLayer()
        _isProcessing.value = false
        val summary = SessionLogger.endSession(getApplication<Application>().applicationContext)
        if (summary != null) _lastSessionSummary.value = summary
        RunLogger.end(System.currentTimeMillis(), _inferenceCount.value)
        // Log 5 satırda bir diske yazılır; kayıt durunca bellekte kalan satırları da yaz.
        MetricsLogger.flush()
        Log.d(TAG, "Recording stopped. Total inferences: ${_inferenceCount.value}")
    }

    private fun logMetricRecord(selectedMode: ClassificationMode, result: InferenceResult, load: CpuLoadGenerator.Level) {
        try {
            val ctx = getApplication<Application>().applicationContext
            val debug = result.debugFrame
            val isSilence = result.label == LABEL_SILENCE
            val isUnknown = result.label == LABEL_UNKNOWN
            val decision = result.decision
            val telemetry = adaptiveEngine.snapshot()

            // Karar sütunu yalnızca gerçekten karar verilen pencerelerde dolar. Sessizlik
            // kapısının elediği pencerelerde karar verilmez ve çıkarım yapılmaz; bunlar
            // "edge" olarak sayılmamalıdır (önceki sürümde öyle sayılıyordu).
            val adaptiveDecision: String? =
                if (selectedMode == ClassificationMode.ADAPTIVE && decision != null) {
                    if (decision.mode == ClassificationMode.CLOUD) "cloud" else "edge"
                } else null

            // Çıkarımın gerçekte yapıldığı yer (cloud başarısız olup cihaza düşüldüyse "edge").
            val path = when {
                result.inferenceSkipped -> "none"
                result.modeUsed == ClassificationMode.CLOUD && !result.cloudFallback ->
                    (result.cloudPath ?: CloudPath.MEL).logPath
                else -> "edge"
            }

            // Uyarlanabilir modda kararın dayandığı RTT; diğer durumlarda son ölçüm (varsa).
            val decisionRtt = decision?.metrics?.rttMs?.takeIf { it != Long.MAX_VALUE }
            val rttMs: Long? = if (decision != null) decisionRtt else telemetry.rttMs
            val rttAgeMs: Long? = if (decision != null) {
                decision.metrics.rttAgeMs.takeIf { it >= 0L }
            } else telemetry.rttAgeMs

            val rawPrediction = debug?.rawLabel ?: result.label
            val entropy = debug?.entropy

            val record = MetricsLogger.MetricRecord(
                timestamp = System.currentTimeMillis(),
                mode = selectedMode.name.lowercase(),
                adaptiveDecision = adaptiveDecision,
                totalLatencyMs = result.totalLatencyMs,
                melExtractionMs = result.melExtractionMs,
                inferenceMs = result.inferenceTimeMs,
                networkMs = result.networkMs,
                rttMs = rttMs,
                bytesSent = result.bytesSent.toLong(),
                bytesReceived = result.bytesReceived.toLong(),
                batteryPercent = MetricsLogger.getCurrentBatteryPercent(ctx),
                networkType = MetricsLogger.getNetworkType(ctx),
                prediction = result.label,
                rawPrediction = rawPrediction,
                confidence = result.confidence,
                entropy = entropy,
                isSilence = isSilence,
                isUnknown = isUnknown,
                path = path,
                adaptiveReason = decision?.reason,
                decisionMicros = decision?.decisionMicros,
                rttAgeMs = rttAgeMs,
                cpuPressurePercent = telemetry.cpuPressurePercent,
                processCpuPercent = telemetry.processCpuPercent,
                chargeCounterUah = telemetry.chargeCounterUah,
                currentNowUa = telemetry.currentNowUa,
                batteryVoltageMv = telemetry.batteryVoltageMv,
                batteryTempC = telemetry.batteryTempC,
                cloudFallback = result.cloudFallback,
                sessionId = sessionId,
                windowIndex = result.windowIndex,
                queueMs = result.queueMs,
                rms = result.rms,
                serverPreprocessMs = result.serverTimings?.preprocessMs,
                serverModelMs = result.serverTimings?.modelMs,
                serverQueueMs = result.serverTimings?.queueMs,
                serverHandlerMs = result.serverTimings?.handlerMs,
                audioCheck = result.serverTimings?.audioCheck,
                cloudFailedMs = result.cloudFailedMs,
                cpuProbeMs = result.cpuProbeMs,
                cpuPressureSamples = CpuMonitor.sampleCount(),
                loadThreads = load.threads,
                loadDutyPercent = load.dutyPercent,
                rulesId = adaptiveEngine.rules.id
            )
            MetricsLogger.log(record)
            // Kayıt durdurulurken işlenmekte olan pencerenin satırı, durdurma anındaki
            // flush'tan sonra yazılabilir; o da bellekte kalmasın.
            if (!_isRecording.value) MetricsLogger.flush()
        } catch (e: Exception) {
            Log.w(TAG, "logMetricRecord failed: ${e.message}")
        }
    }

    override fun onCleared() {
        super.onCleared()
        stopRecording()
        tfliteClassifier.close()
        MetricsLogger.close()
        Log.d(TAG, "ViewModel cleared, resources released")
    }
}

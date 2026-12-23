# Sunucu modelini ekran kartında eğitmek için ortam (YAPILACAKLAR 4. bölüm).
#
# Taban: resmi TensorFlow 2.18.0 GPU imajı (CUDA ve cuDNN imajın içinde gelir; Windows'a kurulmaz).
# Telefon modelinin resmi koşusu TensorFlow 2.18.0 / Keras 3.6.0 ile yapıldı; Keras burada aynı
# sürüme sabitlenir. train.py modül düzeyinde pandas ve librosa'yı içe aktardığı için ikisi de
# kurulur (eğitim sırasında ses okunmaz; özellikler cache_10fold_v2/ içinden gelir).
# TensorFlow ile gelen numpy sürümü kısıt dosyasıyla korunur.
#
# Derleme (proje kökünden):
#   docker build -t edgeassist-tf-gpu:2.18.0 docker/gpu
FROM tensorflow/tensorflow:2.18.0-gpu

# Resmi 2.18.0-gpu imajı cuDNN 8.9 ile gelir (libcudnn.so.8), oysa TensorFlow 2.18.0 cuDNN 9 ister
# (libcudnn.so.9); bu hâliyle TensorFlow "Cannot dlopen some GPU libraries" deyip ekran kartını
# kaydetmez. Eksik olan tek kitaplık budur; NVIDIA'nın PyPI'daki cuDNN paketi, TensorFlow 2.18.0'ın
# kendi [and-cuda] bağımlılığındaki sürümle (9.3.0.75) eklenir. --no-deps: imajdaki CUDA 12.3
# çalışma zamanı kitaplıkları (cuBLAS vb.) kullanılmaya devam eder.
RUN pip install --no-cache-dir --no-deps nvidia-cudnn-cu12==9.3.0.75
ENV LD_LIBRARY_PATH=/usr/local/lib/python3.11/dist-packages/nvidia/cudnn/lib:${LD_LIBRARY_PATH}

RUN python -c "import numpy; print('numpy==' + numpy.__version__)" > /constraints.txt \
 && echo "tensorflow==2.18.0" >> /constraints.txt \
 && pip install --no-cache-dir -c /constraints.txt \
        keras==3.6.0 pandas==2.2.3 librosa==0.10.2.post1 \
 && pip freeze > /pip_freeze.txt

ENV PYTHONIOENCODING=utf-8 \
    PYTHONDONTWRITEBYTECODE=1 \
    TF_CPP_MIN_LOG_LEVEL=1

WORKDIR /work

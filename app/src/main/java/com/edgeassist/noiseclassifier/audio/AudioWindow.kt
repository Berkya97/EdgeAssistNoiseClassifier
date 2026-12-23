package com.edgeassist.noiseclassifier.audio

/**
 * Tek bir ses penceresi (1 sn, 16 kHz, PCM16).
 *
 * @param index kayıt içindeki sıra numarası (0'dan; sessiz pencereler dahil)
 * @param capturedAtNs son örneğin AudioRecord'dan okunduğu an ([System.nanoTime]); işlenmeye
 *        başlayana kadar geçen süre log'a queue_ms olarak yazılır. AudioRecord'un kendi
 *        tamponundaki bekleme bu süreye dahil değildir.
 */
class AudioWindow(val samples: ShortArray, val index: Long, val capturedAtNs: Long)

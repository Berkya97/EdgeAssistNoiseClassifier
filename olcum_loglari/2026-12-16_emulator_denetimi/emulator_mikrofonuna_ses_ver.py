"""Emülatörün mikrofonuna WAV verir (injectAudio). Protobuf iletileri elle kodlanır."""
import sys, glob, os, wave, time, grpc
def vi(n):
    o = b""
    while True:
        b = n & 0x7f; n >>= 7
        o += bytes([b | (0x80 if n else 0)])
        if not n: return o
def ld(tag, b): return vi(tag << 3 | 2) + vi(len(b)) + b
port, path = sys.argv[1], sys.argv[2]; MODE = int(sys.argv[4]) if len(sys.argv) > 4 else 1
ini = max(glob.glob(os.path.join(os.environ["LOCALAPPDATA"], "Temp", "avd", "running", "pid_*.ini")), key=os.path.getmtime)
tok = dict(l.strip().split("=", 1) for l in open(ini) if "=" in l)["grpc.token"]
w = wave.open(path); sr, ch = w.getframerate(), w.getnchannels(); assert w.getsampwidth() == 2
fmt = vi(1 << 3) + vi(sr) + vi(2 << 3) + vi(ch - 1) + vi(3 << 3) + vi(1)
def gen():
    n = sr // 50
    while True:
        b = w.readframes(n)
        if not b: return
        yield ld(1, fmt) + vi(2 << 3) + vi(int(time.time() * 1e6)) + ld(3, b)
with grpc.insecure_channel("127.0.0.1:" + port) as c:
    f = c.stream_unary("/android.emulation.control.EmulatorController/injectAudio",
                       request_serializer=lambda b: b, response_deserializer=lambda b: b)
    t = time.time(); f(gen(), metadata=[("authorization", "Bearer " + tok)], timeout=float(sys.argv[3]))
    print("verildi: %.1f sn ses, %.1f sn sürdü" % (w.getnframes() / sr, time.time() - t))

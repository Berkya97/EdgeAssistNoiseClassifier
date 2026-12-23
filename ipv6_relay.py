"""Sunucuyu IPv6 üzerinden erişilebilir kılan aktarıcı (7.4, mobil veri kayıtları için).

    python ipv6_relay.py [--port 8000] [--target 127.0.0.1:8000] [--log olcum_loglari/<...>/ipv6_baglantilar.csv]

server.py yalnızca IPv4'te (0.0.0.0) dinler. Bu betik aynı portu IPv6'da ([::], yalnızca IPv6) dinler ve gelen her TCP
bağlantısını olduğu gibi yerel sunucuya aktarır; server.py değişmez, ölçüm betiği sunucuyla 127.0.0.1 üzerinden konuşmayı
sürdürür. Sunucuda kimlik doğrulama yoktur: aktarıcı yalnızca mobil veri kayıtları sırasında çalıştırılır, sonra durdurulur.
Her bağlantının karşı adresi, süresi ve bayt sayıları yazılır (beklenmeyen bir adres görülürse fark edilsin diye).
"""
import argparse
import asyncio
import socket
import time
from pathlib import Path


async def pump(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> int:
    n = 0
    try:
        while data := await reader.read(65536):
            writer.write(data)
            await writer.drain()
            n += len(data)
    except (ConnectionError, asyncio.CancelledError, OSError):
        pass
    finally:
        try:
            writer.close()
        except Exception:
            pass
    return n


async def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--target", default="127.0.0.1:8000")
    ap.add_argument("--log", type=Path)
    a = ap.parse_args()
    th, tp = a.target.rsplit(":", 1)
    if a.log:
        a.log.parent.mkdir(parents=True, exist_ok=True)
        if not a.log.exists():
            a.log.write_text("start_ms,peer,duration_ms,bytes_in,bytes_out\n", encoding="utf-8")
    seen: dict[str, int] = {}

    async def handle(cr: asyncio.StreamReader, cw: asyncio.StreamWriter) -> None:
        peer = cw.get_extra_info("peername")[0]
        t0 = time.time()
        sock = cw.get_extra_info("socket")
        if sock is not None:
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        try:
            sr, sw = await asyncio.open_connection(th, int(tp))
        except OSError as e:
            print(f"[relay] hedefe bağlanılamadı: {e}", flush=True)
            cw.close()
            return
        sw.get_extra_info("socket").setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        if peer not in seen:
            print(f"[relay] yeni adres: {peer}", flush=True)
        seen[peer] = seen.get(peer, 0) + 1
        n_in, n_out = await asyncio.gather(pump(cr, sw), pump(sr, cw))
        if a.log:
            with a.log.open("a", encoding="utf-8") as f:
                f.write(f"{int(t0 * 1000)},{peer},{(time.time() - t0) * 1000:.1f},{n_in},{n_out}\n")

    sock = socket.socket(socket.AF_INET6, socket.SOCK_STREAM)
    sock.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 1)
    sock.bind(("::", a.port))
    server = await asyncio.start_server(handle, sock=sock)
    print(f"[relay] [::]:{a.port} -> {a.target}", flush=True)
    async with server:
        await server.serve_forever()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass

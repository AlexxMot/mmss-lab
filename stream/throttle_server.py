"""Локальний HTTP-сервер з обмеженням смуги й затримки — профілі мережі П1–П3.

Замінює обмеження мережі у вкладці Network DevTools: смуга (download) спільна
для всіх з’єднань (як одна ланка), затримка додається до кожного запиту.
Кеш вимкнено (Cache-Control: no-store), як «Disable cache» у DevTools.

Запуск з кореня репозиторію:
    python stream/throttle_server.py --down 1600 --latency 150   # П2
Далі відкрити http://127.0.0.1:8800/player.html
"""
import argparse
import functools
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

CHUNK = 4096                      # байт за одну порцію надсилання


class Link:
    """Спільна ланка: не більше rate байт/с для всіх з’єднань разом."""

    def __init__(self, kbps):
        self.rate = kbps * 1000 / 8
        self.lock = threading.Lock()
        self.next_free = time.perf_counter()

    def send(self, wfile, data):
        for i in range(0, len(data), CHUNK):
            part = data[i:i + CHUNK]
            with self.lock:                       # черга на ланці
                start = max(self.next_free, time.perf_counter())
                self.next_free = start + len(part) / self.rate
            delay = self.next_free - time.perf_counter()
            if delay > 0:
                time.sleep(delay)
            wfile.write(part)


class Handler(SimpleHTTPRequestHandler):
    link = None
    latency = 0.0

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def copyfile(self, source, outputfile):
        self.link.send(outputfile, source.read())

    def do_GET(self):
        time.sleep(self.latency)                  # затримка запиту (RTT)
        super().do_GET()

    def log_message(self, *args):
        pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--down", type=int, required=True, help="смуга, кбіт/с")
    ap.add_argument("--latency", type=int, default=0, help="затримка, мс")
    ap.add_argument("--port", type=int, default=8800)
    a = ap.parse_args()
    Handler.link = Link(a.down)
    Handler.latency = a.latency / 1000
    handler = functools.partial(Handler, directory="stream")
    print(f"П: {a.down} кбіт/с, {a.latency} мс — http://127.0.0.1:{a.port}/player.html")
    ThreadingHTTPServer(("127.0.0.1", a.port), handler).serve_forever()


if __name__ == "__main__":
    main()

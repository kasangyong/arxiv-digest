"""로컬 미리보기: dist/를 http://127.0.0.1:8765 로 띄우고, N초마다 다시 빌드한다.

  python scripts/preview.py [--interval 300] [--no-open]

처리(enrich)가 도는 동안 켜두면 새로 정리된 논문이 주기적으로 반영된다. 브라우저에서 새로고침하면 된다.
"""
import argparse
import functools
import http.server
import shutil
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
TMP = ROOT / "dist_tmp"
PORT = 8765


def rebuild():
    r = subprocess.run([sys.executable, "-m", "sitegen.build", "--out", str(TMP)], cwd=ROOT,
                       capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        print("build failed:\n", r.stderr[-2000:], flush=True)
        return
    # Windows/OneDrive에서는 폴더 이름 바꾸기가 거부될 수 있어 내용을 덮어쓴다.
    try:
        shutil.copytree(TMP, DIST, dirs_exist_ok=True)
        print(time.strftime("%H:%M:%S"), r.stdout.strip(), flush=True)
    except OSError as e:
        print("copy failed (다음 주기에 재시도):", e, flush=True)


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--interval", type=int, default=300)
    ap.add_argument("--no-open", action="store_true")
    args = ap.parse_args()

    rebuild()
    handler = functools.partial(Handler, directory=str(DIST))

    class Server(http.server.ThreadingHTTPServer):
        def finish_request(self, request, client_address):
            # dist가 교체돼도 매 요청마다 현재 dist를 보도록
            self.RequestHandlerClass(request, client_address, self, directory=str(DIST))

    srv = Server(("127.0.0.1", PORT), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{PORT}/"
    print("preview:", url, flush=True)
    if not args.no_open:
        webbrowser.open(url)
    while True:
        time.sleep(args.interval)
        try:
            rebuild()
        except Exception as e:  # 미리보기 서버는 계속 살아 있어야 한다
            print("rebuild error:", e, flush=True)


if __name__ == "__main__":
    main()

"""로컬 미리보기: http://127.0.0.1:8765 로 사이트를 띄우고, N초마다 다시 빌드한다.

  python scripts/preview.py [--interval 300] [--no-open]

빌드는 OneDrive 밖(%LOCALAPPDATA%/arxiv-digest-preview/build-<시각>)의 새 폴더에 통째로 하고,
끝나면 서빙할 폴더만 한 번에 바꾼다. 예전처럼 dist/에 덮어쓰면 복사 중이거나 OneDrive가
파일을 동기화하느라 잠근 순간에 CSS·데이터 요청이 실패할 수 있었다.
"""
import argparse
import http.server
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = Path(os.environ.get("LOCALAPPDATA") or tempfile.gettempdir()) / "arxiv-digest-preview"
PORT = 8765
KEEP_OLD_SECONDS = 120  # 이전 빌드를 보던 요청이 끝날 시간을 준 뒤 지운다

current = None  # 지금 서빙 중인 빌드 폴더
lock = threading.Lock()


def rebuild():
    global current
    out = BASE / f"build-{time.strftime('%Y%m%d-%H%M%S')}"
    r = subprocess.run([sys.executable, "-m", "sitegen.build", "--out", str(out)], cwd=ROOT,
                       capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        print("build failed:\n", r.stderr[-2000:], flush=True)
        shutil.rmtree(out, ignore_errors=True)
        return False
    with lock:
        old, current = current, out
    print(time.strftime("%H:%M:%S"), r.stdout.strip(), flush=True)
    if old is not None:
        threading.Timer(KEEP_OLD_SECONDS, shutil.rmtree, args=(old,), kwargs={"ignore_errors": True}).start()
    return True


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


class Server(http.server.ThreadingHTTPServer):
    def finish_request(self, request, client_address):
        with lock:
            directory = str(current)
        Handler(request, client_address, self, directory=directory)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--interval", type=int, default=300)
    ap.add_argument("--no-open", action="store_true")
    args = ap.parse_args()

    BASE.mkdir(parents=True, exist_ok=True)
    for stale in BASE.glob("build-*"):  # 지난 실행이 남긴 폴더
        shutil.rmtree(stale, ignore_errors=True)
    if not rebuild():
        sys.exit(1)

    srv = Server(("127.0.0.1", PORT), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{PORT}/"
    print("preview:", url, "←", BASE, flush=True)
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

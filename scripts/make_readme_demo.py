"""README용 데모 GIF 녹화기.

  python scripts/make_readme_demo.py [--url https://kasangyong.github.io/arxiv-digest/]
  python scripts/make_readme_demo.py --dir dist     # 로컬 빌드로 녹화

실제 사이트를 Playwright(설치된 Chrome)로 열어 스크롤·분야 탭·논문·검색·시각화 순으로
움직이며 화면을 찍고, 브라우저 창 틀을 씌운 뒤 ffmpeg로 GIF를 만든다.
결과: docs/readme/demo.gif
필요: playwright, Pillow, ffmpeg (PATH)
"""
import argparse
import functools
import http.server
import threading
from urllib.parse import unquote
import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "readme" / "demo.gif"
VW, VH = 1280, 760          # 페이지 영역
BAR = 56                    # 창 윗부분(주소창)
OUT_W = 960                 # GIF 폭
FPS = 12
SITE = "https://kasangyong.github.io/arxiv-digest/"


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class Recorder:
    def __init__(self, page, tmp, shown_base):
        self.page, self.tmp, self.n = page, tmp, 0
        self.base, self.shown_base = page.url, shown_base

    def snap(self, hold=1):
        """지금 화면을 찍어 hold 프레임만큼 머문다."""
        shot = self.tmp / f"raw_{self.n:05d}.png"
        self.page.screenshot(path=str(shot))
        url = unquote(self.page.url.replace(self.base, self.shown_base, 1).split("://", 1)[-1])
        frame = chrome(Image.open(shot), url)
        for _ in range(hold):
            frame.save(self.tmp / f"f_{self.n:05d}.png")
            self.n += 1
        shot.unlink()

    def wait(self, sec):
        self.snap(round(sec * FPS))

    def scroll(self, dy, steps):
        for i in range(steps):
            # ease-in-out
            t0, t1 = i / steps, (i + 1) / steps
            ease = lambda t: t * t * (3 - 2 * t)
            self.page.mouse.wheel(0, dy * (ease(t1) - ease(t0)))
            self.page.wait_for_timeout(40)
            self.snap()


def _font(size):
    for name in ("malgun.ttf", "arial.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


FONT = _font(17)


def chrome(img, url):
    """페이지 스크린샷에 브라우저 창 틀을 씌운다."""
    W = img.width
    win = Image.new("RGB", (W, img.height + BAR), "#e9e9ec")
    d = ImageDraw.Draw(win)
    for i, c in enumerate(("#ff5f57", "#febc2e", "#28c840")):
        cx = 26 + i * 24
        d.ellipse((cx - 7, BAR / 2 - 7, cx + 7, BAR / 2 + 7), fill=c)
    d.rounded_rectangle((110, 12, W - 110, BAR - 12), radius=16, fill="#ffffff")
    d.text((W / 2, BAR / 2), url, font=FONT, fill="#555", anchor="mm")
    d.line((0, BAR - 1, W, BAR - 1), fill="#d4d4d8")
    win.paste(img, (0, BAR))
    return win


def record(url, tmp, shown_base):
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome")
        page = b.new_page(viewport={"width": VW, "height": VH})
        page.goto(url, wait_until="networkidle")
        r = Recorder(page, tmp, shown_base)

        # 1. 첫 화면 → 스크롤
        page.wait_for_timeout(800)
        r.wait(1.6)
        r.scroll(900, 24)
        r.wait(0.8)
        r.scroll(-900, 16)
        r.wait(0.4)

        # 2. 분야 탭
        page.locator(".chips a, .chips button").filter(has_text="AI 에이전트").first.click()
        page.wait_for_timeout(700)
        r.wait(1.6)

        # 3. 논문 하나 열기
        page.locator(".card .headline a").first.click()
        page.wait_for_load_state("networkidle")
        page.wait_for_timeout(600)
        r.wait(1.4)
        r.scroll(500, 14)
        r.wait(1.4)

        # 4. 검색
        q = page.locator("#q")
        q.click()
        r.wait(0.3)
        for ch in "환각":
            q.type(ch)
            r.wait(0.35)
        q.press("Enter")
        page.wait_for_load_state("networkidle")
        page.wait_for_timeout(1500)
        r.wait(2.0)
        r.scroll(400, 12)
        r.wait(1.0)

        # 5. 시각화
        page.locator('.main-nav a[data-nav="insights"]').click()
        page.wait_for_load_state("networkidle")
        page.wait_for_timeout(1200)
        r.wait(1.2)
        r.scroll(700, 20)
        r.wait(2.2)
        b.close()
    return r.n


def encode(tmp):
    pattern = str(tmp / "f_%05d.png")
    scale = f"scale={OUT_W}:-1:flags=lanczos"
    pal = tmp / "palette.png"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", pattern,
                    "-vf", f"{scale},palettegen=max_colors=128:stats_mode=diff", str(pal)], check=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", pattern, "-i", str(pal),
                    "-lavfi", f"{scale}[x];[x][1:v]paletteuse=dither=bayer:bayer_scale=5:diff_mode=rectangle",
                    "-loop", "0", str(OUT)], check=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=SITE)
    ap.add_argument("--dir", help="실제 사이트 대신 이 빌드 폴더를 로컬로 띄워 녹화 (주소창에는 실제 주소를 표시)")
    args = ap.parse_args()
    if not shutil.which("ffmpeg"):
        raise SystemExit("ffmpeg가 PATH에 없습니다.")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        if args.dir:
            handler = functools.partial(QuietHandler, directory=args.dir)
            srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            n = record(f"http://127.0.0.1:{srv.server_port}/", tmp, SITE)
            srv.shutdown()
        else:
            n = record(args.url, tmp, args.url)
        encode(tmp)
    print(f"{OUT.relative_to(ROOT)}  {n} frames  {n / FPS:.1f}s  {OUT.stat().st_size / 1024 / 1024:.1f} MB")


if __name__ == "__main__":
    main()

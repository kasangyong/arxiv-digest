"""README 맨 위 글자 로고(워드마크) SVG 생성기.

  python scripts/make_readme_art.py

README의 <img>로 넣은 SVG는 웹폰트를 불러오지 못하므로, 쓰는 글자만 잘라낸
폰트(woff2)를 SVG 안에 base64로 넣는다. 보는 사람 컴퓨터와 상관없이 같은 글씨체로 보인다.
GitHub 밝은/어두운 테마용으로 두 장을 만들고 README에서 <picture>로 고른다.
폰트(Noto Serif KR, OFL)는 처음 실행할 때 받아 캐시 폴더에 둔다.
필요: pip install fonttools brotli
"""
import base64
import io
import os
import tempfile
import urllib.request
from html import escape
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "readme"
CACHE = Path(os.environ.get("LOCALAPPDATA") or tempfile.gettempdir()) / "arxiv-digest-fonts"
FONT_NAME = "NotoSerifKR-Black.otf"
FONT_URL = "https://github.com/notofonts/noto-cjk/raw/main/Serif/SubsetOTF/KR/NotoSerifKR-Black.otf"

TITLE = "AI 논문 일보"
SIZE = 88
TEAL = "#1a7f64"
THEMES = {"light": ("#111111", TEAL), "dark": ("#f4f0e6", "#2fb38c")}


def font_path():
    p = CACHE / FONT_NAME
    if not p.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(FONT_URL, p)
    return p


def subset_face(path, text):
    opts = subset.Options()
    opts.flavor = "woff2"
    opts.name_IDs = []
    f = TTFont(path)
    s = subset.Subsetter(opts)
    s.populate(text=text)
    s.subset(f)
    buf = io.BytesIO()
    f.save(buf)
    b64 = base64.b64encode(buf.getvalue()).decode()
    return f'@font-face{{font-family:"Masthead";src:url(data:font/woff2;base64,{b64}) format("woff2");}}'


def text_width(path, text, size):
    f = TTFont(path)
    cmap, hmtx, upm = f.getBestCmap(), f["hmtx"], f["head"].unitsPerEm
    return sum(hmtx[cmap[ord(c)]][0] for c in text) * size / upm


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    path = font_path()
    face = subset_face(path, TITLE)
    tw = text_width(path, TITLE, SIZE)
    W, H = round(tw + 40), 120
    for theme, (ink, accent) in THEMES.items():
        svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">
<style>{face}
text {{ font-family: "Masthead", serif; font-weight: 900; }}
.dot {{ animation: blink 1.4s ease-in-out infinite; }}
@keyframes blink {{ 0%,100% {{ opacity: 1; }} 50% {{ opacity: .25; }} }}
</style>
<text x="0" y="{SIZE}" font-size="{SIZE}" fill="{ink}">{escape(TITLE)}</text>
<rect class="dot" x="{tw + 10:.1f}" y="{SIZE - 18}" width="18" height="18" fill="{accent}"/>
</svg>
'''
        (OUT / f"wordmark-{theme}.svg").write_text(svg, encoding="utf-8")
    for p in sorted(OUT.glob("wordmark-*.svg")):
        print(f"{p.name:22} {p.stat().st_size / 1024:5.1f} KB")


if __name__ == "__main__":
    main()

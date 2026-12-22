"""정적 사이트 빌드: data/enriched → dist/

  python -m sitegen.build [--out dist] [--no-search]

구조
  dist/*.html                    페이지 껍데기 (JS가 데이터를 불러와 그린다)
  dist/data/meta.json            분류표, 날짜 목록, 주간 통계, 다이제스트 목록
  dist/data/day/<dt>.json        그날 논문 전체 정보
  dist/data/topic/<중분류>/<YYYY-MM>.json   목록용 요약 항목 (월간 보기, 분야 페이지)
  dist/data/week/<YYYY-Www>.json  그 주 논문 목록용 요약 항목 (주간 보기)
  dist/data/digest/<week>.json   주간 다이제스트
  dist/pagefind/                 검색 인덱스
  dist/feed.xml, dist/feeds/<대분류>.xml   Atom 피드 (최신 100편 / 분야별 50편)
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from collections import Counter, defaultdict
from pathlib import Path

from html import escape as html_escape
from xml.sax.saxutils import escape as xml_escape

from jinja2 import Environment, FileSystemLoader

from pipeline import config, store
from pipeline.digest import iso_week, week_range
from pipeline.taxonomy import MAJORS, MINORS, TAXONOMY_VERSION
from sitegen.terms import fix_record
from sitegen.viz import KeywordIndex, build_viz

HERE = Path(__file__).resolve().parent
PAGES = {
    "index.html": ("home", "arXiv 논문 한국어 정리"),
    "c.html": ("category", "분야별 논문"),
    "d.html": ("day", "날짜별 논문"),
    "p.html": ("paper", "논문"),
    "w.html": ("weekly", "주간 다이제스트"),
    "insights.html": ("insights", "시각화"),
    "search.html": ("search", "검색"),
    "saved.html": ("saved", "저장함"),
    "about.html": ("about", "소개"),
}
MAX_AUTHORS = 8
SITE_URL = os.environ.get("SITE_URL", "https://kasangyong.github.io/arxiv-digest/").rstrip("/") + "/"
SITE_NAME = "AI 논문 일보"


def num_flag(r: dict) -> bool:
    return any(x.startswith("numbers:") for x in r["meta"].get("issues", []))


def load_records() -> list[dict]:
    """base_id 기준 중복 제거 (나중에 처리된 것 우선)."""
    by_id: dict[str, dict] = {}
    for r in store.iter_enriched():
        prev = by_id.get(r["base_id"])
        if prev is None or r["meta"]["processed_at"] >= prev["meta"]["processed_at"]:
            by_id[r["base_id"]] = r
    return sorted(by_id.values(), key=lambda r: (r["dt"], r.get("published") or ""), reverse=True)


def full_item(r: dict) -> dict:
    authors = r.get("authors") or []
    return {
        "i": r["base_id"], "a": r["arxiv_id"], "d": r["dt"], "p": (r.get("published") or "")[:10],
        "o": r["title"], "au": authors[:MAX_AUTHORS], "an": len(authors),
        "cat": r.get("primary_category"), "pdf": r.get("pdf_url"),
        "h": r["headline_ko"], "m": r["method_name"], "t": r["topics"], "j": r["majors"],
        "k": r["keywords"], "s": r["summary_ko"], "pl": r["plain_ko"], "w": r["why_ko"],
        "pr": r["practical_ko"], "rt": r.get("rel_target_ko", ""), "rm": r.get("rel_method_ko", ""),
        "rl": r.get("rel_limit_ko", ""), "f": num_flag(r),
        "c": r.get("code_url", ""), "pg": r.get("page_url", ""),
    }


def compact_item(r: dict) -> dict:
    return {"i": r["base_id"], "a": r["arxiv_id"], "d": r["dt"], "o": r["title"], "h": r["headline_ko"],
            "m": r["method_name"], "t": r["topics"], "j": r["majors"], "k": r["keywords"],
            "s": r["summary_ko"], "an": len(r.get("authors") or []), "f": num_flag(r),
            "c": r.get("code_url", "")}


def write_json(path: Path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def build_data(records: list[dict], out: Path) -> dict:
    data = out / "data"
    by_day = defaultdict(list)
    by_week = defaultdict(list)
    by_topic_month = defaultdict(list)
    for r in records:
        by_day[r["dt"]].append(r)
        by_week[iso_week(r["dt"])].append(r)
        for t in r["topics"]:
            by_topic_month[(t, r["dt"][:7])].append(r)

    for dt, rs in by_day.items():
        write_json(data / "day" / f"{dt}.json", [full_item(r) for r in rs])
    for (t, mo), rs in by_topic_month.items():
        write_json(data / "topic" / t / f"{mo}.json", [compact_item(r) for r in rs])
    for w, rs in by_week.items():
        write_json(data / "week" / f"{w}.json", [compact_item(r) for r in rs])

    # 주간 통계 (대분류·중분류별 논문 수)
    weeks = sorted({iso_week(r["dt"]) for r in records})
    wk_major = defaultdict(Counter)
    wk_minor = defaultdict(Counter)
    wk_total = Counter()
    for r in records:
        w = iso_week(r["dt"])
        wk_total[w] += 1
        wk_major[w].update(r["majors"])
        wk_minor[w].update(r["topics"])

    topic_months = defaultdict(list)
    for t, mo in by_topic_month:
        topic_months[t].append(mo)

    digests = []
    for p in sorted(config.DIGEST_DIR.glob("*.json"), reverse=True):
        d = json.loads(p.read_text(encoding="utf-8"))
        write_json(data / "digest" / p.name, d)
        digests.append({"week": d["week"], "title": d["title"], "start": d["start"], "end": d["end"],
                        "intro": d["intro"]})

    meta = {
        "generated_at": store.now_iso(),
        "taxonomy_version": TAXONOMY_VERSION,
        "total": len(records),
        "majors": [{"slug": s, "name": n, "desc": d,
                    "minors": [{"slug": m[0], "name": m[2]} for m in MINORS if m[1] == s]}
                   for s, n, d in MAJORS],
        "minor_months": {t: sorted(v, reverse=True) for t, v in topic_months.items()},
        "days": [{"d": d, "n": len(by_day[d])} for d in sorted(by_day, reverse=True)],
        "weeks": weeks,
        "week_total": [wk_total[w] for w in weeks],
        "week_range": {w: [d.isoformat() for d in week_range(w)] for w in weeks},
        "week_major": {s: [wk_major[w].get(s, 0) for w in weeks] for s, _, _ in MAJORS},
        "week_minor": {m[0]: [wk_minor[w].get(m[0], 0) for w in weeks] for m in MINORS},
        "digests": digests,
    }
    write_json(data / "meta.json", meta)
    return meta


def build_search(records: list[dict], out: Path):
    """논문마다 작은 HTML을 임시 폴더에 쓰고 Pagefind 명령줄 도구로 한 번에 색인한다.

    Python API(add_custom_record)는 편당 약 0.1초라 1만 편에 20분이 걸렸다. 명령줄 도구는 1천 편에 4초.
    결과 링크는 meta "link"에 담고, 검색 페이지(app.js)가 그 값으로 바꿔 쓴다.
    """
    e = html_escape
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp)
        for n, r in enumerate(records):
            # 헤드라인은 <h1>에 이미 있으므로 본문에서는 뺀다 (발췌에 두 번 나오지 않게)
            content = " ".join([r["summary_ko"], r["plain_ko"], r["why_ko"],
                                r["title"], r["method_name"], " ".join(r["keywords"])])
            filters = "".join(f'<span data-pagefind-filter="분야">{e(m)}</span>' for m in r["majors"])
            (src / f"{n}.html").write_text(
                '<!doctype html><html lang="ko"><body data-pagefind-body>'
                f'<h1 data-pagefind-meta="title">{e(r["headline_ko"])}</h1>'
                # 메타·필터는 data-pagefind-ignore로 감싸 본문(발췌)에 섞이지 않게 한다
                f'<div data-pagefind-ignore><span data-pagefind-meta="original">{e(r["title"])}</span>'
                f'<span data-pagefind-meta="date">{e(r["dt"])}</span>'
                f'<span data-pagefind-meta="link">p.html?id={e(r["base_id"])}&amp;d={e(r["dt"])}</span>'
                f'{filters}</div><p>{e(content)}</p></body></html>', encoding="utf-8")
        subprocess.run([sys.executable, "-m", "pagefind", "--site", str(src), "--output-path", str(out / "pagefind"),
                        "--force-language", "ko"], check=True, stdout=subprocess.DEVNULL)


def _atom(title: str, self_path: str, html_path: str, records: list[dict]) -> str:
    def entry(r):
        url = f"{SITE_URL}p.html?id={r['base_id']}&amp;d={r['dt']}"
        cats = "".join(f'<category term="{xml_escape(t)}"/>' for t in r["topics"])
        body = r["summary_ko"] + "\n\n" + r["title"]
        when = (r["meta"].get("processed_at") or r["dt"] + "T00:00:00Z")
        return (f"<entry><id>{SITE_URL}p/{r['base_id']}</id><title>{xml_escape(r['headline_ko'])}</title>"
                f'<link href="{url}"/><link rel="related" href="https://arxiv.org/abs/{r["arxiv_id"]}"/>'
                f"<updated>{when}</updated><published>{r['dt']}T00:00:00Z</published>{cats}"
                f"<summary>{xml_escape(body)}</summary></entry>")
    updated = max((r["meta"].get("processed_at") or "") for r in records) if records else store.now_iso()
    return ('<?xml version="1.0" encoding="utf-8"?>\n<feed xmlns="http://www.w3.org/2005/Atom">'
            f"<title>{xml_escape(title)}</title><id>{SITE_URL}{self_path}</id>"
            f'<link rel="self" href="{SITE_URL}{self_path}"/><link href="{SITE_URL}{html_path}"/>'
            f"<updated>{updated}</updated><author><name>{SITE_NAME}</name></author>"
            + "".join(entry(r) for r in records) + "</feed>\n")


def build_feeds(records: list[dict], out: Path):
    """Atom 피드. records는 최신순."""
    (out / "feed.xml").write_text(_atom(f"{SITE_NAME} · 새 논문", "feed.xml", "", records[:100]), encoding="utf-8")
    (out / "feeds").mkdir(exist_ok=True)
    for slug, name, _ in MAJORS:
        rs = [r for r in records if slug in r["majors"]][:50]
        (out / "feeds" / f"{slug}.xml").write_text(
            _atom(f"{SITE_NAME} · {name}", f"feeds/{slug}.xml", f"c.html?m={slug}", rs), encoding="utf-8")


def build_pages(out: Path):
    env = Environment(loader=FileSystemLoader(HERE / "templates"), autoescape=True)
    tpl = env.get_template("page.html")
    # 캐시 꼬리표: 정적 파일은 내용 해시, 데이터는 빌드 시각. 배포 뒤 브라우저가 예전 파일(또는 배포 도중 받은
    # 실패 응답)을 캐시에서 다시 쓰지 않게 주소를 바꾼다.
    asset = {f.name: f"static/{f.name}?v={hashlib.sha1(f.read_bytes()).hexdigest()[:10]}"
             for f in (HERE / "static").iterdir() if f.is_file()}
    build_id = time.strftime("%Y%m%d%H%M%S")
    for name, (page, title) in PAGES.items():
        html = tpl.render(page=page, title=title, site_url=SITE_URL, url=SITE_URL + ("" if name == "index.html" else name),
                          majors=[(s, n) for s, n, _ in MAJORS], asset=asset, build_id=build_id)
        (out / name).write_text(html, encoding="utf-8")
    shutil.copytree(HERE / "static", out / "static", dirs_exist_ok=True)
    shutil.copy2(HERE / "static" / "sw.js", out / "sw.js")  # 범위가 /arxiv-digest/ 전체가 되도록 맨 위에 둔다
    (out / ".nojekyll").write_text("")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(config.ROOT / "dist"))
    ap.add_argument("--no-search", action="store_true")
    args = ap.parse_args()
    out = Path(args.out)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)

    records = load_records()
    kwi = KeywordIndex(records)
    for r in records:  # 키워드 표기 통일 (LLMs, large language models → LLM 등), 어색한 음차 → 영어
        r["keywords"] = kwi.canon(r.get("keywords"))
        fix_record(r)
    meta = build_data(records, out)
    write_json(out / "data" / "viz.json", build_viz(records, kwi, store.load_state().get("sources", {})))
    build_pages(out)
    build_feeds(records, out)
    if not args.no_search:
        build_search(records, out)
    print(f"built {out}: {meta['total']} papers, {len(meta['days'])} days, {len(meta['digests'])} digests")


if __name__ == "__main__":
    main()

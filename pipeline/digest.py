"""주간 다이제스트: 주제별 증감은 코드로 계산하고, 글은 LLM이 쓴다 (주 1회 호출)."""
import json
import logging
from collections import Counter
from datetime import date, timedelta

from . import config, store
from .taxonomy import MAJORS, MINOR_NAME

log = logging.getLogger("digest")


def iso_week(dt: str) -> str:
    y, w, _ = date.fromisoformat(dt).isocalendar()
    return f"{y}-W{w:02d}"


def week_range(week: str) -> tuple[date, date]:
    y, w = week.split("-W")
    start = date.fromisocalendar(int(y), int(w), 1)
    return start, start + timedelta(days=6)


def last_complete_week(today: date | None = None) -> str:
    today = today or date.today()
    return iso_week((today - timedelta(days=today.weekday() + 1)).isoformat())


def _prev_week(week: str) -> str:
    start, _ = week_range(week)
    return iso_week((start - timedelta(days=7)).isoformat())


def week_stats(records: list[dict], week: str) -> dict:
    prev = _prev_week(week)
    cur_minor, prev_minor = Counter(), Counter()
    cur_major, prev_major = Counter(), Counter()
    kw = Counter()
    n_cur = n_prev = 0
    for r in records:
        w = iso_week(r["dt"])
        if w == week:
            n_cur += 1
            cur_minor.update(r["topics"])
            cur_major.update(r["majors"])
            kw.update(k.lower() for k in r.get("keywords", []))
        elif w == prev:
            n_prev += 1
            prev_minor.update(r["topics"])
            prev_major.update(r["majors"])

    def share(c, n):
        return {k: round(v / n, 4) for k, v in c.items()} if n else {}

    cs, ps = share(cur_minor, n_cur), share(prev_minor, n_prev)
    rising = sorted(
        ({"topic": t, "name": MINOR_NAME.get(t, t), "count": cur_minor[t], "prev": prev_minor.get(t, 0),
          "share_change": round(cs.get(t, 0) - ps.get(t, 0), 4)}
         for t in cur_minor if cur_minor[t] >= 5),
        key=lambda x: -x["share_change"])
    return {
        "week": week, "prev_week": prev, "papers": n_cur, "prev_papers": n_prev,
        "majors": {m[0]: {"count": cur_major.get(m[0], 0), "prev": prev_major.get(m[0], 0)} for m in MAJORS},
        "minors": {t: {"count": c, "prev": prev_minor.get(t, 0)} for t, c in cur_minor.most_common()},
        "rising": rising[:5],
        "falling": rising[-3:][::-1] if len(rising) > 5 else [],
        "top_keywords": kw.most_common(20),
    }


def _pick_papers(records: list[dict], week: str, stats: dict, per_major: int = 4) -> list[dict]:
    """주제별 대표 논문: 그 주의 인기 키워드와 많이 겹치는 순. 신뢰성 분야는 더 많이."""
    top_kw = {k for k, _ in stats["top_keywords"]}
    wk = [r for r in records if iso_week(r["dt"]) == week and not r["meta"].get("issues")]
    picked, seen = [], set()
    for slug, _, _ in MAJORS:
        cands = [r for r in wk if r["majors"] and r["majors"][0] == slug]
        cands.sort(key=lambda r: -len(top_kw & {k.lower() for k in r.get("keywords", [])}))
        n = per_major * 2 if slug == "reliability" else per_major
        for r in cands[:n]:
            if r["base_id"] not in seen:
                seen.add(r["base_id"])
                picked.append(r)
    return picked


SYSTEM = """너는 AI 논문 소개 사이트의 주간 다이제스트 편집자다. 독자는 AI에 관심 있는 한국 개발자·실무자다.
주어진 주간 통계와 논문 목록만 근거로 이번 주 흐름을 정리한다.

규칙:
- 주어진 통계와 논문 정보에 없는 사실·수치를 만들지 않는다. 논문 내용은 headline/summary/why에 있는 것만 쓴다.
- 과장 수식어("혁신적", "획기적", "충격") 금지. "~한다"체.
- 각 섹션에서 언급한 논문은 paper_ids에 id를 넣는다. 주어진 id만 쓴다.
- 신뢰성·검증(reliability)은 사이트의 대표 분야이므로 reliability_focus에서 따로 자세히 다룬다.
- sections는 논문이 많거나 흐름이 뚜렷한 대분류 4~6개만 고른다.
- 흔한 전문용어는 영어 그대로 쓴다.
"""

SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "title": {"type": "STRING"},
        "intro": {"type": "STRING"},
        "reliability_focus": {"type": "OBJECT", "properties": {
            "body": {"type": "STRING"},
            "paper_ids": {"type": "ARRAY", "items": {"type": "STRING"}}},
            "required": ["body", "paper_ids"]},
        "sections": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
            "major": {"type": "STRING", "enum": [m[0] for m in MAJORS]},
            "title": {"type": "STRING"},
            "body": {"type": "STRING"},
            "paper_ids": {"type": "ARRAY", "items": {"type": "STRING"}}},
            "required": ["major", "title", "body", "paper_ids"]}},
    },
    "required": ["title", "intro", "reliability_focus", "sections"],
}


def make_digest(client, week: str | None = None, force: bool = False) -> dict | None:
    week = week or last_complete_week()
    out = config.DIGEST_DIR / f"{week}.json"
    if out.exists() and not force:
        log.info("digest %s already exists", week)
        return None
    records = list(store.iter_enriched())
    stats = week_stats(records, week)
    if stats["papers"] < 50:
        log.info("digest %s skipped: only %d papers processed", week, stats["papers"])
        return None
    papers = _pick_papers(records, week, stats)
    payload = {
        "stats": {k: stats[k] for k in ("week", "papers", "prev_papers", "majors", "rising", "falling",
                                         "top_keywords")},
        "papers": [{"id": r["arxiv_id"], "major": r["majors"][0], "topics": r["topics"],
                    "headline": r["headline_ko"], "summary": r["summary_ko"], "why": r["why_ko"]}
                   for r in papers],
    }
    resp = client.generate_json(SYSTEM, "이번 주 자료:\n" + json.dumps(payload, ensure_ascii=False), SCHEMA)
    valid = {r["arxiv_id"] for r in papers}
    resp["reliability_focus"]["paper_ids"] = [i for i in resp["reliability_focus"]["paper_ids"] if i in valid]
    for s in resp["sections"]:
        s["paper_ids"] = [i for i in s["paper_ids"] if i in valid]
    start, end = week_range(week)
    digest = {"week": week, "start": start.isoformat(), "end": end.isoformat(), "stats": stats,
              "model": client.model, "created_at": store.now_iso(), **resp,
              "papers": {r["arxiv_id"]: {"headline": r["headline_ko"], "dt": r["dt"], "base_id": r["base_id"]}
                         for r in papers}}
    config.DIGEST_DIR.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(digest, ensure_ascii=False, indent=1), encoding="utf-8")
    log.info("digest written: %s", out.name)
    return digest

"""헤드라인 다듬기: 상위 모델(Flash)로 headline_ko만 다시 쓴다.

본문 정리는 한도가 넉넉한 Flash-Lite가, 독자 눈에 가장 먼저 띄는 헤드라인은 Flash가 맡는다.
입력은 이미 검증된 summary_ko/why_ko라 초록 없이도 근거가 유지된다.
"""
import json
import logging

from . import config, store
from .llm import LLMError, QuotaExhausted
from .verify import HYPE_RE, numbers_in

log = logging.getLogger("polish")

SYSTEM = """너는 AI 논문 소개 사이트의 편집자다. 각 논문의 헤드라인(headline_ko)을 다시 쓴다.

규칙:
- 독자가 목록에서 보고 눌러보고 싶어지는 한국어 한 문장. 40자 안팎.
- 결과나 발견을 말한다. "무엇을 개발했다"보다 "그래서 무엇이 됐다/드러났다"가 앞에 온다.
- 근거는 주어진 summary_ko와 why_ko뿐이다. 거기 없는 사실·수치를 만들지 않는다.
- 수치를 넣을 때는 주어진 텍스트의 표기를 그대로 쓴다 (2.4K를 2,400으로 바꾸지 않는다).
- "competitive", "비슷한 수준"을 "뛰어넘었다"로 바꾸지 않는다. "혁신적", "획기적", "충격" 금지.
- "~개발", "~소개", "~제안", "~방법", "~프레임워크"로 끝내지 않는다. 명사를 길게 이어 붙이지 않는다.
- 흔한 전문용어(LLM, RAG, attention, GRPO 등)는 영어 그대로. 음차 금지 ("그라디언트" 대신 "gradient").
- 초안(draft)이 이미 좋으면 그대로 둬도 된다.

좋은 예 (원제 → 헤드라인):
{examples}
"""

SCHEMA = {
    "type": "OBJECT",
    "properties": {"papers": {"type": "ARRAY", "items": {
        "type": "OBJECT",
        "properties": {"id": {"type": "STRING"}, "headline_ko": {"type": "STRING"}},
        "required": ["id", "headline_ko"],
    }}},
    "required": ["papers"],
}


def _examples() -> str:
    lines = []
    inputs = {}
    with open(config.GOLDEN_INPUT_FILE, encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            inputs[r["arxiv_id"]] = r["title"]
    with open(config.GOLDEN_FILE, encoding="utf-8") as f:
        for i, line in enumerate(f):
            g = json.loads(line)
            if i % 3 == 0:  # 50편 중 17편 정도만
                lines.append(f"- {inputs[g['arxiv_id']]} → {g['headline_ko']}")
    return "\n".join(lines)


def _ok(new: str, rec: dict) -> bool:
    if not new or len(new) > 70 or HYPE_RE.search(new):
        return False
    allowed = numbers_in(" ".join([rec["title"], rec["summary_ko"], rec["why_ko"], rec["headline_ko"]]))
    return all(n in allowed or len(n) == 1 for n in numbers_in(new))


def polish_records(client, records: list[dict]) -> int:
    """records의 headline_ko를 제자리에서 갱신. 바뀐 개수 반환."""
    system = SYSTEM.replace("{examples}", _examples())
    items = [{"id": r["arxiv_id"], "title": r["title"], "summary_ko": r["summary_ko"],
              "why_ko": r["why_ko"], "draft": r["headline_ko"]} for r in records]
    resp = client.generate_json(system, "다음 논문들의 헤드라인을 다시 써라.\n" +
                                json.dumps(items, ensure_ascii=False), SCHEMA)
    by_id = {p["id"]: p["headline_ko"].strip() for p in resp.get("papers", []) if p.get("id")}
    changed = 0
    for r in records:
        new = by_id.get(r["arxiv_id"])
        r["meta"]["headline_model"] = client.model
        if new and _ok(new, r):
            if new != r["headline_ko"]:
                r["meta"]["headline_draft"] = r["headline_ko"]
                r["headline_ko"] = new
                changed += 1
    return changed


def run(client, max_requests: int, batch: int = 50) -> dict:
    stats = {"requests": 0, "polished": 0, "changed": 0, "stopped": None}
    files = sorted(config.ENRICHED_DIR.glob("dt=*.jsonl"), reverse=True)  # 최신 날짜 먼저
    for path in files:
        with open(path, encoding="utf-8") as f:
            recs = [json.loads(line) for line in f if line.strip()]
        todo = [r for r in recs if r["meta"].get("headline_model") != client.model]
        if not todo:
            continue
        dirty = False
        for i in range(0, len(todo), batch):
            if stats["requests"] >= max_requests:
                stats["stopped"] = "run budget exhausted"
                break
            stats["requests"] += 1
            try:
                stats["changed"] += polish_records(client, todo[i:i + batch])
                stats["polished"] += len(todo[i:i + batch])
                dirty = True
            except QuotaExhausted as e:
                stats["stopped"] = f"quota: {str(e)[:150]}"
                break
            except LLMError as e:
                log.warning("polish failed %s: %s", path.name, e)
        if dirty:
            tmp = path.with_suffix(".tmp")
            with open(tmp, "w", encoding="utf-8") as f:
                for r in recs:
                    f.write(json.dumps(r, ensure_ascii=False) + "\n")
            tmp.replace(path)
        if stats["stopped"]:
            break
    log.info("polish: %s", stats)
    return stats

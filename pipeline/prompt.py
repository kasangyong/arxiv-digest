"""프롬프트와 응답 스키마 생성."""
import json
from functools import lru_cache

from . import config
from .taxonomy import MINOR_SLUGS, taxonomy_for_prompt

OUTPUT_FIELDS = [
    "headline_ko", "method_name", "topics", "keywords", "summary_ko", "plain_ko",
    "why_ko", "practical_ko", "rel_target_ko", "rel_method_ko", "rel_limit_ko",
]


def response_schema() -> dict:
    s = {"type": "STRING"}
    item = {
        "type": "OBJECT",
        "properties": {
            "id": s,
            "headline_ko": s,
            "method_name": s,
            "topics": {"type": "ARRAY", "items": {"type": "STRING", "enum": MINOR_SLUGS},
                       "minItems": 1, "maxItems": 3},
            "keywords": {"type": "ARRAY", "items": s, "maxItems": 4},
            "summary_ko": s,
            "plain_ko": s,
            "why_ko": s,
            "practical_ko": s,
            "rel_target_ko": s,
            "rel_method_ko": s,
            "rel_limit_ko": s,
        },
        "required": ["id"] + OUTPUT_FIELDS,
        "propertyOrdering": ["id"] + OUTPUT_FIELDS,
    }
    return {
        "type": "OBJECT",
        "properties": {"papers": {"type": "ARRAY", "items": item}},
        "required": ["papers"],
    }


def _load_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def _fewshot_text() -> str:
    golden = {g["arxiv_id"]: g for g in _load_jsonl(config.GOLDEN_FILE)}
    inputs = {g["arxiv_id"]: g for g in _load_jsonl(config.GOLDEN_INPUT_FILE)}
    blocks = []
    for pid in config.FEWSHOT_IDS:
        g, src = golden[pid], inputs[pid]
        out = {"id": pid}
        for k in OUTPUT_FIELDS:
            out[k] = g.get(k, "" if k not in ("topics", "keywords") else [])
        blocks.append(
            "입력:\n" + json.dumps({"id": pid, "title": src["title"], "abstract": src["abstract"]},
                                  ensure_ascii=False)
            + "\n출력:\n" + json.dumps(out, ensure_ascii=False, indent=1)
        )
    return "\n\n".join(blocks)


@lru_cache(maxsize=1)
def system_prompt() -> str:
    tpl = config.PROMPT_FILE.read_text(encoding="utf-8")
    return tpl.replace("{taxonomy}", taxonomy_for_prompt()).replace("{fewshot}", _fewshot_text())


def user_prompt(papers: list[dict]) -> str:
    items = [{"id": p["arxiv_id"], "title": p["title"], "abstract": p["abstract"]} for p in papers]
    return "다음 논문들을 정리하라.\n" + json.dumps(items, ensure_ascii=False)

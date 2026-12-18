"""처리 결과 저장소: data/enriched/dt=*.jsonl, failed.jsonl, state.json."""
import hashlib
import json
from datetime import datetime, timezone

from . import config


def base_id(arxiv_id: str) -> str:
    return arxiv_id.split("v")[0] if "v" in arxiv_id else arxiv_id


def abs_hash(text: str) -> str:
    return hashlib.sha1(" ".join(text.split()).encode("utf-8")).hexdigest()[:12]


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def iter_enriched():
    for p in sorted(config.ENRICHED_DIR.glob("dt=*.jsonl")):
        with open(p, encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    yield json.loads(line)


def processed_index() -> dict[str, str]:
    """{base_id: abs_hash} — 이미 처리한 논문."""
    return {r["base_id"]: r.get("abs_hash", "") for r in iter_enriched()}


def append_enriched(dt: str, records: list[dict]):
    config.ENRICHED_DIR.mkdir(parents=True, exist_ok=True)
    with open(config.ENRICHED_DIR / f"dt={dt}.jsonl", "a", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False, sort_keys=False) + "\n")


def load_failed() -> dict[str, dict]:
    out = {}
    if config.FAILED_FILE.exists():
        with open(config.FAILED_FILE, encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    r = json.loads(line)
                    out[r["base_id"]] = r
    return out


def save_failed(failed: dict[str, dict]):
    config.FAILED_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(config.FAILED_FILE, "w", encoding="utf-8") as f:
        for r in sorted(failed.values(), key=lambda x: x["base_id"]):
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def load_state() -> dict:
    if config.STATE_FILE.exists():
        return json.loads(config.STATE_FILE.read_text(encoding="utf-8"))
    return {"sources": {}}


def save_state(state: dict):
    state["updated_at"] = now_iso()
    config.STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")

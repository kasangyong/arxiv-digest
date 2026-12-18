"""논문 묶음 → LLM 요약·분류 → 검증 → 저장."""
import logging

from . import config, store
from .links import extract_links
from .llm import LLMClient, LLMError, QuotaExhausted
from .prompt import OUTPUT_FIELDS, response_schema, system_prompt, user_prompt
from .taxonomy import TAXONOMY_VERSION, majors_of
from .verify import clean, problems

log = logging.getLogger("enrich")
MAX_ATTEMPTS = 3
SOURCE_FIELDS = ["title", "authors", "published", "primary_category", "categories", "pdf_url"]


class Budget:
    def __init__(self, max_requests: int):
        self.left = max_requests

    def take(self) -> bool:
        if self.left <= 0:
            return False
        self.left -= 1
        return True


def call_batch(client: LLMClient, papers: list[dict]) -> dict[str, dict]:
    """LLM 한 번 호출. {arxiv_id: 정리된 출력}."""
    resp = client.generate_json(system_prompt(), user_prompt(papers), response_schema())
    out = {}
    for item in resp.get("papers", []):
        pid = item.get("id")
        if pid:
            out[pid] = clean({k: item.get(k) for k in OUTPUT_FIELDS})
    return out


def build_record(src: dict, gen: dict, model: str, issues: list[str]) -> dict:
    rec = {
        "arxiv_id": src["arxiv_id"],
        "base_id": store.base_id(src["arxiv_id"]),
        "dt": src["dt"],
        "abs_hash": store.abs_hash(src["abstract"]),
    }
    for k in SOURCE_FIELDS:
        rec[k] = src.get(k)
    rec.update(gen)
    rec.update(extract_links(src["abstract"]))
    rec["majors"] = majors_of(gen["topics"])
    rec["meta"] = {
        "model": model,
        "prompt_version": config.PROMPT_VERSION,
        "taxonomy_version": TAXONOMY_VERSION,
        "processed_at": store.now_iso(),
        "issues": issues,
    }
    return rec


def enrich_papers(client: LLMClient, papers: list[dict], budget: Budget):
    """논문 목록(보통 한 묶음) 처리. (저장할 레코드, 실패 {arxiv_id: 이유}, 중단 사유) 반환.

    수치 문제가 있는 논문은 단독으로 1회 재생성한다.
    재생성 후에도 수치 문제만 남으면 issues에 표시해 저장하고, 필수 필드 문제는 실패로 둔다.
    중단 사유(한도 소진)가 생겨도 그때까지의 결과는 돌려준다.
    """
    by_id = {p["arxiv_id"]: p for p in papers}
    results: dict[str, tuple[dict, list[str]]] = {}
    failed: dict[str, str] = {}
    stop = None

    for i in range(0, len(papers), config.BATCH_SIZE):
        chunk = papers[i:i + config.BATCH_SIZE]
        if not budget.take():
            stop = "run budget exhausted"
            break
        try:
            gen = call_batch(client, chunk)
        except QuotaExhausted as e:
            stop = f"quota: {e}"
            break
        except LLMError as e:
            log.warning("batch failed: %s", e)
            for p in chunk:
                failed[p["arxiv_id"]] = f"llm_error: {str(e)[:200]}"
            continue
        for p in chunk:
            g = gen.get(p["arxiv_id"])
            if g is None:
                failed[p["arxiv_id"]] = "missing_in_response"
                continue
            results[p["arxiv_id"]] = (g, problems(g, p))

    # 응답에서 빠진 논문은 한 번 더 묶어서 요청
    missing = [by_id[pid] for pid, why in failed.items() if why == "missing_in_response"]
    if missing and not stop:
        if budget.take():
            try:
                gen = call_batch(client, missing)
                for p in missing:
                    g = gen.get(p["arxiv_id"])
                    if g is not None:
                        failed.pop(p["arxiv_id"], None)
                        results[p["arxiv_id"]] = (g, problems(g, p))
            except QuotaExhausted as e:
                stop = f"quota: {e}"
            except LLMError as e:
                log.warning("missing retry failed: %s", e)
        else:
            stop = "run budget exhausted"

    # 문제 있는 논문 재시도 (단독 호출)
    for pid, (g, probs) in list(results.items()):
        if not probs or stop:
            continue
        if not budget.take():
            stop = "run budget exhausted"
            break
        try:
            g2 = call_batch(client, [by_id[pid]]).get(pid)
        except QuotaExhausted as e:
            stop = f"quota: {e}"
            break
        except LLMError:
            g2 = None
        if g2 is not None:
            p2 = problems(g2, by_id[pid])
            if len(p2) <= len(probs):
                results[pid] = (g2, p2)

    records = []
    for pid, (g, probs) in results.items():
        hard = [x for x in probs if not x.startswith(("numbers:", "hype:"))]
        if hard:
            failed[pid] = ";".join(hard)
            continue
        records.append(build_record(by_id[pid], g, client.model, probs))
    return records, failed, stop


def run(client: LLMClient, sources: dict[str, dict], load_day, max_requests: int,
        only_dts: list[str] | None = None) -> dict:
    """처리 대상 날짜를 최신순으로 돌면서 미처리 논문을 처리한다. 묶음마다 저장한다."""
    budget = Budget(max_requests)
    done = store.processed_index()
    failed_db = store.load_failed()
    state = store.load_state()
    stats = {"processed": 0, "failed": 0, "flagged": 0, "requests": 0, "stopped": None}

    def blocked(bid):
        return failed_db.get(bid, {}).get("attempts", 0) >= MAX_ATTEMPTS

    for dt in sorted(only_dts or sources.keys(), reverse=True):
        meta = sources[dt]
        st = state["sources"].get(dt, {})
        if st.get("sha") == meta["sha"] and st.get("complete"):
            continue
        rows = load_day(dt, meta)
        todo, seen = [], set()
        for r in rows:
            bid = store.base_id(r["arxiv_id"])
            if bid in seen:
                continue
            seen.add(bid)
            r["dt"] = dt
            if bid in done and done[bid] in ("", store.abs_hash(r["abstract"])):
                continue
            if blocked(bid):
                continue
            todo.append(r)
        log.info("dt=%s rows=%d todo=%d budget_left=%d", dt, len(rows), len(todo), budget.left)

        for i in range(0, len(todo), config.BATCH_SIZE):
            records, failed, stop = enrich_papers(client, todo[i:i + config.BATCH_SIZE], budget)
            store.append_enriched(dt, records)
            for r in records:
                done[r["base_id"]] = r["abs_hash"]
                failed_db.pop(r["base_id"], None)
                stats["flagged"] += bool(r["meta"]["issues"])
            for pid, reason in failed.items():
                bid = store.base_id(pid)
                prev = failed_db.get(bid, {"attempts": 0})
                failed_db[bid] = {"base_id": bid, "dt": dt, "reason": reason,
                                  "attempts": prev["attempts"] + 1, "at": store.now_iso()}
            stats["processed"] += len(records)
            stats["failed"] += len(failed)
            store.save_failed(failed_db)
            if stop:
                stats["stopped"] = stop[:200]
                break

        remaining = [r for r in todo if store.base_id(r["arxiv_id"]) not in done
                     and not blocked(store.base_id(r["arxiv_id"]))]
        state["sources"][dt] = {"sha": meta["sha"], "rows": len(rows), "complete": not remaining}
        store.save_state(state)
        if stats["stopped"]:
            log.warning("stopped: %s", stats["stopped"])
            break

    stats["requests"] = max_requests - budget.left
    return stats

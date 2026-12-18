"""골든 샘플과 LLM 출력 비교. 결과는 eval/results/<model>.jsonl, eval/report_<model>.md."""
import json
import time

from . import config
from .enrich import Budget, enrich_papers
from .taxonomy import MINOR_NAME, MINOR_TO_MAJOR


def _load(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def evaluate(client, limit: int = 0):
    golden = {g["arxiv_id"]: g for g in _load(config.GOLDEN_FILE)}
    inputs = [p for p in _load(config.GOLDEN_INPUT_FILE) if p["arxiv_id"] not in config.EVAL_EXCLUDE]
    if limit:
        inputs = inputs[:limit]
    t0 = time.time()
    records, failed, stop = enrich_papers(client, inputs, Budget(len(inputs)))
    elapsed = time.time() - t0
    got = {r["arxiv_id"]: r for r in records}

    out_dir = config.ROOT / "eval" / "results"
    out_dir.mkdir(parents=True, exist_ok=True)
    with open(out_dir / f"{client.model}.jsonl", "w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    n = len(inputs)
    prim = major = overlap = flagged = rel_ok = 0
    rows = []
    for p in inputs:
        pid = p["arxiv_id"]
        g, r = golden[pid], got.get(pid)
        if r is None:
            rows.append((p, g, None))
            continue
        gt, rt = g["topics"], r["topics"]
        prim += gt[0] == rt[0]
        major += MINOR_TO_MAJOR[gt[0]] == MINOR_TO_MAJOR[rt[0]]
        overlap += bool(set(gt) & set(rt))
        flagged += bool(r["meta"]["issues"])
        g_rel = any(t.startswith("rel-") for t in gt)
        r_rel = any(t.startswith("rel-") for t in rt)
        rel_ok += g_rel == r_rel
        rows.append((p, g, r))

    ok = len(got)
    summary = {
        "model": client.model, "papers": n, "returned": ok, "failed": len(failed), "stop": stop,
        "requests": client.requests_made, "seconds": round(elapsed, 1),
        "primary_topic_match": round(prim / max(ok, 1), 3),
        "primary_major_match": round(major / max(ok, 1), 3),
        "any_topic_overlap": round(overlap / max(ok, 1), 3),
        "reliability_flag_agree": round(rel_ok / max(ok, 1), 3),
        "number_issues": flagged,
    }
    print(json.dumps(summary, ensure_ascii=False))

    def tl(ts):
        return ", ".join(f"{t}({MINOR_NAME.get(t, t)})" for t in ts)

    lines = [f"# 골든 샘플 비교: {client.model}", "", "```json",
             json.dumps(summary, ensure_ascii=False, indent=1), "```", ""]
    for p, g, r in rows:
        lines += [f"## {p['title']}", f"`{p['arxiv_id']}`", ""]
        if r is None:
            lines += [f"**실패**: {failed.get(p['arxiv_id'], '?')}", ""]
            continue
        lines += [
            "| | 기준(골든) | 모델 |", "|---|---|---|",
            f"| 헤드라인 | {g['headline_ko']} | {r['headline_ko']} |",
            f"| 방법 이름 | {g['method_name']} | {r['method_name']} |",
            f"| 주제 | {tl(g['topics'])} | {tl(r['topics'])} |",
            f"| 한 줄 요약 | {g['summary_ko']} | {r['summary_ko']} |",
            f"| 쉽게 말하면 | {g['plain_ko']} | {r['plain_ko']} |",
            f"| 왜 중요한가 | {g['why_ko']} | {r['why_ko']} |",
            f"| 실무 포인트 | {g['practical_ko']} | {r['practical_ko']} |",
        ]
        if r["meta"]["issues"]:
            lines.append(f"| ⚠ 검증 | | {', '.join(r['meta']['issues'])} |")
        lines.append("")
    (config.ROOT / "eval" / f"report_{client.model}.md").write_text("\n".join(lines), encoding="utf-8")
    return summary

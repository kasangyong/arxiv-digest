"""CLI.

  python -m pipeline.run enrich [--max-requests N] [--dt 2026-12-15 ...]
  python -m pipeline.run polish [--max-requests N]
  python -m pipeline.run eval --models gemini-3.5-flash-lite gemini-3.8-flash
  python -m pipeline.run digest [--week 2026-W50]
  python -m pipeline.run status
  python -m pipeline.run reverify     # 규칙을 바꾼 뒤 저장된 논문의 수치·과장어 표시, 링크를 다시 계산 (LLM 호출 없음)
"""
import argparse
import json
import logging
import sys

from . import config, store


def _client(model: str):
    from .llm.gemini import GeminiClient

    return GeminiClient(config.GEMINI_API_KEY, model, rpm=config.RPM, temperature=config.TEMPERATURE)


def cmd_enrich(args):
    from . import enrich, fetch

    sources = fetch.list_sources()
    only = args.dt or None
    if only:
        missing = [d for d in only if d not in sources]
        if missing:
            sys.exit(f"원본에 없는 날짜: {missing}")
    stats = enrich.run(_client(args.model or config.MODEL), sources, fetch.load_day,
                       args.max_requests, only)
    print(json.dumps(stats, ensure_ascii=False))


def cmd_polish(args):
    from . import polish

    stats = polish.run(_client(config.HEADLINE_MODEL), args.max_requests)
    print(json.dumps(stats, ensure_ascii=False))


def cmd_eval(args):
    from .eval import evaluate

    for m in args.models:
        evaluate(_client(m), limit=args.limit)


def cmd_digest(args):
    from .digest import make_digest

    make_digest(_client(config.DIGEST_MODEL), week=args.week, force=args.force)


def cmd_status(_args):
    from . import fetch

    sources = fetch.list_sources()
    state = store.load_state()["sources"]
    done = store.processed_index()
    failed = store.load_failed()
    complete = sum(1 for d, m in sources.items() if state.get(d, {}).get("sha") == m["sha"]
                   and state[d].get("complete"))
    print(f"원본 일수: {len(sources)}  완료 일수: {complete}")
    print(f"처리 논문: {len(done)}  실패 대기: {len(failed)}")


def cmd_reverify(_args):
    """LLM을 부르지 않고 규칙으로 정하는 값만 다시 계산한다: 소프트 이슈(numbers/hype), 초록 속 링크."""
    from . import fetch
    from .links import extract_links
    from .verify import problems

    sources = fetch.list_sources()
    before = after = 0
    for path in sorted(config.ENRICHED_DIR.glob("dt=*.jsonl")):
        dt = path.stem.split("=", 1)[1]
        if dt not in sources:
            continue
        raw = {store.base_id(p["arxiv_id"]): p for p in fetch.load_day(dt, sources[dt])}
        rows = [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
        changed = False
        for r in rows:
            src = raw.get(r["base_id"])
            if not src:
                continue
            old = r["meta"].get("issues", [])
            keep = [x for x in old if not x.startswith(("numbers:", "hype:"))]
            soft = [x for x in problems(r, src) if x.startswith(("numbers:", "hype:"))]
            new = keep + soft
            links = extract_links(src["abstract"])
            if any(r.get(k, "") != v for k, v in links.items()):
                r.update(links)
                changed = True
            before += any(x.startswith("numbers:") for x in old)
            after += any(x.startswith("numbers:") for x in new)
            if new != old:
                r["meta"]["issues"] = new
                changed = True
        if changed:
            tmp = path.with_suffix(".tmp")
            tmp.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
            tmp.replace(path)
    print(json.dumps({"numbers_flagged_before": before, "numbers_flagged_after": after}))


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    ap = argparse.ArgumentParser(prog="pipeline")
    sub = ap.add_subparsers(dest="cmd", required=True)

    a = sub.add_parser("enrich")
    a.add_argument("--max-requests", type=int, default=config.MAX_REQUESTS_PER_RUN)
    a.add_argument("--dt", nargs="*")
    a.add_argument("--model")
    a.set_defaults(func=cmd_enrich)

    pl = sub.add_parser("polish")
    pl.add_argument("--max-requests", type=int, default=config.HEADLINE_MAX_REQUESTS)
    pl.set_defaults(func=cmd_polish)

    e = sub.add_parser("eval")
    e.add_argument("--models", nargs="+", default=[config.MODEL])
    e.add_argument("--limit", type=int, default=0)
    e.set_defaults(func=cmd_eval)

    d = sub.add_parser("digest")
    d.add_argument("--week")
    d.add_argument("--force", action="store_true")
    d.set_defaults(func=cmd_digest)

    rv = sub.add_parser("reverify")
    rv.set_defaults(func=cmd_reverify)

    s = sub.add_parser("status")
    s.set_defaults(func=cmd_status)

    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()

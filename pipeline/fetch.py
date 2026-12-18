"""원본 데이터 repo(읽기 전용)에서 일별 JSONL 목록과 파일을 받는다."""
import json
import re

import requests

from . import config

DT_RE = re.compile(r"dt=(\d{4}-\d{2}-\d{2})\.jsonl$")


def _headers():
    h = {"Accept": "application/vnd.github+json"}
    if config.GITHUB_TOKEN:
        h["Authorization"] = f"Bearer {config.GITHUB_TOKEN}"
    return h


def list_sources() -> dict[str, dict]:
    """{dt: {"sha":..., "url":...}} — 날짜 오름차순."""
    url = (f"https://api.github.com/repos/{config.SOURCE_REPO}/contents/"
           f"{config.SOURCE_PATH}?ref={config.SOURCE_BRANCH}")
    r = requests.get(url, headers=_headers(), timeout=60)
    r.raise_for_status()
    out = {}
    for f in r.json():
        m = DT_RE.search(f["name"])
        if f["type"] == "file" and m:
            out[m.group(1)] = {"sha": f["sha"], "url": f["download_url"], "size": f["size"]}
    return dict(sorted(out.items()))


def load_day(dt: str, meta: dict) -> list[dict]:
    """원본 하루치 로드. sha가 같으면 로컬 캐시를 쓴다."""
    config.RAW_CACHE.mkdir(parents=True, exist_ok=True)
    path = config.RAW_CACHE / f"dt={dt}.jsonl"
    sha_path = config.RAW_CACHE / f"dt={dt}.sha"
    if not (path.exists() and sha_path.exists() and sha_path.read_text() == meta["sha"]):
        r = requests.get(meta["url"], headers=_headers(), timeout=120)
        r.raise_for_status()
        path.write_bytes(r.content)
        sha_path.write_text(meta["sha"])
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            r = json.loads(line)
            missing = [k for k in ("arxiv_id", "title", "abstract") if not r.get(k)]
            if missing:
                raise ValueError(f"dt={dt}: 필수 필드 누락 {missing} — 원본 스키마 변경 여부 확인 필요")
            rows.append(r)
    return rows

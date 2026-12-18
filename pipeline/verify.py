"""LLM 출력 검증: 스키마, 주제 목록, 수치 대조."""
import re

from .taxonomy import MINOR_SLUGS, RELIABILITY_MINORS

TEXT_FIELDS = ["headline_ko", "summary_ko", "plain_ko", "why_ko", "practical_ko",
               "rel_target_ko", "rel_method_ko", "rel_limit_ko"]
REQUIRED_TEXT = ["headline_ko", "summary_ko", "plain_ko", "why_ko", "practical_ko"]
REL_FIELDS = ["rel_target_ko", "rel_method_ko", "rel_limit_ko"]

NUM_RE = re.compile(r"\d+(?:[.,]\d+)*")
HYPE_RE = re.compile(r"혁신적|획기적|충격|놀라운|게임 체인저|압도적|역대급")


def _norm_num(s: str) -> str:
    # 1,012 / 190,000 같은 천 단위 구분 쉼표 제거
    if re.fullmatch(r"\d{1,3}(,\d{3})+(\.\d+)?", s):
        s = s.replace(",", "")
    return s.rstrip(".,")


def numbers_in(text: str) -> set[str]:
    return {_norm_num(m) for m in NUM_RE.findall(text or "")}


def unsupported_numbers(rec: dict, source_text: str) -> list[str]:
    """생성문에 나왔지만 원문(제목+초록)에 없는 숫자 목록. 한 자리 정수는 무시."""
    src_nums = numbers_in(source_text)
    flat_src = source_text.replace(",", "")
    bad = []
    for f in TEXT_FIELDS:
        for n in numbers_in(rec.get(f, "")):
            if n in src_nums or n.replace(",", "") in flat_src:
                continue
            if re.fullmatch(r"\d", n):  # 0~9: "4개", "두 배"류 표기 차이 허용
                continue
            bad.append(n)
    return sorted(set(bad))


def clean(rec: dict) -> dict:
    """형식 정리: 주제 중복 제거·목록 밖 값 제거, 신뢰성 필드 정리."""
    topics = []
    for t in rec.get("topics") or []:
        if t in MINOR_SLUGS and t not in topics:
            topics.append(t)
    rec["topics"] = topics[:3]
    rec["keywords"] = [k.strip() for k in (rec.get("keywords") or []) if k and k.strip()][:4]
    for f in TEXT_FIELDS + ["method_name"]:
        rec[f] = (rec.get(f) or "").strip()
    if not any(t in RELIABILITY_MINORS for t in rec["topics"]):
        for f in REL_FIELDS:
            rec[f] = ""
    return rec


def problems(rec: dict, source: dict) -> list[str]:
    """심각한 문제 목록. 비어 있으면 통과."""
    out = []
    if not rec["topics"]:
        out.append("no_valid_topics")
    for f in REQUIRED_TEXT:
        if not rec.get(f):
            out.append(f"empty:{f}")
    if len(rec.get("headline_ko", "")) > 70:
        out.append("headline_too_long")
    hype = sorted({m for f in TEXT_FIELDS for m in HYPE_RE.findall(rec.get(f, ""))})
    if hype:
        out.append("hype:" + ",".join(hype))
    bad = unsupported_numbers(rec, source["title"] + " " + source["abstract"])
    if bad:
        out.append("numbers:" + ",".join(bad))
    return out

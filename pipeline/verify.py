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


# 초록은 "1.5M", "2.61 million", "ten"처럼 쓰고, 요약은 "150만", "261만", "10"처럼 쓴다.
# 표기만 다른 같은 수를 잡아내기 위해 값(float)으로도 비교한다.
EN_SCALE = {"k": 1e3, "thousand": 1e3, "m": 1e6, "mn": 1e6, "million": 1e6, "millions": 1e6,
            "b": 1e9, "bn": 1e9, "billion": 1e9, "billions": 1e9, "t": 1e12, "trillion": 1e12}
EN_SCALED_RE = re.compile(r"(\d+(?:[.,]\d+)*)\s*(k|K|M|B|T|bn|mn|thousand|millions?|billions?|trillion)\b")
KO_SCALE = {"천": 1e3, "만": 1e4, "억": 1e8, "조": 1e12}
KO_NUM_RE = re.compile(r"(\d+(?:[.,]\d+)*)\s*(천|만|억|조)?")
WORDS = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
         "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
         "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20, "thirty": 30,
         "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
         "hundred": 100, "thousand": 1000, "dozen": 12, "double": 2, "twice": 2, "triple": 3,
         "twofold": 2, "threefold": 3, "fourfold": 4, "fivefold": 5, "tenfold": 10, "hundredfold": 100}
WORD_RE = re.compile(r"\b(" + "|".join(sorted(WORDS, key=len, reverse=True)) + r")(?:[- ](one|two|three|four|five|six|seven|eight|nine))?\b", re.I)


def _f(s: str) -> float | None:
    try:
        return float(_norm_num(s).replace(",", ""))
    except ValueError:
        return None


def source_values(text: str) -> set[float]:
    vals = set()
    for m in NUM_RE.findall(text or ""):
        v = _f(m)
        if v is not None:
            vals.add(v)
            if v < 1:  # 0.42 ↔ 42%
                vals.add(round(v * 100, 6))
    for num, unit in EN_SCALED_RE.findall(text or ""):
        v = _f(num)
        if v is not None:
            vals.add(v * EN_SCALE[unit.lower()])
    for w, unit in WORD_RE.findall(text or ""):
        v = WORDS[w.lower()] + (WORDS.get(unit.lower(), 0) if unit else 0)
        vals.add(float(v))
    return vals


def _close(v: float, vals: set[float]) -> bool:
    return any(abs(v - x) <= max(1e-9, abs(x) * 0.005) for x in vals)


def unsupported_numbers(rec: dict, source_text: str) -> list[str]:
    """생성문에 나왔지만 원문(제목+초록)에 없는 숫자 목록.

    한 자리 정수는 무시("4개", "두 배"류 표기 차이). 단위 환산(150만 = 1.5M)과
    영어 숫자 단어(ten = 10)는 같은 수로 본다.
    """
    src_nums = numbers_in(source_text)
    flat_src = source_text.replace(",", "")
    src_vals = source_values(source_text)
    bad = []
    for f in TEXT_FIELDS:
        for num, unit in KO_NUM_RE.findall(rec.get(f, "") or ""):
            n = _norm_num(num)
            if not n or n in src_nums or n.replace(",", "") in flat_src:
                continue
            if re.fullmatch(r"\d", n):
                continue
            v = _f(n)
            if v is not None and (_close(v, src_vals) or (unit and _close(v * KO_SCALE[unit], src_vals))):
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

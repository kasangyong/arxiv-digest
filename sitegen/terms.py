"""어색한 음차 표현을 영어 용어로 바꾼다 (사이트 표시 단계에서만, 저장 데이터는 그대로).

기준: 한국어 개발 글에서 굳어진 말(프레임워크, 벤치마크, 토큰, 임베딩, 트랜스포머 등)은 둔다.
발음만 옮겨 적어 오히려 읽기 어려운 말만 영어로 바꾼다. 영어로 읽어도 발음이 같으므로
뒤에 붙는 조사(을/를, 은/는)는 그대로 둬도 어색하지 않다.
"""
import re

TERMS = {
    "그래디언트": "gradient",
    "그라디언트": "gradient",
    "로짓": "logit",
    "롤아웃": "rollout",
    "프로빙": "probing",
    "프로브": "probe",
    "캘리브레이션": "calibration",
    "프루닝": "pruning",
    "스파스": "sparse",
    "에이전틱": "agentic",
    "트래젝토리": "trajectory",
    "스펙트럴": "spectral",
    "리워드": "reward",
    "스티어링": "steering",
    "퓨샷": "few-shot",
    "제로샷": "zero-shot",
    "디퓨전": "diffusion",
    "얼라인먼트": "alignment",
    "에포크": "epoch",
    "서킷": "circuit",
    "인퍼런스": "inference",
    "리트리벌": "retrieval",
    "로버스트": "robust",
    "옵티마이저": "optimizer",
    "모달리티": "modality",
    "어노테이션": "annotation",
    "어텐션": "attention",
    "바이어스": "bias",
    "메트릭": "metric",
    "오라클": "oracle",
    "노멀라이징 플로우": "normalizing flow",
    "플로우": "flow",
}
# 긴 말부터 (그래디언트 → 그라디언트 순서 무관하게), "워크플로우"처럼 굳은 합성어 안은 건드리지 않는다
_PROTECT = ("워크플로우",)
_RE = re.compile("|".join(sorted(map(re.escape, TERMS), key=len, reverse=True)))


def fix_terms(text: str) -> str:
    if not text:
        return text
    holds = {}
    for i, w in enumerate(_PROTECT):
        key = f"\x00{i}\x00"
        if w in text:
            holds[key] = w
            text = text.replace(w, key)
    text = _RE.sub(lambda m: TERMS[m.group(0)], text)
    for key, w in holds.items():
        text = text.replace(key, w)
    return text


TEXT_FIELDS = ["headline_ko", "summary_ko", "plain_ko", "why_ko", "practical_ko",
               "rel_target_ko", "rel_method_ko", "rel_limit_ko"]


def fix_record(r: dict) -> dict:
    for f in TEXT_FIELDS:
        if r.get(f):
            r[f] = fix_terms(r[f])
    return r

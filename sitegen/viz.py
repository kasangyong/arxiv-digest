"""시각화용 집계: 키워드 정규화, 분야 트리, 주별 흐름, 교차 행렬, 키워드 연결망.

결과는 dist/data/viz.json 하나로 나간다.
"""
import re
from collections import Counter, defaultdict
from itertools import combinations

from pipeline.digest import iso_week
from pipeline.taxonomy import MAJORS, MINORS

# ---------- 키워드 정규화 ----------
# 비교 키: 소문자, 하이픈·밑줄→공백. 값: (정규 키, 표시 이름)
ALIAS = {
    "llm": ("llm", "LLM"), "llms": ("llm", "LLM"), "large language model": ("llm", "LLM"),
    "large language models": ("llm", "LLM"), "language models": ("language model", "language model"),
    "vlm": ("vlm", "VLM"), "vlms": ("vlm", "VLM"), "vision language model": ("vlm", "VLM"),
    "vision language models": ("vlm", "VLM"), "lvlm": ("vlm", "VLM"), "lvlms": ("vlm", "VLM"),
    "mllm": ("mllm", "MLLM"), "mllms": ("mllm", "MLLM"),
    "multimodal large language models": ("mllm", "MLLM"), "multimodal large language model": ("mllm", "MLLM"),
    "rag": ("rag", "RAG"), "retrieval augmented generation": ("rag", "RAG"),
    "llm as a judge": ("llm as a judge", "LLM-as-a-judge"), "llm judge": ("llm as a judge", "LLM-as-a-judge"),
    "llm judges": ("llm as a judge", "LLM-as-a-judge"),
    "chain of thought": ("chain of thought", "chain-of-thought"), "cot": ("chain of thought", "chain-of-thought"),
    "mixture of experts": ("moe", "MoE"), "moe": ("moe", "MoE"),
    "rlhf": ("rlhf", "RLHF"), "reinforcement learning from human feedback": ("rlhf", "RLHF"),
    "rlvr": ("rlvr", "RLVR"), "reinforcement learning with verifiable rewards": ("rlvr", "RLVR"),
    "grpo": ("grpo", "GRPO"), "dpo": ("dpo", "DPO"), "lora": ("lora", "LoRA"),
    "kv cache": ("kv cache", "KV cache"), "gnn": ("gnn", "GNN"), "gnns": ("gnn", "GNN"),
    "graph neural networks": ("gnn", "GNN"), "graph neural network": ("gnn", "GNN"),
    "llm agents": ("llm agent", "LLM agent"), "ai agents": ("ai agent", "AI agent"),
    "agents": ("agent", "agent"), "ai agent": ("ai agent", "AI agent"),
    "out of distribution": ("ood", "OOD"), "ood": ("ood", "OOD"),
    "out of distribution generalization": ("ood generalization", "OOD generalization"),
    "vla": ("vla", "VLA"), "vision language action": ("vla", "VLA"),
    "vision language action models": ("vla", "VLA"), "vision language action model": ("vla", "VLA"),
    # 2026-12-18 백필 초반 상위 키워드 점검에서 추가
    "multimodal llms": ("mllm", "MLLM"), "multimodal llm": ("mllm", "MLLM"),
    "robot manipulation": ("robotic manipulation", "robotic manipulation"),
    "robotic manipulation": ("robotic manipulation", "robotic manipulation"),
    "low rank adaptation": ("lora", "LoRA"), "lora adapters": ("lora", "LoRA"), "lora adapter": ("lora", "LoRA"),
    "gaussian processes": ("gaussian process", "Gaussian process"), "gaussian process": ("gaussian process", "Gaussian process"),
    "direct preference optimization": ("dpo", "DPO"),
    "language model agent": ("llm agent", "LLM agent"), "language model agents": ("llm agent", "LLM agent"),
    "llm based agents": ("llm agent", "LLM agent"),
    "distillation": ("knowledge distillation", "knowledge distillation"),
    "verifiable rewards": ("rlvr", "RLVR"),
    "uncertainty calibration": ("calibration", "calibration"),
    "physics informed neural networks": ("pinn", "PINN"), "physics informed neural network": ("pinn", "PINN"),
    "pinns": ("pinn", "PINN"), "pinn": ("pinn", "PINN"),
    "time series": ("time series", "time series"),
    "small language models": ("slm", "small language models"), "slms": ("slm", "small language models"),
    "model context protocol": ("mcp", "Model Context Protocol"), "mcp": ("mcp", "Model Context Protocol"),
    "parameter efficient fine tuning": ("peft", "PEFT"), "peft": ("peft", "PEFT"),
    "supervised fine tuning": ("sft", "SFT"), "sft": ("sft", "SFT"),
    "state space models": ("ssm", "state space models"), "ssm": ("ssm", "state space models"), "ssms": ("ssm", "state space models"),
    "kolmogorov arnold networks": ("kan", "KAN"), "kan": ("kan", "KAN"), "kans": ("kan", "KAN"),
    "sparse autoencoders": ("sae", "sparse autoencoders"), "sae": ("sae", "sparse autoencoders"), "saes": ("sae", "sparse autoencoders"),
}
NO_SINGULAR = {"series", "species", "bias", "lens", "gas", "news", "physics", "robotics", "dynamics",
               "analysis", "diagnosis", "synthesis", "process", "address", "loss", "class", "access",
               "status", "corpus", "consensus", "focus", "basis", "hypothesis", "thesis", "axis"}


def kw_key(raw: str) -> str:
    s = re.sub(r"[-_/]+", " ", raw.strip().lower())
    s = re.sub(r"\s+", " ", s).strip()
    if s in ALIAS:
        return ALIAS[s][0]
    words = s.split(" ")
    w = words[-1]
    if (len(w) > 3 and w.endswith("s") and w not in NO_SINGULAR
            and not w.endswith(("ss", "us", "is", "ics", "ies"))):
        words[-1] = w[:-1]
    s2 = " ".join(words)
    return ALIAS.get(s2, (s2,))[0]


class KeywordIndex:
    """정규 키 → 표시 이름 (별칭에 정해진 이름, 없으면 가장 많이 쓰인 원래 표기)."""

    def __init__(self, records):
        forms = defaultdict(Counter)
        for r in records:
            for k in r.get("keywords", []):
                if k and k.strip():
                    forms[kw_key(k)][k.strip()] += 1
        fixed = {v[0]: v[1] for v in ALIAS.values()}
        self.display = {}
        for key, c in forms.items():
            self.display[key] = fixed.get(key) or c.most_common(1)[0][0]

    def canon(self, raw_list):
        out = []
        for k in raw_list or []:
            if not k or not k.strip():
                continue
            d = self.display.get(kw_key(k), k.strip())
            if d not in out:
                out.append(d)
        return out


# ---------- 집계 ----------
def coverage_by_week(records, state_sources) -> dict:
    """주별 처리율 = 처리된 논문 수 / 원본 행 수 (원본 행 수를 아는 날짜만)."""
    done = Counter(r["dt"] for r in records)
    rows = defaultdict(int)
    proc = defaultdict(int)
    for dt, st in state_sources.items():
        if st.get("rows"):
            w = iso_week(dt)
            rows[w] += st["rows"]
            proc[w] += done.get(dt, 0)
    return {w: round(proc[w] / rows[w], 3) for w in rows if rows[w]}


def build_viz(records, kwi: KeywordIndex, state_sources: dict) -> dict:
    weeks = sorted({iso_week(r["dt"]) for r in records})
    widx = {w: i for i, w in enumerate(weeks)}
    major_slugs = [m[0] for m in MAJORS]
    minor_major = {m[0]: m[1] for m in MINORS}

    # 1) 분야 트리: 대분류 → 중분류 → 키워드 상위 6개
    minor_count, minor_recent = Counter(), Counter()
    minor_kw = defaultdict(Counter)
    recent_weeks = set(weeks[-4:])
    for r in records:
        kws = kwi.canon(r.get("keywords"))
        for t in r["topics"]:
            minor_count[t] += 1
            if iso_week(r["dt"]) in recent_weeks:
                minor_recent[t] += 1
            minor_kw[t].update(kws)
    tree = []
    for slug, name, desc in MAJORS:
        kids = []
        for m in MINORS:
            if m[1] != slug:
                continue
            kids.append({"slug": m[0], "name": m[2], "n": minor_count.get(m[0], 0),
                         "recent": minor_recent.get(m[0], 0),
                         "kw": [[k, c] for k, c in minor_kw[m[0]].most_common(6) if c >= 2]})
        tree.append({"slug": slug, "name": name, "n": sum(1 for r in records if slug in r["majors"]),
                     "minors": kids})

    # 2) 키워드 주별 추이 (상위 300개)
    kw_total = Counter()
    kw_week = defaultdict(lambda: [0] * len(weeks))
    for r in records:
        i = widx[iso_week(r["dt"])]
        for k in kwi.canon(r.get("keywords")):
            kw_total[k] += 1
            kw_week[k][i] += 1
    top_kw = [k for k, c in kw_total.most_common(300) if c >= 3]

    # 3) 교차 행렬: 대분류×대분류, 신뢰성 중분류×다른 대분류
    n = len(records)
    mm = [[0] * len(major_slugs) for _ in major_slugs]
    mi = {s: i for i, s in enumerate(major_slugs)}
    rel_minors = [m[0] for m in MINORS if m[1] == "reliability"]
    others = [s for s in major_slugs if s != "reliability"]
    rm = [[0] * len(others) for _ in rel_minors]
    for r in records:
        js = [j for j in r["majors"] if j in mi]
        for j in js:
            mm[mi[j]][mi[j]] += 1
        for a, b in combinations(sorted(set(js), key=lambda x: mi[x]), 2):
            mm[mi[a]][mi[b]] += 1
            mm[mi[b]][mi[a]] += 1
        rel_here = [t for t in r["topics"] if t in rel_minors]
        other_here = {minor_major[t] for t in r["topics"] if minor_major.get(t) in others}
        for t in rel_here:
            for o in other_here:
                rm[rel_minors.index(t)][others.index(o)] += 1

    # 4) 키워드 연결망: 전체 + 대분류별 (상위 노드 45개, 같은 논문에 함께 나온 횟수)
    def network(recs, max_nodes=45, min_edge=2, max_edges=140):
        cnt, dom = Counter(), defaultdict(Counter)
        pairs = Counter()
        for r in recs:
            ks = kwi.canon(r.get("keywords"))
            cnt.update(ks)
            for k in ks:
                if r["majors"]:
                    dom[k][r["majors"][0]] += 1
        nodes = [k for k, c in cnt.most_common(max_nodes) if c >= 2]
        ns = set(nodes)
        for r in recs:
            ks = [k for k in kwi.canon(r.get("keywords")) if k in ns]
            for a, b in combinations(sorted(set(ks)), 2):
                pairs[(a, b)] += 1
        edges = [[a, b, w] for (a, b), w in pairs.most_common(max_edges) if w >= min_edge]
        return {"nodes": [{"id": k, "n": cnt[k], "major": dom[k].most_common(1)[0][0] if dom[k] else ""}
                          for k in nodes],
                "edges": edges}

    by_major = defaultdict(list)
    for r in records:
        for j in r["majors"]:
            by_major[j].append(r)
    # 데이터가 적을 때는 연결 기준을 낮춘다 (수천 편 이상이면 3회 이상만)
    big = len(records) >= 3000
    networks = {"all": network(records, max_nodes=60, min_edge=3 if big else 2, max_edges=180)}
    for s in major_slugs:
        if len(by_major[s]) >= 20:
            networks[s] = network(by_major[s], min_edge=2 if len(by_major[s]) >= 300 else 1)

    return {
        "weeks": weeks,
        "coverage": coverage_by_week(records, state_sources),
        "tree": tree,
        "kw_weeks": {k: kw_week[k] for k in top_kw},
        "kw_total": {k: kw_total[k] for k in top_kw},
        "cooc_major": {"labels": major_slugs, "m": mm, "n": n},
        "cooc_rel": {"rows": rel_minors, "cols": others, "m": rm},
        "networks": networks,
    }

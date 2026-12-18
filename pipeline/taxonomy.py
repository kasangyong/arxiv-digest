"""주제 분류 체계: 대분류(major) / 중분류(minor).

LLM은 중분류 slug만 고르고, 대분류는 MINOR_TO_MAJOR로 자동 매핑한다.
목록을 바꾸면 TAXONOMY_VERSION을 올린다.
"""

TAXONOMY_VERSION = "v0.3"

# (slug, 이름, 설명)
MAJORS = [
    ("reliability", "신뢰성·검증", "AI의 출력이 맞는가, 얼마나 믿을 수 있는가"),
    ("safety", "안전·보안", "AI가 해롭지 않은가, 공격과 악용에 견디는가"),
    ("agents", "AI 에이전트", "계획, 도구 사용, 메모리, 협업하는 에이전트"),
    ("llm", "LLM 학습·추론", "언어모델의 구조, 학습, 추론 능력"),
    ("efficiency", "효율화·시스템", "더 빠르고 가볍게, 더 큰 규모로"),
    ("retrieval", "검색·지식", "RAG, 지식 그래프, 검색·추천"),
    ("vision", "비전·멀티모달", "이미지·영상 이해와 비전-언어 모델"),
    ("generative", "생성 모델", "확산·flow 모델과 이미지·영상 생성"),
    ("audio", "음성·오디오", "음성 인식·합성, 음악·오디오"),
    ("decision", "강화학습·의사결정", "강화학습, 월드 모델, 제어"),
    ("robotics", "로보틱스", "로봇 조작, 자율주행"),
    ("foundations", "ML 기초", "이론, 표현 학습, 그래프·시계열·정형 데이터"),
    ("applied", "과학·산업 응용", "의료, 과학, 보안, 산업 응용"),
    ("society", "AI와 사회", "사람-AI 협업, 공정성, 사회적 영향"),
]

# (slug, major, 이름, 포함 범위 — 프롬프트에 그대로 들어감)
MINORS = [
    # 1. 신뢰성·검증
    ("rel-evaluation", "reliability", "평가·벤치마크",
     "새 벤치마크나 평가 방법론이 주된 기여인 논문. 단순히 벤치마크에서 성능을 보고한 논문은 제외"),
    ("rel-hallucination", "reliability", "환각·사실성",
     "hallucination 탐지·완화, factuality, 인용·근거 정확성"),
    ("rel-uncertainty", "reliability", "불확실성·보정",
     "calibration, conformal prediction, 신뢰도·불확실성 추정"),
    ("rel-verifier", "reliability", "검증기·판정 모델",
     "verifier, LLM-as-a-judge, reward model 자체의 정확성·신뢰성"),
    ("rel-formal", "reliability", "형식 검증·정리 증명",
     "Lean/Coq 정리 증명, 프로그램 정합성 검증, model checking"),
    ("rel-robustness", "reliability", "견고성·분포 이동",
     "OOD 일반화, distribution shift, concept drift, 입력 섭동·센서 고장에 대한 강건성"),
    ("rel-interpretability", "reliability", "해석가능성·설명",
     "mechanistic interpretability, SAE, probing, 데이터 기여도 분석, CoT faithfulness, 설명 가능한 모델"),
    # 2. 안전·보안
    ("safe-alignment", "safety", "정렬·안전 정책",
     "misalignment, deception, 과잉 거부, 안전 학습 데이터, 안전한 행동이 목표인 연구"),
    ("safe-attack", "safety", "공격·악용 대응",
     "탈옥, 프롬프트 인젝션, 백도어, 데이터 오염, 적대적 공격과 방어, 딥페이크·AI 생성물 탐지"),
    ("safe-privacy", "safety", "프라이버시·연합학습",
     "differential privacy, 개인정보 유출, 연합학습, 언러닝"),
    # 3. AI 에이전트
    ("agent-planning", "agents", "에이전트 설계·계획",
     "에이전트 아키텍처, 장기 계획, 에이전트 학습 방법 전반"),
    ("agent-tools", "agents", "도구 사용·웹/GUI 에이전트",
     "tool calling, 웹·GUI·컴퓨터 조작 에이전트, 업무 자동화 에이전트"),
    ("agent-coding", "agents", "코딩 에이전트",
     "코딩·소프트웨어 엔지니어링 에이전트, 프로그램 작성·디버깅을 하는 에이전트"),
    ("agent-memory", "agents", "메모리·장기 맥락",
     "에이전트 메모리, 장기 기억, 경험 저장·검색"),
    ("agent-self-improve", "agents", "자기개선·스킬",
     "self-improvement, self-evolving, 스킬 학습·최적화"),
    ("agent-multi", "agents", "멀티에이전트",
     "여러 에이전트의 협업·경쟁·조율"),
    # 4. LLM
    ("llm-architecture", "llm", "사전학습·아키텍처",
     "사전학습·mid-training, 모델 구조(MoE, SSM, 확산 LM, byte-level 등), scaling"),
    ("llm-finetuning", "llm", "미세조정·증류",
     "SFT, LoRA 등 PEFT, knowledge distillation, 학습 데이터 구성"),
    ("llm-rl-alignment", "llm", "강화학습 기반 학습",
     "RLHF, DPO, GRPO, RLVR 등 보상·선호 기반 LLM 학습 기법"),
    ("llm-reasoning", "llm", "추론·수학·코드",
     "chain-of-thought, 수학·논리 추론, 코드 생성 능력"),
    ("llm-nlp", "llm", "NLP 응용·다국어",
     "분류·요약·번역 등 NLP 과제, 다국어, 언어 현상 분석"),
    # 5. 효율화·시스템
    ("eff-compression", "efficiency", "양자화·압축",
     "양자화, 프루닝, 모델·데이터 압축"),
    ("eff-inference", "efficiency", "추론 가속",
     "KV cache, speculative decoding, attention 커널 최적화, 서빙 지연 감소"),
    ("eff-systems", "efficiency", "분산·하드웨어·시스템",
     "분산 학습, 엣지-클라우드, 하드웨어, ML 시스템"),
    # 6. 검색·지식
    ("ret-rag", "retrieval", "RAG·문서 QA",
     "retrieval-augmented generation, 문서 기반 질의응답, 검색 기반 프롬프팅"),
    ("ret-knowledge", "retrieval", "지식 그래프·구조화 지식",
     "knowledge graph, 지식 주입·편집"),
    ("ret-recsys", "retrieval", "검색·추천 시스템",
     "정보 검색, 랭킹, 추천 시스템"),
    # 7. 비전·멀티모달
    ("vis-vlm", "vision", "비전-언어 모델",
     "VLM/LVLM, 시각 질의응답, 문서·차트 이해"),
    ("vis-cv", "vision", "컴퓨터 비전",
     "인식, 분할, 검출 등 이미지 이해"),
    ("vis-3d-video", "vision", "3D·영상 이해",
     "영상 이해, 3D 장면, 포인트 클라우드"),
    # 8. 생성 모델
    ("gen-diffusion", "generative", "확산·flow 방법론",
     "diffusion, flow matching의 이론·샘플링·학습 방법"),
    ("gen-media", "generative", "이미지·영상 생성",
     "이미지·영상·3D 생성과 편집, 생성 모델 기반 압축"),
    # 9. 음성·오디오
    ("aud-speech", "audio", "음성",
     "음성 인식·합성, 음성 LLM, 음성 품질 평가, 음성 딥페이크"),
    ("aud-music", "audio", "음악·일반 오디오",
     "음악 생성·분석, 환경음"),
    # 10. 강화학습·의사결정
    ("dec-rl", "decision", "강화학습",
     "LLM 학습이 아닌 일반 강화학습 알고리즘과 응용"),
    ("dec-world-model", "decision", "월드 모델·계획",
     "world model, JEPA, 모델 기반 계획"),
    ("dec-bandit-control", "decision", "밴딧·제어",
     "bandit, 최적 제어, 의사결정 이론"),
    # 11. 로보틱스
    ("rob-vla", "robotics", "로봇 조작·VLA",
     "vision-language-action, manipulation, 로봇 정책 학습"),
    ("rob-autonomy", "robotics", "자율주행·내비게이션",
     "자율주행, 드론, 이동 로봇"),
    # 12. ML 기초
    ("fnd-theory", "foundations", "학습 이론·최적화",
     "일반화 이론, 최적화, 통계적 학습, 신호 복원 이론"),
    ("fnd-representation", "foundations", "표현 학습",
     "임베딩, 표현 기하, self-supervised learning"),
    ("fnd-graph", "foundations", "그래프 학습",
     "GNN, 그래프 이상 탐지, 그래프 구조 학습"),
    ("fnd-timeseries", "foundations", "시계열·예측",
     "시계열 예측, 시계열 파운데이션 모델"),
    ("fnd-tabular", "foundations", "정형 데이터",
     "tabular 학습, tabular 파운데이션 모델, 합성 표 데이터, 특징 공학"),
    # 13. 과학·산업 응용
    ("app-medical", "applied", "의료·헬스케어",
     "임상, 의료 영상, 진단, EHR"),
    ("app-science", "applied", "과학",
     "물리·PDE·neural operator, 분자·단백질·재료, 양자, 지구과학"),
    ("app-security", "applied", "사이버보안 응용",
     "악성코드·침입·사기 탐지 등 AI를 활용한 보안 시스템"),
    ("app-industry", "applied", "산업·기타 응용",
     "에너지·전력, 제조, 금융, 교통 등 산업 응용"),
    # 14. AI와 사회
    ("soc-hci", "society", "사람-AI 협업·HCI",
     "사용자 연구, 사람-AI 협업, 교육, 도입 사례 연구"),
    ("soc-impact", "society", "공정성·사회적 영향",
     "편향, 공정성, 사회 시뮬레이션, 정책·윤리, 경제적 영향"),
    # 기타
    ("other", "other", "기타", "위 어디에도 맞지 않을 때만 사용"),
]

MAJOR_BY_SLUG = {m[0]: m for m in MAJORS}
MINOR_SLUGS = [m[0] for m in MINORS]
MINOR_TO_MAJOR = {m[0]: m[1] for m in MINORS}
MINOR_NAME = {m[0]: m[2] for m in MINORS}
RELIABILITY_MINORS = {m[0] for m in MINORS if m[1] == "reliability"}


def majors_of(topics: list[str]) -> list[str]:
    """중분류 목록 → 대분류 목록 (순서 유지, 중복 제거)."""
    out: list[str] = []
    for t in topics:
        mj = MINOR_TO_MAJOR.get(t)
        if mj and mj not in out:
            out.append(mj)
    return out


def taxonomy_for_prompt() -> str:
    """프롬프트에 넣을 분류표 텍스트."""
    lines = []
    for slug, name, desc in MAJORS:
        lines.append(f"\n[{name}] {desc}")
        for m in MINORS:
            if m[1] == slug:
                lines.append(f"- {m[0]}: {m[2]} — {m[3]}")
    lines.append("\n[기타]\n- other: 위 어디에도 맞지 않을 때만 사용")
    return "\n".join(lines)

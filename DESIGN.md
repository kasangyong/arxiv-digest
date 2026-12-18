# arXiv 논문 한국어 정리 사이트 — 설계 문서 (v0.4)

> 상태: 초안. `[결정 필요]` 표시 항목은 확정 전.

## 1. 목표와 범위

**목표**
- `kasangyong/dataset`의 `data/curated/arxiv_papers` 데이터를 주제별로 분류하고 한국어로 정리해 보여주는 사이트
- 매일 새로 수집된 논문이 자동으로 반영됨

**이번 범위 (MVP)**
- 논문별: 한국어 헤드라인, 한 줄 요약, 쉬운 해설, 왜 중요한가, 실무 포인트, 주제 태그
- 주제별 / 날짜별 목록, 검색
- 매일 자동 처리 및 배포
- 주간 트렌드 다이제스트

**범위 밖 (나중에)**
- RAG 질의응답, 개인 맞춤 피드/알림, 논문 연결 그래프, 학습 경로
- PDF 본문 분석 (초록만 사용)

## 2. 전체 구조

```
[kasangyong/dataset]                 [이 프로젝트 repo]                         [GitHub Pages]
data/curated/arxiv_papers/   ──►  pipeline/ (Python)                    ──►  정적 사이트
  dt=YYYY-MM-DD.jsonl              1. fetch    새 dt 파일 받기
                                   2. dedupe   arxiv_id 기준 중복 제거
                                   3. enrich   Gemini로 요약/태깅 (20편 묶음)
                                   4. verify   스키마·주제·수치 검증
                                   5. store    data/enriched/dt=*.jsonl 커밋
                                   6. digest   주간 트렌드 (주 1회)
                                  site/ (정적 사이트 생성기)
                                   enriched 데이터 → HTML + 검색 인덱스
```

- 원본 데이터 repo는 **읽기만** 한다. 처리 결과는 이 프로젝트 repo에 저장한다.
- 처리 결과(enriched JSONL)를 git에 커밋하므로, 이미 요약한 논문은 다시 LLM을 호출하지 않는다.

## 3. 데이터 모델

**입력 (원본, 확인된 필드)**
`arxiv_id, title, abstract, authors, categories, primary_category, published, updated, pdf_url, collected_at, dt`

**출력 (enriched)**

```json
{
  "arxiv_id": "2608.30922v1",
  "base_id": "2608.30922",
  "dt": "2026-09-01",
  "title": "CARVE: Verified Expansion for ...",
  "headline_ko": "답 길이를 미리 정하지 않아도 되는 확산 언어모델 생성법",
  "method_name": "CARVE",
  "topics": ["llm-architecture", "llm-reasoning"],
  "taxonomy_version": "v0.2",
  "summary_ko": "답변 길이를 미리 고정하지 않고, 필요할 때만 검증 후 늘리는 디코딩 방법",
  "plain_ko": "글 쓸 칸을 처음에 딱 정하는 대신 ...",
  "why_ko": "정확도는 오르고 계산량은 일부 설정에서 절반으로 줄었다",
  "practical_ko": "답 길이가 들쭉날쭉한 코드 생성·수학 풀이에 유리",
  "keywords": ["masked diffusion", "variable-length decoding"],
  "meta": {
    "model": "gemini-3.5-flash-lite",
    "prompt_version": "v1",
    "processed_at": "2026-12-18T10:00:00Z",
    "checks": { "numbers_ok": true }
  }
}
```

- 원본 필드(authors, categories, pdf_url 등)는 사이트 빌드 시 원본과 `arxiv_id`로 합친다. enriched에는 생성 결과만 둔다.
- `topics`: 중분류 1~3개, 첫 번째가 대표 주제. 4장 목록(enum) 밖의 값은 검증에서 거부. 대분류는 빌드 시 매핑.
- `reliability` 대분류 논문은 `rel_target_ko`, `rel_method_ko`, `rel_limit_ko`를 추가로 가진다 (4.5).
- `practical_ko`는 초록에 없는 추론이므로 사이트에서 "AI 해석" 표시.

### 3.1 제목 표시 방식
논문 제목은 직역하면 읽기 어렵다. 그래서 세 층으로 보여준다.

1. **헤드라인** `headline_ko` (크게): 무엇을 했고 무엇을 알아냈는지 한국어 한 문장
2. **방법 이름** `method_name` (태그): 논문이 붙인 이름. 없으면 빈 값
3. **원제** `title` (작게, 영어 그대로): 검색·인용용

**헤드라인 스타일 기준 (예시)**
| 원제 | 헤드라인 |
|---|---|
| CARVE: Verified Expansion for Variable-Length Generation in Diffusion Language Models | 답 길이를 미리 정하지 않아도 되는 확산 언어모델 생성법 |
| Split Conformal Prediction with Label-Shift-Adjusted Bayesian Scores | 정답 비율이 바뀌는 환경에서도 예측 신뢰구간을 지키는 법 |
| LCoT-GV: Graph Attention Networks for Verifying Long Reasoning Chains in LLMs | 정답이 맞아도 풀이가 틀렸을 수 있다: 긴 추론 과정을 그래프로 검증 |
| Does a Governed Confidence Score Know When a Text-to-SQL Answer Is Right? ... | 실서비스 Text-to-SQL 신뢰도 점수, 정답과 오답을 잘 못 가른다 |

- 독자 수준: AI에 관심 있는 개발자·실무자. 흔히 쓰는 전문용어(LLM, 확산 모델, CoT 등)는 그대로 쓴다. 지나치게 쉽게 풀어 정보를 잃지 않는다.
- 규칙:
  - 초록에 있는 결과만 쓴다. "competitive"를 "뛰어넘은"으로 바꾸는 식의 과장 금지.
  - "혁신적", "획기적", "충격" 같은 수식어 금지.
  - 40자 안팎.
  - 질문형 제목은 초록에 답이 있으면 답으로 바꾼다.
- 위 예시는 프롬프트의 few-shot 예시로 쓰고, M0에서 실제 결과를 보며 다듬는다.

## 4. 주제 분류 (v0.2, 2단계)

### 4.1 근거
- 원본 전체 116일치, 중복 제거 후 **41,979편**을 분석했다 (TF-IDF + NMF 35개 클러스터, 제목 키워드 빈도).
- arXiv 카테고리는 cs.LG 29%, cs.AI 22%, cs.CL 16%로 쏠려 있어서 분류 기준으로 쓸 수 없다.
- 제목 기준 주요 수치 (정규식 기반이라 대략적인 값):

| 키워드 묶음 | 제목 비율 |
|---|---|
| 에이전트 (agent, agentic) | 14.0% |
| **신뢰성 관련 합계** (환각, 불확실성, 검증기/judge, 형식 검증, 견고성) | **10.3%** |
| 평가·벤치마크 | 9.2% |
| 효율화 (양자화, KV cache, MoE, speculative, distillation) | 5.6% |
| 정렬·안전 | 3.1% |
| 메모리 / 불확실성·보정 / 견고성 | 각 2.6~2.7% |
| 해석가능성 / 공격·탈옥 / 자기개선·스킬 | 각 2.1~2.3% |
| 의료 / 시계열 / 과학(물리·분자) | 각 2.4~2.5% |
| 월드 모델 | 1.3% |

- 결론:
  - 에이전트(14%)는 하나로 두기엔 너무 크다. 하위 주제로 나눈다.
  - 신뢰성·검증(10%)은 독립된 대분류로 둘 만큼 크다. 사이트의 대표 분야로 둔다.
  - v0.1 초안에 없던 월드 모델, 에이전트 메모리, 자기개선이 실제로는 뚜렷한 덩어리로 나타난다.

### 4.2 구조
- **대분류 14개 → 중분류 50개.** LLM은 중분류만 고르고, 대분류는 코드로 자동 매핑한다.
- 논문당 중분류 1~3개를 붙이고, 첫 번째를 대표 주제로 본다.
- 사이트 탐색은 대분류를 메뉴로, 중분류를 필터로 쓴다.

### 4.3 목록

**1. 신뢰성·검증 `reliability`** ★ 대표 분야 — "AI의 출력이 맞는가, 얼마나 믿을 수 있는가"
| slug | 중분류 | 포함 |
|---|---|---|
| rel-evaluation | 평가·벤치마크 | 새 벤치마크, 평가 방법론, 평가 자체의 신뢰성 |
| rel-hallucination | 환각·사실성 | hallucination 탐지·완화, factuality, 인용 정확성 |
| rel-uncertainty | 불확실성·보정 | calibration, conformal prediction, 신뢰도 추정 |
| rel-verifier | 검증기·판정 모델 | verifier, LLM-as-a-judge, reward model 신뢰성 |
| rel-formal | 형식 검증·정리 증명 | Lean/Coq, 코드 정합성 검증, model checking |
| rel-robustness | 견고성·분포 이동 | OOD, distribution shift, drift, 섭동 강건성 |
| rel-interpretability | 해석가능성·추론 충실성 | mechanistic interp, SAE, probing, CoT faithfulness |

**2. 안전·보안 `safety`** — "AI가 해롭지 않은가, 공격에 견디는가"
| slug | 중분류 |
|---|---|
| safe-alignment | 정렬·안전 정책 (misalignment, deception, 거부 행동) |
| safe-attack | 공격·탈옥·프롬프트 인젝션·백도어 |
| safe-privacy | 프라이버시·연합학습·언러닝 |

**3. AI 에이전트 `agents`**
| slug | 중분류 |
|---|---|
| agent-planning | 에이전트 설계·계획 |
| agent-tools | 도구 사용·웹/GUI 에이전트 |
| agent-coding | 코딩·소프트웨어 엔지니어링 에이전트 |
| agent-memory | 메모리·장기 맥락 |
| agent-self-improve | 자기개선·스킬 학습 |
| agent-multi | 멀티에이전트 협업 |

**4. LLM 학습·추론 `llm`**
| slug | 중분류 |
|---|---|
| llm-architecture | 사전학습·아키텍처 (MoE, SSM, 확산 LM 등) |
| llm-finetuning | 미세조정·증류 (LoRA, distillation, 데이터) |
| llm-rl-alignment | 강화학습 기반 학습 (RLHF, GRPO, preference) |
| llm-reasoning | 추론·수학·CoT |
| llm-nlp | 다국어·NLP 응용 |

**5. 효율화·시스템 `efficiency`**
| slug | 중분류 |
|---|---|
| eff-compression | 양자화·프루닝·압축 |
| eff-inference | 추론 가속 (KV cache, speculative decoding) |
| eff-systems | 분산 학습·하드웨어·서빙 |

**6. 검색·지식 `retrieval`**
| slug | 중분류 |
|---|---|
| ret-rag | RAG·문서 QA |
| ret-knowledge | 지식 그래프·구조화 지식 |
| ret-recsys | 검색·추천 시스템 |

**7. 비전·멀티모달 `vision`**
| slug | 중분류 |
|---|---|
| vis-vlm | 비전-언어 모델(VLM) |
| vis-cv | 컴퓨터 비전 (인식·분할·검출) |
| vis-3d-video | 3D·영상 이해 |

**8. 생성 모델 `generative`**
| slug | 중분류 |
|---|---|
| gen-diffusion | 확산·flow matching 이론과 방법 |
| gen-media | 이미지·영상·3D 생성 |

**9. 음성·오디오 `audio`**
| slug | 중분류 |
|---|---|
| aud-speech | 음성 인식·합성·음성 LLM |
| aud-music | 음악·일반 오디오 |

**10. 강화학습·의사결정 `decision`**
| slug | 중분류 |
|---|---|
| dec-rl | 강화학습 일반 (LLM 외) |
| dec-world-model | 월드 모델·계획 (JEPA 등) |
| dec-bandit-control | bandit·제어·최적 의사결정 |

**11. 로보틱스 `robotics`**
| slug | 중분류 |
|---|---|
| rob-vla | VLA·조작(manipulation) |
| rob-autonomy | 자율주행·내비게이션 |

**12. ML 기초 `foundations`**
| slug | 중분류 |
|---|---|
| fnd-theory | 학습 이론·최적화 |
| fnd-representation | 표현 학습·임베딩 |
| fnd-graph | 그래프 학습 (GNN) |
| fnd-timeseries | 시계열·예측 |
| fnd-tabular | 정형 데이터·tabular 파운데이션 모델 |

**13. 과학·산업 응용 `applied`**
| slug | 중분류 |
|---|---|
| app-medical | 의료·헬스케어 |
| app-science | 과학 (물리·PDE·분자·재료) |
| app-security | 사이버보안 응용 (악성코드·침입 탐지) — v0.3 추가 |
| app-industry | 산업·금융·이상 탐지 등 기타 응용 |

**14. AI와 사회 `society`**
| slug | 중분류 |
|---|---|
| soc-hci | HCI·사람-AI 협업·교육 |
| soc-impact | 공정성·편향·사회적 영향·정책 |

(+ `other` 기타)

### 4.4 태깅 규칙 (프롬프트에 반영)
- `rel-evaluation`은 **벤치마크나 평가 방법이 주된 기여일 때만** 붙인다. 초록의 57%가 "benchmark"를 언급하기 때문에, 이 규칙이 없으면 절반이 이 주제로 분류된다.
- 경계 기준:
  - 신뢰성 vs 안전: 출력의 정확성과 믿을 수 있는 정도를 다루면 `reliability`, 해악·공격·악용을 다루면 `safety`.
  - `llm-rl-alignment` vs `safe-alignment`: 학습 기법이 중심이면 llm, 안전한 행동이 목표면 safety.
  - `rel-verifier` vs `llm-rl-alignment`: reward model을 학습에 쓰는 데 초점이면 llm, reward model이 얼마나 정확한지가 초점이면 reliability.
- 응용 논문은 방법 주제와 응용 주제를 함께 붙인다 (예: 의료 RAG → `ret-rag`, `app-medical`).

### 4.5 신뢰성·검증 논문 추가 필드 (대표 분야 강화)
`reliability` 대분류로 태깅된 논문에는 아래 필드를 추가로 생성한다.
- `rel_target_ko`: 무엇을 검증하나 (예: "코드 생성 LLM의 정답 여부")
- `rel_method_ko`: 어떻게 검증하나 (예: "실행 없이 정적 분석 + verifier 앙상블")
- `rel_limit_ko`: 초록에 드러난 한계. 초록에 없으면 비워둔다.

### 4.6 검증 계획
- 위 수치는 키워드 기반이라 부정확하다. M0에서 무작위 200편을 LLM으로 태깅한 뒤 다음을 확인한다.
  - `other` 비율 5% 이하
  - 중분류 하나가 10%를 넘으면 더 쪼갠다
  - 0.3% 미만인 중분류는 다른 주제와 합친다
- 목록이 바뀌면 `taxonomy_version`을 올리고, 영향받은 논문만 다시 태깅한다.

## 5. 파이프라인 상세

### 5.1 fetch
- GitHub API로 파일 목록을 받아 아직 처리하지 않은 `dt` 파일을 찾는다.
- raw URL로 다운로드한다. 원본 repo가 public이라 인증은 필요 없지만, API 호출 한도 때문에 Actions의 `GITHUB_TOKEN`을 사용한다.

### 5.2 dedupe
- `base_id`(버전 제외)를 기준으로 처리 여부를 판단한다.
- 이미 처리한 논문의 새 버전(v2)이 들어오면, 초록이 바뀐 경우에만 다시 처리한다.

### 5.3 enrich (LLM)
- 요청 1회에 **20편**을 묶는다. 응답은 Gemini의 structured output(`responseSchema`)으로 JSON을 강제한다.
- 프롬프트 규칙:
  - 근거는 초록으로만 한정한다. 초록에 없는 수치나 사실은 금지.
  - 전문 용어는 영어를 유지한다 (LLM, fine-tuning, diffusion 등).
  - 문체는 "~한다"체로 간결하게 쓴다.
- **LLM 호출부는 인터페이스로 분리**해서 Gemini 외 다른 모델로 교체할 수 있게 한다.
- 레이트 리밋:
  - 분당 요청 수 제한을 지키도록 토큰 버킷을 둔다.
  - 429 응답을 받으면 지수 백오프로 재시도한다.
  - 일일 한도에 걸리면 정상 종료하고, 다음 실행에서 이어서 처리한다.

### 5.4 verify
- JSON 스키마 검사, 그리고 `topics`가 정의된 목록 안의 값인지 확인한다.
- **수치 검사**: 생성문에 나온 숫자가 초록에도 있는지 대조한다. 없으면 해당 논문만 1회 재생성하고, 그래도 실패하면 `numbers_ok: false`로 표시한다.
- 실패한 논문은 `data/failed.jsonl`에 기록하고 다음 실행에서 재시도한다.

### 5.5 digest (주 1회)
- 주제별 논문 수의 지난주 대비 증감을 코드로 계산한다.
- 주제별 대표 논문(키워드 빈도 기준)을 골라 LLM에 넘겨 주간 다이제스트 글을 1편 생성한다. LLM 호출은 주 1~2회 수준이다.

## 6. 처리량과 한도

| 항목 | 수치 |
|---|---|
| 일일 신규 논문 | 약 450~800편 |
| 일일 요청 수 (20편 묶음) | 약 25~40회 |
| Flash-Lite 무료 한도 (제3자 자료, 미확인) | 약 500회/일, 15회/분 |
| 과거 데이터 백필 (6~7만 편) | 하루 최대 약 1만 편 처리 → 약 7일 |

- 무료 한도는 AI Studio의 프로젝트 화면에서 실제 값을 확인한 뒤 설정 파일에 반영한다.
- 분당 토큰 한도는 아직 모른다. 첫 실행 로그로 확인한다.

## 7. 사이트

**페이지 구성**
- `/` : 오늘 들어온 논문, 이번 주 뜨는 주제, 최신 다이제스트
- `/topics/[대분류]/` : 대분류별 논문 목록, 중분류 필터 (최신순, 페이지네이션)
- `/reliability/` : 신뢰성·검증 특집 페이지 (무엇을/어떻게 검증하나 중심의 카드)
- `/date/[YYYY-MM-DD]/` : 날짜별 목록
- `/weekly/[YYYY-Www]/` : 주간 다이제스트
- `/search/` : 정적 검색 (Pagefind)
- 논문 카드: 한국어 제목, 원제, 주제 태그, 한 줄 요약. 펼치면 해설, 중요성, 실무 포인트(AI 해석 표시), arXiv/PDF 링크.

**[결정 필요] 논문별 개별 페이지**
- 만들면 검색엔진 노출(SEO)에 유리하다. 대신 7만 개 이상의 HTML이 생겨 빌드 시간과 용량이 커진다. GitHub Pages의 사이트 용량 권장 한도는 1GB다.
- 제안: MVP에서는 **목록 페이지 + 카드 펼치기**로 시작하고, 공개 서비스로 키울 때 개별 페이지를 추가한다.

**[결정 필요] 사이트 생성기**
- A) **Astro + Pagefind** (추천): 컴포넌트로 UI를 만들기 편하고, 정적 빌드와 검색 연동이 쉽다. 대신 Node를 추가로 써야 한다.
- B) Python + Jinja2 + Pagefind: Python 하나로 끝난다. 대신 UI 작업이 번거롭다.

## 8. 자동화 (GitHub Actions)

| 워크플로 | 시점 | 작업 |
|---|---|---|
| daily | 매일 00:30 UTC (원본 수집 `collected_at` 약 23:00 UTC 이후) | fetch → enrich → verify → 커밋 → 사이트 빌드·배포 |
| weekly | 매주 월요일 | digest 생성 → 배포 |
| backfill | 수동 실행 | 과거 dt 범위 지정 처리 (일일 한도 안에서) |

- `GEMINI_API_KEY`는 Actions Secret으로 관리한다. 로컬에서는 `.env`(gitignore)를 쓴다.
- 실패하면 Actions 기본 알림(이메일)으로 확인한다.

## 9. 품질 관리

1. **골든 샘플**: 주제가 다양한 20편을 골라 고정하고, 프롬프트를 바꿀 때마다 결과를 비교한다.
2. **모델 비교**: 같은 20편을 Flash와 Flash-Lite로 각각 생성해 직접 보고 고른다.
3. `prompt_version`을 기록해 둔다. 프롬프트가 크게 바뀌면 선택적으로 재생성할 수 있다.

## 10. 프로젝트 구조

```
아카이브데이터활용/
├─ DESIGN.md
├─ pipeline/
│  ├─ config.py        # 모델, 배치 크기, 레이트 리밋, 경로
│  ├─ taxonomy.py      # 주제 목록 (enum + 버전)
│  ├─ fetch.py
│  ├─ enrich.py        # 배치, 프롬프트, 재시도
│  ├─ llm/             # base.py(인터페이스), gemini.py
│  ├─ verify.py
│  ├─ digest.py
│  └─ run.py           # CLI: daily / backfill / sample
├─ prompts/
│  └─ enrich_v1.md
├─ data/
│  ├─ enriched/dt=*.jsonl
│  ├─ digests/*.json
│  ├─ state.json       # 처리한 dt, base_id 인덱스
│  └─ failed.jsonl
├─ eval/golden.jsonl   # 골든 샘플 20편
├─ site/               # Astro
└─ .github/workflows/  # daily.yml, weekly.yml, backfill.yml
```

## 11. 진행 단계

| 단계 | 내용 | 완료 기준 |
|---|---|---|
| M0 | 골든 샘플 20편, 프롬프트 v1, Flash vs Flash-Lite 비교 | 사용자가 품질 OK |
| M1 | 파이프라인 (fetch~verify), 최근 2주 처리 | enriched 데이터 생성, 검증 통과율 확인 |
| M2 | 사이트 MVP (목록/주제/날짜/검색) 로컬 실행 | 로컬에서 탐색 가능 |
| M3 | Actions 자동화 + Pages 배포 + 백필 | 매일 자동 갱신 |
| M4 | 주간 다이제스트 | 첫 다이제스트 게시 |

## 12. 리스크

- **무료 한도 정책 변경**: LLM 호출부를 분리해 두었으므로 다른 모델이나 유료 tier로 전환한다.
- **원본 스키마 변경**: fetch 단계에서 필수 필드를 검사하고, 맞지 않으면 처리를 중단하고 알린다.
- **무료 tier 데이터 사용**: 무료 tier 입력은 Google이 서비스 개선에 쓸 수 있다. 공개된 arXiv 초록이라 문제는 적지만, 개인 데이터는 넣지 않는다.
- **라이선스**: 초록 원문은 논문마다 라이선스가 다르다. 사이트는 요약·해설과 원문 링크를 중심으로 하고, 초록 원문 전체 게재는 공개 전에 확인한다.
- **생성 오류**: verify 단계로 막고, 실무 포인트에 "AI 해석" 표시를 한다.

## 13. 구현하면서 바뀐 점 (v0.4)

구현 중 확인한 사실에 따라 아래를 바꿨다. 실제 기준은 코드(`pipeline/taxonomy.py` 등)다.

| 항목 | 설계 | 구현 | 이유 |
|---|---|---|---|
| 분류 | 중분류 49개 | **50개** (`app-security` 추가), `safe-attack`에 딥페이크 탐지 포함 | 골든 샘플 작성 중 악성코드 탐지 등 AI 활용 보안 논문이 들어갈 곳이 없었음 |
| 모델 | Flash-Lite 단독 | **본문은 Flash-Lite, 헤드라인만 Flash로 재작성** (`polish`) | 골든 44편 비교: 분류 정확도는 비슷(대표 중분류 일치 83.7% vs 84.1%)했지만 Flash-Lite 헤드라인이 명사형·음차가 많았음. Flash는 무료 한도가 작아(약 20회/일) 출력이 짧은 헤드라인만 50편씩 묶어 처리 |
| 사이트 | Astro + Pagefind | **Python 빌드 + JSON 조각 + 바닐라 JS + Pagefind(custom record)** | 4만 편 이상을 정적 HTML로 만들면 용량·빌드 시간이 과도함. 목록은 `topic/<중분류>/<월>.json`, 상세는 `day/<날짜>.json`을 필요할 때만 로드 |
| 백필 | 별도 backfill 워크플로 | **daily 하나로 통합**: 최신 날짜부터 처리하고 남은 한도로 과거분을 채움 | 워크플로 단순화. 한도 소진 시 정상 종료 후 다음 날 이어서 처리 |
| enriched 레코드 | 생성 결과만 저장 | 원본의 제목·저자·게시일·카테고리·PDF 링크도 함께 저장 (초록 원문은 저장하지 않음) | 사이트 빌드 때 원본 80MB를 매번 받지 않기 위해 |
| 골든 샘플 | 20편 | **50편** 직접 작성 (`eval/golden.jsonl`), 그중 3편은 few-shot, 3편은 헤드라인 예시로 쓰고 평가에서 제외 | 수치 검사 로직이 골든 자체의 오류 2건도 잡아냄 (초록에 없는 "90%", "ten"→"10") |
| 검증 | 수치 불일치 시 재생성 후 플래그 | 동일 + 응답에서 빠진 논문은 같은 실행 안에서 한 번 더 묶어 재요청 | 실데이터에서 20편 묶음 중 일부 누락이 발생 |

관찰
- 실제 데이터(2026-12-15분)에서 `rel-evaluation`이 대표 주제인 논문이 약 17%였다. 확인해보니 실제로 벤치마크가 주된 기여인 논문들이었다. 과다 태깅이 아니라 최근 arXiv에 벤치마크 논문이 많은 것으로 보인다.
- 데이터 크기: 논문 1편당 사이트 데이터 약 1.4KB. 4.2만 편 기준 약 60MB로 GitHub Pages 한도(1GB) 안이다.

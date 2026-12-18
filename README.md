# Paper Lens (arxiv-digest)

arXiv AI 논문을 분야별(대분류 14 / 중분류 50)로 나누고 한국어로 정리하는 사이트입니다. 신뢰성·검증 분야를 대표 분야로 다룹니다.

- 원본 데이터: [kasangyong/dataset](https://github.com/kasangyong/dataset) `data/curated/arxiv_papers` (읽기 전용)
- 사이트: https://kasangyong.github.io/arxiv-digest/
- 설계: [DESIGN.md](DESIGN.md) · 고도화 방향: [ROADMAP.md](ROADMAP.md)

## 파이프라인

![Paper Lens 파이프라인](docs/diagrams/pipeline-overview.svg)

<details>
<summary><b>enrich 단계 자세히</b> · 요약·분류와 검증, 재시도</summary>

![enrich 흐름](docs/diagrams/enrich-flow.svg)

</details>

<details>
<summary><b>데이터에서 화면까지</b> · 정적 JSON 조각과 화면의 대응</summary>

![데이터에서 화면까지](docs/diagrams/data-to-site.svg)

</details>

그림 원본은 `docs/diagrams/*.drawio`라서 draw.io(웹·데스크톱)에서 바로 열어 고칠 수 있습니다. 고친 뒤 SVG 다시 뽑기:

```bash
draw.io -x -f svg -b 24 -o docs/diagrams/pipeline-overview.svg docs/diagrams/pipeline-overview.drawio
```

`scripts/make_diagrams.py`는 처음 그림을 만든 생성기입니다. 다시 실행하면 `.drawio`를 덮어쓰므로, draw.io에서 직접 고친 뒤에는 실행하지 마세요.

## 구조

```
pipeline/        데이터 처리 (Python)
  fetch.py         원본 repo에서 일별 JSONL 받기
  enrich.py        Gemini Flash-Lite로 요약·분류 (20편 묶음), 묶음마다 저장
  verify.py        스키마·주제·수치 검증 (요약 속 숫자가 초록에 있는지)
  polish.py        Gemini Flash로 헤드라인만 다시 쓰기
  digest.py        주간 다이제스트
  taxonomy.py      대분류/중분류
  llm/             LLM 클라이언트 (교체 가능)
prompts/         프롬프트
eval/            골든 샘플 50편 (golden_input = 원문, golden = 기준 정리)
data/enriched/   처리 결과 (dt=YYYY-MM-DD.jsonl) — Actions가 매일 커밋
data/digests/    주간 다이제스트
sitegen/         정적 사이트 생성 (JSON 조각 + 바닐라 JS + Pagefind 검색)
scripts/preview.py  로컬 미리보기 (5분마다 재빌드)
scripts/make_diagrams.py  파이프라인 그림 생성기 (draw.io 원본)
docs/diagrams/   파이프라인 그림 (.drawio 원본 + .svg)
```

## 로컬 실행

```bash
python -m venv .venv && .venv/Scripts/pip install -r requirements.txt
echo GEMINI_API_KEY=... > .env

python -m pipeline.run status                       # 진행 상황
python -m pipeline.run enrich --max-requests 50     # 정리 (최신 날짜부터)
python -m pipeline.run polish --max-requests 5      # 헤드라인 다듬기
python -m pipeline.run eval --models gemini-3.5-flash-lite   # 골든 샘플 비교
python -m pipeline.run digest --week 2026-W50       # 주간 다이제스트
python scripts/preview.py                           # http://127.0.0.1:8765
```

## 자동화

- `.github/workflows/daily.yml`: 매일 00:30 UTC. 새 논문 정리 → 남은 한도로 과거분 백필 → 헤드라인 다듬기 → 월요일엔 다이제스트 → 데이터 커밋 → Pages 배포
- `.github/workflows/deploy.yml`: `data/`, `sitegen/` 변경을 push하면 사이트만 재배포
- Secret: `GEMINI_API_KEY`

무료 한도: Flash는 하루 20회로 확인됨(2026-12-18, 429 응답). Flash-Lite는 제3자 자료 기준 약 500회/일(미확인, 250회까지는 문제없었음). 실제 한도는 Google AI Studio에서 확인 후 `RPM`, `MAX_REQUESTS`, `HEADLINE_MAX_REQUESTS` 환경변수로 조정합니다. 일일 한도에 닿으면 정상 종료하고 다음 실행에서 이어서 처리합니다.

## 주의

요약·해설·분류는 AI가 초록만 보고 생성합니다. 수치가 초록에서 확인되지 않으면 "수치 확인 필요"가, 실무 포인트에는 "AI 해석" 표시가 붙습니다.

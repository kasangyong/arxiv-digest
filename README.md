<div align="center">

<a href="https://kasangyong.github.io/arxiv-digest/">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/readme/wordmark-dark.svg">
    <img src="docs/readme/wordmark-light.svg" alt="AI 논문 일보" height="72">
  </picture>
</a>

**매일 쏟아지는 arXiv AI 논문을, 한국어 한 줄로.**

[사이트](https://kasangyong.github.io/arxiv-digest/) &nbsp;·&nbsp; [RSS](https://kasangyong.github.io/arxiv-digest/feed.xml) &nbsp;·&nbsp; [설계](DESIGN.md) &nbsp;·&nbsp; [로드맵](ROADMAP.md)

[![daily](https://img.shields.io/github/actions/workflow/status/kasangyong/arxiv-digest/daily.yml?label=daily&style=flat-square)](https://github.com/kasangyong/arxiv-digest/actions/workflows/daily.yml)
![Gemini](https://img.shields.io/badge/Gemini-Flash--Lite-1a7f64?style=flat-square&logo=googlegemini&logoColor=white)
![Pagefind](https://img.shields.io/badge/search-Pagefind-1a7f64?style=flat-square)
![Pages](https://img.shields.io/badge/host-GitHub%20Pages-1a7f64?style=flat-square&logo=github)

<br>

<a href="https://kasangyong.github.io/arxiv-digest/"><img src="docs/readme/demo.gif" alt="사이트 시연: 논문 목록 스크롤, 분야 탭, 논문 상세, '환각' 검색, 시각화" width="100%"></a>

</div>

<br>

```js
// 매일 00:30 UTC, GitHub Actions가 혼자 발행합니다 (서버 없음)
const 논문일보 = {
  source:   "arXiv cs.AI · cs.CL · cs.LG · cs.CV",
  model:    ["Gemini Flash-Lite", "Gemini Flash"],
  taxonomy: { 대분류: 14, 중분류: 50, 대표: "신뢰성·검증" },
  pages:    ["논문", "분야", "시각화", "주간 다이제스트", "검색", "저장함"],
  feeds:    ["feed.xml", "feeds/<분야>.xml"],
};
```

## 어떻게 돌아가나

![파이프라인](docs/diagrams/pipeline-overview.svg)

1. **fetch** — [kasangyong/dataset](https://github.com/kasangyong/dataset)에서 그날 논문을 받습니다. (읽기 전용)
2. **enrich** — Gemini Flash-Lite가 20편씩 묶어 요약·분류합니다.
3. **verify** — 스키마, 분류, 수치를 검사합니다. 요약 속 숫자가 초록에 없으면 표시를 붙이고, 실패한 논문은 다음 실행에서 다시 시도합니다.
4. **polish** — Gemini Flash가 헤드라인만 다듬습니다.
5. **digest** — 월요일에 주간 다이제스트를 만듭니다.
6. **sitegen** — JSON 조각과 검색 인덱스를 만들어 Pages에 배포합니다.

<details>
<summary><b>enrich 단계 자세히</b></summary>

![enrich 흐름](docs/diagrams/enrich-flow.svg)

</details>

<details>
<summary><b>데이터에서 화면까지</b></summary>

![데이터에서 화면까지](docs/diagrams/data-to-site.svg)

</details>

<details>
<summary><b>그림 고치기</b></summary>

원본은 `docs/diagrams/*.drawio`입니다. draw.io에서 고친 뒤 SVG를 다시 뽑습니다.

```bash
draw.io -x -f svg -b 24 -o docs/diagrams/pipeline-overview.svg docs/diagrams/pipeline-overview.drawio
```

`scripts/make_diagrams.py`는 처음 그림을 만든 생성기라, 다시 실행하면 `.drawio`를 덮어씁니다. 직접 고친 뒤에는 실행하지 마세요.

README 맨 위 글자 로고는 `python scripts/make_readme_art.py`(`pip install fonttools brotli` 필요), 시연 GIF는 `python scripts/make_readme_demo.py`(ffmpeg 필요)로 다시 만듭니다.

</details>

## 자동화

| 워크플로 | 언제 | 하는 일 |
|---|---|---|
| `daily.yml` | 매일 00:30 UTC | 새 논문 정리 → 남은 한도로 과거분 백필 → 헤드라인 → (월) 다이제스트 → 커밋 → 배포 |
| `deploy.yml` | `data/`, `sitegen/` push | 사이트만 다시 배포 |

- 실패하면 이슈가 자동으로 열립니다.
- Gemini 무료 한도에 닿으면 정상 종료하고 다음 실행에서 이어 갑니다. 한도는 `RPM`, `MAX_REQUESTS`, `HEADLINE_MAX_REQUESTS` 환경변수로 조정합니다.
- Secret: `GEMINI_API_KEY`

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

> Actions가 도는 시간(한국 시간 오후)에는 로컬 enrich를 같이 돌리지 마세요. 같은 날짜 파일을 서로 덮어쓸 수 있습니다.

<details>
<summary><b>폴더 구조</b></summary>

```
pipeline/            데이터 처리 (fetch · enrich · verify · polish · digest · taxonomy)
  llm/               LLM 클라이언트 (교체 가능)
prompts/             프롬프트
eval/                골든 샘플 50편
data/enriched/       처리 결과 dt=YYYY-MM-DD.jsonl (Actions가 매일 커밋)
data/digests/        주간 다이제스트
sitegen/             정적 사이트 생성 (JSON 조각 + 바닐라 JS + Pagefind)
scripts/             미리보기 서버, 그림·README 이미지 생성기
docs/diagrams/       파이프라인 그림 (.drawio + .svg)
docs/readme/         README 로고·시연 GIF
```

</details>

## 주의

요약·해설·분류는 AI가 **초록만 보고** 만든 것입니다. 초록에서 확인되지 않는 수치에는 "수치 확인 필요", 실무 포인트에는 "AI 해석" 표시가 붙습니다. 인용 전에는 원문을 확인하세요.

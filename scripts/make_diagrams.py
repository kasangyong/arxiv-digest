"""draw.io 원본(.drawio) 생성기.

  python scripts/make_diagrams.py docs/diagrams
  draw.io -x -f svg -b 24 -o docs/diagrams/<이름>.svg docs/diagrams/<이름>.drawio
"""

import sys
from html import escape
from pathlib import Path

OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)

FONT = "Pretendard,Malgun Gothic,Apple SD Gothic Neo,sans-serif"
C = {
    "ink": "#0F172A", "ink2": "#475569", "ink3": "#94A3B8",
    "line": "#CBD5E1", "lane": "#F8FAFC", "laneLine": "#E2E8F0",
    "teal": "#0F6E63", "tealSoft": "#E6F4F1", "tealLine": "#9FD3C9",
    "blue": "#2563EB", "blueSoft": "#EEF4FF", "blueLine": "#BFD3FB",
    "amber": "#B45309", "amberSoft": "#FFF7E8", "amberLine": "#F5D49A",
    "slate": "#334155", "slateSoft": "#F1F5F9",
    "dark": "#0F172A",
}


class D:
    def __init__(self, name, w, h, bg="#FFFFFF"):
        self.name, self.w, self.h, self.bg = name, w, h, bg
        self.cells = []
        self.n = 2

    def _id(self):
        self.n += 1
        return f"c{self.n}"

    def box(self, x, y, w, h, html, style):
        i = self._id()
        self.cells.append(f'<mxCell id="{i}" value="{escape(html)}" style="{style}" vertex="1" parent="1">'
                          f'<mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry"/></mxCell>')
        return i

    def edge(self, a, b, style, label="", pts=None):
        i = self._id()
        geo = '<mxGeometry relative="1" as="geometry">'
        if pts:
            geo += "<Array as=\"points\">" + "".join(f'<mxPoint x="{x}" y="{y}"/>' for x, y in pts) + "</Array>"
        geo += "</mxGeometry>"
        self.cells.append(f'<mxCell id="{i}" value="{escape(label)}" style="{style}" edge="1" parent="1" source="{a}" target="{b}">{geo}</mxCell>')
        return i

    def save(self):
        xml = (f'<mxfile host="drawio"><diagram name="{self.name}" id="{self.name}">'
               f'<mxGraphModel dx="0" dy="0" grid="0" gridSize="10" guides="1" tooltips="1" connect="1" arrows="1" fold="1" page="0" '
               f'pageScale="1" pageWidth="{self.w}" pageHeight="{self.h}" background="{self.bg}" math="0" shadow="0"><root>'
               '<mxCell id="0"/><mxCell id="1" parent="0"/>' + "".join(self.cells) + "</root></mxGraphModel></diagram></mxfile>")
        (OUT / f"{self.name}.drawio").write_text(xml, encoding="utf-8")


def S(**kw):
    base = {"html": 1, "whiteSpace": "wrap", "fontFamily": FONT}
    base.update(kw)
    return ";".join(f"{k}={v}" for k, v in base.items()) + ";"


def lane(color_line, fill):
    return S(rounded=1, arcSize=3, fillColor=fill, strokeColor=color_line, strokeWidth=1.2, verticalAlign="top", align="left",
             spacingLeft=18, spacingTop=12, fontSize=13, fontColor=C["ink2"])


def card(stroke=C["line"], fill="#FFFFFF", accent=None):
    return S(rounded=1, arcSize=10, fillColor=fill, strokeColor=accent or stroke, strokeWidth=1.4 if accent else 1,
             shadow=1, align="left", verticalAlign="middle", spacingLeft=14, spacingRight=10, fontSize=12, fontColor=C["ink2"])


def step(num, title, sub, color=C["ink"], tag=None):
    t = f'<span style="display:inline-block;background:{color};color:#fff;border-radius:9px;padding:0 6px;font-size:11px;font-weight:700">{num}</span>' if num else ""
    tg = f' <span style="font-size:10px;color:{color};border:1px solid {color};border-radius:4px;padding:0 4px">{tag}</span>' if tag else ""
    return (f'<div style="line-height:1.45">{t} <b style="font-size:14px;color:{C["ink"]}">{title}</b>{tg}'
            f'<br><span style="font-size:11.5px;color:{C["ink2"]}">{sub}</span></div>')


def arrow(color=C["ink3"], dashed=0, width=1.6, label_color=None, **kw):
    return S(whiteSpace="nowrap", **kw, edgeStyle="orthogonalEdgeStyle", rounded=1, orthogonalLoop=1, jettySize="auto", endArrow="blockThin", endFill=1,
             endSize=7, strokeColor=color, strokeWidth=width, dashed=dashed, fontSize=11, fontColor=label_color or color,
             labelBackgroundColor="#FFFFFF")


def title(d, x, y, w, main, sub):
    d.box(x, y, w, 56, f'<div style="text-align:left"><b style="font-size:22px;color:{C["ink"]};letter-spacing:-0.5px">{main}</b>'
                       f'<br><span style="font-size:13px;color:{C["ink2"]}">{sub}</span></div>',
          S(text=1, strokeColor="none", fillColor="none", align="left", verticalAlign="top"))


# ---------------------------------------------------------------- 1. 전체 구조
d = D("pipeline-overview", 1500, 820)
title(d, 40, 28, 1000, "AI 논문 일보 파이프라인", "원본 논문이 매일 한국어 정리 사이트가 되기까지")

# 레인
d.box(40, 110, 250, 560, "원본", lane(C["laneLine"], C["lane"]))
d.box(320, 110, 820, 560, "처리 · GitHub Actions · 매일 09:30 KST (00:30 UTC)", lane(C["laneLine"], C["lane"]))
d.box(1170, 110, 290, 560, "서비스 · GitHub Pages", lane(C["laneLine"], C["lane"]))

src = d.box(62, 170, 206, 120, step("", "kasangyong/dataset", "data/curated/arxiv_papers<br><b>dt=YYYY-MM-DD.jsonl</b><br>하루 약 450편 · 읽기 전용"), card())
note = d.box(62, 320, 206, 120, step("", "수집 규칙", "제목 · 저자 · 초록 · 분류<br>원본 repo는 수정하지 않고<br>sha로 바뀐 날만 다시 받음"), card(fill=C["slateSoft"]))

gem = d.box(620, 30, 340, 62, f'<div style="text-align:center;line-height:1.4"><b style="font-size:14px;color:{C["blue"]}">Gemini API</b>'
                             f'<br><span style="font-size:11.5px;color:{C["ink2"]}">3.5 Flash-Lite (본문) · 3.8 Flash (헤드라인 · 다이제스트)</span></div>',
          S(rounded=1, arcSize=30, fillColor=C["blueSoft"], strokeColor=C["blueLine"], strokeWidth=1.2, align="center"))

f1 = d.box(345, 170, 240, 96, step("1", "fetch", "날짜별 파일 목록 조회<br>새 날짜 · 바뀐 날짜만 내려받기"), card())
f2 = d.box(620, 170, 240, 96, step("2", "enrich", "20편씩 묶어 요약 · 분류<br>최신 날짜부터 · 하루 ≤450회", C["blue"]), card(accent=C["blueLine"]))
f3 = d.box(895, 170, 220, 96, step("3", "verify", "분류값 · 필수값 확인<br>수치가 초록에 있는지 대조", C["teal"], "신뢰성"), card(fill=C["tealSoft"], accent=C["tealLine"]))
f4 = d.box(895, 330, 220, 96, step("4", "store", "data/enriched/dt=*.jsonl<br>묶음마다 저장 · state.json"), card())
f5 = d.box(620, 330, 240, 96, step("5", "polish", "헤드라인만 상위 모델로 다듬기<br>하루 ≤18회 · 수치 · 과장어 재검사", C["blue"]), card(accent=C["blueLine"]))
f6 = d.box(345, 330, 240, 96, step("6", "digest", "월요일 · 지난주 통계 + 대표 논문<br>→ 주간 다이제스트 1편", C["blue"]), card(accent=C["blueLine"]))
fail = d.box(895, 500, 220, 80, step("", "failed.jsonl", "검증 실패 논문 · 다음 실행에서<br>최대 3번까지 다시 시도", C["amber"]), card(fill=C["amberSoft"], accent=C["amberLine"]))
commit = d.box(345, 500, 240, 80, step("7", "commit data/", "처리 결과를 저장소에 커밋<br>다음 날은 남은 것부터 이어서"), card(fill=C["slateSoft"]))

b1 = d.box(1192, 170, 246, 120, step("8", "build", "JSON 조각 (날짜 · 주 · 분야 · 월)<br>viz.json (시각화 통계)<br>Pagefind 검색 인덱스"), card())
b2 = d.box(1192, 330, 246, 96, step("9", "deploy", "GitHub Pages 배포<br>정적 파일만 · 서버 없음"), card())
user = d.box(1192, 470, 246, 150, f'<div style="line-height:1.55"><b style="font-size:14px;color:#fff">사이트</b><br>'
                                  f'<span style="font-size:11.5px;color:#CBD5E1">피드 (일간 · 주간 · 월간)<br>분야별 목록 · 논문 상세<br>시각화 · 주간 다이제스트 · 검색</span></div>',
           S(rounded=1, arcSize=10, fillColor=C["dark"], strokeColor=C["dark"], shadow=1, align="left", spacingLeft=16))

A = arrow(C["ink3"])
d.edge(src, f1, A)
d.edge(f1, f2, A)
d.edge(f2, f3, A)
d.edge(f3, f4, arrow(C["teal"]), "통과")
d.edge(f3, fail, arrow(C["amber"], dashed=1), "실패", pts=[(1150, 218), (1150, 540)])
d.edge(f4, f5, A)
d.edge(f5, f6, A)
d.edge(f6, commit, A)
d.edge(commit, b1, A, pts=[(610, 640), (1160, 640), (1160, 230)])
d.edge(b1, b2, A)
d.edge(b2, user, A)
G = arrow(C["blueLine"], dashed=1, width=1.3)
d.edge(gem, f2, G)
d.edge(gem, f5, G, pts=[(900, 130), (880, 130), (880, 300), (740, 300)])
d.edge(gem, f6, G, pts=[(640, 130), (602, 130), (602, 300), (465, 300)])

# 범례
d.box(40, 700, 1420, 80,
      f'<div style="font-size:12px;color:{C["ink2"]};line-height:1.7">'
      f'<b style="color:{C["blue"]}">파란 테두리</b> Gemini를 부르는 단계 · '
      f'<b style="color:{C["teal"]}">청록</b> 신뢰성 검증 · '
      f'<b style="color:{C["amber"]}">주황 점선</b> 실패 · 재시도 경로 · '
      f'<b style="color:{C["ink"]}">무료 한도 안에서 운영</b>: 본문은 하루 약 450회 × 20편, 다 못 하면 다음 날 이어서 처리 (과거분 백필도 같은 흐름)</div>',
      S(rounded=1, arcSize=12, fillColor="#FFFFFF", strokeColor=C["laneLine"], align="left", spacingLeft=18))
d.save()

# ---------------------------------------------------------------- 2. enrich 내부
d = D("enrich-flow", 1300, 1010)
title(d, 40, 28, 1100, "enrich · 요약과 분류, 그리고 검증", "LLM 출력을 그대로 믿지 않는다 · 묶음 단위로 호출하고, 논문 단위로 검사하고, 문제 있는 것만 다시 부른다")

def pill(x, y, w, h, text, fill, stroke, color=C["ink"]):
    return d.box(x, y, w, h, f'<b style="font-size:13px;color:{color}">{text}</b>',
                 S(rounded=1, arcSize=50, fillColor=fill, strokeColor=stroke, align="center", shadow=1))

def diamond(x, y, w, h, text, stroke=C["line"]):
    return d.box(x, y, w, h, f'<span style="font-size:12px;color:{C["ink"]}"><b>{text}</b></span>',
                 S(shape="rhombus", perimeter="rhombusPerimeter", fillColor="#FFFFFF", strokeColor=stroke, strokeWidth=1.3, align="center", shadow=1))

s0 = pill(80, 120, 230, 48, "새 날짜 · 최신순", C["slateSoft"], C["line"])
s1 = d.box(80, 205, 230, 84, step("1", "할 일 고르기", "이미 처리된 논문 제외<br>(arXiv id + 초록 해시)"), card())
s2 = d.box(80, 325, 230, 84, step("2", "20편 묶음", "프롬프트 = 분류표 + 예시 3편<br>+ 논문 20편 (제목 · 초록)"), card())
s3 = d.box(80, 445, 230, 96, step("3", "Gemini 호출", "JSON 스키마 강제<br>주제는 50개 목록 안에서만<br>분당 10회 · 지수 백오프", C["blue"]), card(accent=C["blueLine"]))
q = diamond(395, 455, 190, 76, "하루 한도<br>소진?", C["amberLine"])
stop = pill(650, 469, 220, 48, "멈춤 · 내일 이어서", C["amberSoft"], C["amberLine"], C["amber"])
miss = diamond(85, 585, 220, 86, "응답에 빠진<br>논문이 있나?")
retry = d.box(395, 590, 200, 76, step("", "빠진 것만 재요청", "한 번 더 묶어서"), card())
v = d.box(80, 715, 230, 110, step("4", "논문별 검증", "주제 코드 · 필수 항목<br>헤드라인 70자 이하<br>수치가 초록에 있나 · 과장어", C["teal"], "신뢰성"), card(fill=C["tealSoft"], accent=C["tealLine"]))

ok = pill(470, 730, 220, 48, "저장 (묶음마다)", C["tealSoft"], C["tealLine"], C["teal"])
soft = d.box(470, 815, 270, 80, step("", "수치 · 과장어 의심", "저장은 하되 issues에 기록<br>→ 사이트에 '수치 확인 필요'", C["amber"]), card(fill=C["amberSoft"], accent=C["amberLine"]))
hard = d.box(470, 915, 270, 80, step("", "형식 오류", "1편씩 다시 요청 → 그래도 실패면<br>failed.jsonl (최대 3번)", C["amber"]), card(fill=C["amberSoft"], accent=C["amberLine"]))

side = d.box(950, 120, 310, 300,
             f'<div style="line-height:1.6"><b style="font-size:14px;color:{C["ink"]}">한 편에 만들어지는 것</b><br>'
             f'<span style="font-size:12px;color:{C["ink2"]}">'
             f'• <b>헤드라인</b> · 방법 이름<br>• 한 줄 요약 · 쉽게 말하면<br>• 왜 중요한가 · <b>실무 포인트</b> (AI 해석)<br>'
             f'• 중분류 1~3개 → 대분류 자동<br>• 키워드 3~6개<br>'
             f'<span style="color:{C["teal"]}">• 신뢰성 논문만: 무엇을 · 어떻게 검증 · 한계</span><br><br>'
             f'<b style="color:{C["ink"]}">원칙</b><br>근거는 초록뿐 · 숫자는 그대로<br>과장 표현 금지 · 음차 대신 영어 용어</span></div>',
             S(rounded=1, arcSize=6, fillColor="#FFFFFF", strokeColor=C["laneLine"], align="left", verticalAlign="top", spacing=16, shadow=1))

A = arrow(C["ink3"])
d.edge(s0, s1, A); d.edge(s1, s2, A); d.edge(s2, s3, A)
d.edge(s3, q, A)
d.edge(q, stop, arrow(C["amber"]), "예")
d.edge(s3, miss, A)
d.edge(miss, retry, A, "예")
d.edge(retry, v, A, pts=[(495, 692), (250, 692)])
d.edge(miss, v, A, "아니오")
d.edge(v, ok, arrow(C["teal"], exitX=1, exitY=0.35, exitDx=0, exitDy=0), "통과")
d.edge(v, soft, arrow(C["amber"], dashed=1, exitX=1, exitY=0.85, exitDx=0, exitDy=0), "의심")
d.edge(v, hard, arrow(C["amber"], dashed=1, exitX=0.5, exitY=1, exitDx=0, exitDy=0), "형식 오류", pts=[(195, 955)])
d.edge(soft, ok, arrow(C["amber"], dashed=1, exitX=0.85, exitY=0, exitDx=0, exitDy=0, entryX=0.85, entryY=1, entryDx=0, entryDy=0), "표시 붙여 저장")
d.save()

# ---------------------------------------------------------------- 3. 데이터 → 사이트
d = D("data-to-site", 1400, 700)
title(d, 40, 28, 1200, "데이터에서 화면까지", "서버 없이 정적 JSON 조각만으로 · 화면이 필요한 만큼만 불러온다 (논문 1편당 약 1.4KB)")

src = d.box(40, 260, 230, 130, step("", "data/enriched", "dt=*.jsonl<br>날짜별 정리 결과<br>+ data/digests/*.json"), card(fill=C["slateSoft"]))
bld = d.box(330, 255, 200, 140, step("", "sitegen/build.py", "중복 제거 (최신 처리본)<br>키워드 표기 통일<br>주 · 월 · 분야별로 나누기", C["teal"]), card(accent=C["tealLine"]))

files = [
    ("day/&lt;날짜&gt;.json", "그날 논문 전체 내용"),
    ("week/&lt;주&gt;.json", "주간 목록용 요약"),
    ("topic/&lt;중분류&gt;/&lt;월&gt;.json", "분야 · 월간 목록용"),
    ("meta.json", "분류표 · 날짜 목록 · 주간 통계"),
    ("viz.json", "마인드맵 · 히트맵 · 연결망"),
    ("pagefind/", "검색 인덱스"),
]
pages = [
    ("피드 · 일간 / 논문 상세", "날짜 이동 · 분야 필터 · 펼쳐 보기"),
    ("피드 · 주간", "그 주 전체 · 분야순"),
    ("피드 · 월간 / 분야 페이지", "달력 + 분야 하나씩"),
    ("모든 화면이 먼저 읽음", "메뉴 · 필터 · 날짜 이동의 기준"),
    ("시각화", "4종 · 다크 모드 대응"),
    ("검색", "한국어 · 영어 · 키워드"),
]
fid, pid = [], []
for i, (a, b) in enumerate(files):
    fid.append(d.box(600, 110 + i * 86, 300, 66,
                     f'<div style="line-height:1.45"><b style="font-size:13px;color:{C["ink"]};font-family:Consolas,monospace">{a}</b>'
                     f'<br><span style="font-size:11.5px;color:{C["ink2"]}">{b}</span></div>', card()))
for i, (a, b) in enumerate(pages):
    pid.append(d.box(1010, 110 + i * 86, 330, 66, step("", a, b), card(fill="#FFFFFF", accent=C["tealLine"] if i == 4 else None)))
A = arrow(C["ink3"])
d.edge(src, bld, A)
for i, f in enumerate(fid):
    d.edge(bld, f, arrow(C["ink3"], width=1.2), pts=[(565, 325), (565, 143 + i * 86)])
for i in range(6):
    d.edge(fid[i], pid[i], arrow(C["teal"] if i == 4 else C["ink3"], width=1.3))
d.save()
print("ok")

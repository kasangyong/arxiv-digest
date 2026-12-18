/* 목록 스타일 비교 페이지 (compare.html). 같은 논문으로 스타일 네 가지를 보여준다.
 * 고른 뒤에는 이 페이지와 파일을 지운다. */
(() => {
  "use strict";
  let A;
  const REL = "reliability";

  const relOf = (it) => it.t.filter((t) => A.MINOR[t] && A.MINOR[t].major === REL);
  const names = (it) => it.t.map((t) => (A.MINOR[t] ? A.MINOR[t].name : t));
  const url = (it) => `p.html?${A.qs({ id: it.i, d: it.d })}`;
  const arx = (it) => `https://arxiv.org/abs/${A.esc(it.a || it.i)}`;
  const e = (s) => A.esc(s);

  function current(items) {
    return items.map((it) => `<article class="card${relOf(it).length ? " rel" : ""}">
      <div class="card-tags">${it.t.map((t) => `<span class="tag${A.MINOR[t] && A.MINOR[t].major === REL ? " rel" : ""}">${e(A.MINOR[t] ? A.MINOR[t].name : t)}</span>`).join("")}</div>
      <h3 class="headline"><a href="${url(it)}">${e(it.h)}</a></h3>
      <div class="orig">${it.m ? `<span class="method">${e(it.m)}</span>` : ""}${e(it.o)}</div>
      <p class="summary clamp">${e(it.s)}</p>
      <div class="card-foot"><span>자세히 ▾</span><a href="${arx(it)}">arXiv ↗</a><span>PDF ↗</span><span>저자 ${it.an || "?"}명</span></div>
    </article>`).join("");
  }

  function journal(items) {
    return items.map((it) => {
      const rel = relOf(it).length > 0;
      return `<article class="jr-item">
        <div class="jr-kicker">${rel ? `<b>신뢰성</b><span class="jr-sep">/</span>` : ""}${e(names(it).join(", "))}<span class="jr-date">${A.fmtDate(it.d)}</span></div>
        <h3 class="jr-head"><a href="${url(it)}">${e(it.h)}</a></h3>
        <p class="jr-orig">${it.m ? `<span class="jr-method">${e(it.m)}</span> — ` : ""}${e(it.o)}</p>
        <p class="jr-sum">${e(it.s)}</p>
        <p class="jr-links"><a href="${url(it)}">더 읽기</a><a href="${arx(it)}">원문</a><span>저자 ${it.an || "?"}명</span></p>
      </article>`;
    }).join("");
  }

  function dense(items) {
    return `<ol class="ds-list">${items.map((it, i) => {
      const rel = relOf(it).length > 0;
      return `<li class="ds-item">
        <span class="ds-num">${String(i + 1).padStart(2, "0")}</span>
        <div>
          <a class="ds-head" href="${url(it)}">${e(it.h)}</a>
          <div class="ds-meta">${rel ? `<span class="ds-rel">신뢰성</span> · ` : ""}${e(names(it).join(" · "))} · ${it.m ? `${e(it.m)} · ` : ""}저자 ${it.an || "?"}명 · <a href="${arx(it)}">원문</a> · <button type="button" class="ds-more">요약</button></div>
          <p class="ds-sum" hidden>${e(it.s)}</p>
        </div>
      </li>`;
    }).join("")}</ol>`;
  }

  function magazine(items) {
    const leadIdx = Math.max(0, items.findIndex((it) => relOf(it).length));
    const lead = items[leadIdx];
    const rest = items.filter((_, i) => i !== leadIdx);
    return `<article class="mg-lead">
        <div class="mg-kicker">오늘의 신뢰성 논문 · ${e(names(lead).join(", "))}</div>
        <h3 class="mg-lead-head"><a href="${url(lead)}">${e(lead.h)}</a></h3>
        <p class="mg-lead-sum">${e(lead.s)}</p>
        <p class="mg-orig">${it0(lead)}</p>
      </article>
      <div class="mg-grid">${rest.map((it) => `<article class="mg-item">
        <div class="mg-kicker">${relOf(it).length ? "신뢰성 · " : ""}${e(names(it)[0])}</div>
        <h3 class="mg-head"><a href="${url(it)}">${e(it.h)}</a></h3>
        <p class="mg-sum">${e(it.s)}</p>
      </article>`).join("")}</div>`;
  }
  const it0 = (it) => `${it.m ? `${e(it.m)} — ` : ""}${e(it.o)} · <a href="${arx(it)}">원문</a>`;

  const STYLES = [
    { key: "journal", name: "A. 저널형", desc: "박스·태그칩 없음. 얇은 구분선과 글자 크기·굵기로만 위계를 만든다. 헤드라인은 명조.", fn: journal },
    { key: "dense", name: "B. 촘촘한 리스트형", desc: "번호 + 제목 한 줄 + 메타 한 줄. 요약은 눌러야 보인다. 한 화면에 가장 많이 들어간다.", fn: dense },
    { key: "magazine", name: "C. 잡지형", desc: "신뢰성 대표 1편을 크게, 나머지는 2단. 편집된 느낌이 강하지만 하루 450편엔 덜 실용적.", fn: magazine },
    { key: "current", name: "지금", desc: "둥근 박스 + 왼쪽 색줄 + 알약 태그 (비교 기준).", fn: current },
  ];

  async function render(api) {
    A = api;
    const day = A.META.days[0];
    const all = await A.getJSON(`data/day/${day.d}.json`);
    // 신뢰성 3편 + 그 외 5편, 수치 의심 표시 없는 것으로
    const clean = all.filter((x) => !x.f);
    const rel = clean.filter((x) => relOf(x).length).slice(0, 3);
    const other = clean.filter((x) => !relOf(x).length).slice(0, 5);
    const items = [rel[0], other[0], other[1], rel[1], other[2], other[3], rel[2], other[4]].filter(Boolean);
    const pick = new URLSearchParams(location.search).get("s") || "journal";

    A.app.innerHTML = `
      <h1>목록 스타일 비교</h1>
      <p class="lead">같은 논문 ${items.length}편(${A.fmtDate(day.d)})을 네 가지로 그렸습니다. 마음에 드는 걸 고르면 사이트 전체에 적용합니다. 다크 모드에서도 확인해 보세요.</p>
      <div class="chips" role="tablist">${STYLES.map((s) => `<a class="chip ${s.key === pick ? "on" : ""}" href="compare.html?s=${s.key}">${e(s.name)}</a>`).join("")}
        <a class="chip ${pick === "side" ? "on" : ""}" href="compare.html?s=side">나란히 (A·B·C)</a></div>
      <div id="cmp"></div>`;
    const box = document.getElementById("cmp");
    if (pick === "side") {
      box.className = "cmp-side";
      box.innerHTML = STYLES.slice(0, 3).map((s) => `<section class="cmp-col"><h2 class="cmp-title">${e(s.name)}</h2><p class="cmp-desc">${e(s.desc)}</p><div class="cmp-${s.key}">${s.fn(items.slice(0, 5))}</div></section>`).join("");
    } else {
      const s = STYLES.find((x) => x.key === pick) || STYLES[0];
      box.innerHTML = `<p class="cmp-desc">${e(s.desc)}</p><div class="cmp-${s.key} cmp-single">${s.key === "current" ? `<div class="list">${s.fn(items)}</div>` : s.fn(items)}</div>`;
    }
    box.addEventListener("click", (ev) => {
      const b = ev.target.closest(".ds-more");
      if (!b) return;
      const p = b.closest(".ds-item").querySelector(".ds-sum");
      p.hidden = !p.hidden;
      b.textContent = p.hidden ? "요약" : "접기";
    });
  }

  window.PaperLensCompare = { render };
})();

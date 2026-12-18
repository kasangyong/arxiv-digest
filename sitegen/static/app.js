/* Paper Lens — 정적 데이터(JSON 조각)를 불러와 페이지를 그린다. 프레임워크 없음. */
(() => {
  "use strict";

  const app = document.getElementById("app");
  const PAGE = document.body.dataset.page;
  const Q = new URLSearchParams(location.search);
  const PAGE_SIZE = 30;

  const MAJOR_COLOR = {
    reliability: "#0f6e63", safety: "#b4232a", agents: "#6d28d9", llm: "#1d4ed8",
    efficiency: "#b45309", retrieval: "#0e7490", vision: "#be185d", generative: "#9333ea",
    audio: "#4d7c0f", decision: "#c2410c", robotics: "#475569", foundations: "#57534e",
    applied: "#0369a1", society: "#a16207", other: "#9ca3af",
  };

  // ---------- 유틸 ----------
  const cache = new Map();
  function getJSON(path) {
    if (!cache.has(path)) {
      cache.set(path, fetch(path).then((r) => {
        if (!r.ok) throw new Error(`${path}: ${r.status}`);
        return r.json();
      }));
    }
    return cache.get(path);
  }
  const tryJSON = (path) => getJSON(path).catch(() => null);
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const fmtDate = (d) => { if (!d) return ""; const [y, m, dd] = d.split("-"); return `${y}.${m}.${dd}`; };
  const setTitle = (t) => { document.title = `${t} · Paper Lens`; };
  const qs = (obj) => Object.entries(obj).filter(([, v]) => v !== undefined && v !== null && v !== "").map(([k, v]) => `${k}=${encodeURIComponent(v)}`).join("&");

  let META = null;
  const MINOR = {}; // slug -> {name, major}
  const MAJOR = {}; // slug -> {name, desc, minors}

  function indexMeta(meta) {
    META = meta;
    for (const mj of meta.majors) {
      MAJOR[mj.slug] = mj;
      for (const mn of mj.minors) MINOR[mn.slug] = { name: mn.name, major: mj.slug };
    }
    MINOR.other = { name: "기타", major: "other" };
    MAJOR.other = { slug: "other", name: "기타", desc: "", minors: [{ slug: "other", name: "기타" }] };
  }

  function renderNav(active) {
    const nav = document.getElementById("major-nav");
    nav.innerHTML = META.majors.map((m) =>
      `<a href="c.html?m=${m.slug}" class="${m.slug === "reliability" ? "rel" : ""} ${m.slug === active ? "on" : ""}">${esc(m.name)}</a>`
    ).join("");
  }

  function sparkline(values, color = "#62656e", w = 92, h = 28) {
    if (!values.length) return "";
    const max = Math.max(...values, 1e-9), min = Math.min(...values);
    const span = max - min || 1;
    const step = values.length > 1 ? w / (values.length - 1) : 0;
    const pts = values.map((v, i) => `${(i * step).toFixed(1)},${(h - 3 - ((v - min) / span) * (h - 6)).toFixed(1)}`);
    return `<svg class="spark" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" aria-hidden="true"><polyline fill="none" stroke="${color}" stroke-width="1.6" stroke-linejoin="round" stroke-linecap="round" points="${pts.join(" ")}"/></svg>`;
  }

  // 주별 비중 (처리 진행 중에도 왜곡이 적도록 개수 대신 비중을 쓴다)
  function weeklyShare(counts) {
    return counts.map((c, i) => (META.week_total[i] ? c / META.week_total[i] : 0));
  }

  // ---------- 카드 ----------
  function tagsHTML(topics) {
    return topics.map((t) => {
      const mn = MINOR[t] || { name: t, major: "other" };
      const rel = mn.major === "reliability" ? " rel" : "";
      return `<a class="tag${rel}" href="c.html?${qs({ m: mn.major, s: t })}"><span class="dot" style="background:${MAJOR_COLOR[mn.major] || "#999"}"></span>${esc(mn.name)}</a>`;
    }).join("");
  }

  function paperURL(it) { return `p.html?${qs({ id: it.i, d: it.d })}`; }

  function cardHTML(it, { showDate = true } = {}) {
    return `<article class="card" data-id="${esc(it.i)}" data-d="${esc(it.d)}">
      <div class="card-top">${tagsHTML(it.t)}${showDate ? `<span class="date">${fmtDate(it.d)}</span>` : ""}</div>
      <div class="headline"><a href="${paperURL(it)}">${esc(it.h)}</a></div>
      <div class="orig">${it.m ? `<span class="method">${esc(it.m)}</span>` : ""}${esc(it.o)}</div>
      <p class="summary">${esc(it.s)}</p>
      <div class="detail" hidden></div>
      <div class="card-foot">
        <button type="button" class="expand" aria-expanded="false">자세히 ▾</button>
        <a href="https://arxiv.org/abs/${esc(it.a || it.i)}" target="_blank" rel="noopener">arXiv ↗</a>
        <span class="spacer"></span>
        ${it.f ? `<span class="flag" title="요약에 초록에서 확인되지 않은 수치가 있을 수 있습니다">수치 확인 필요</span>` : ""}
      </div>
    </article>`;
  }

  function detailHTML(p) {
    const rel = p.rt || p.rm || p.rl;
    return `
      <div class="field"><h4>쉽게 말하면</h4><p>${esc(p.pl)}</p></div>
      <div class="field"><h4>왜 중요한가</h4><p>${esc(p.w)}</p></div>
      ${rel ? `<div class="relbox">
        ${p.rt ? `<div class="field"><h4>무엇을 검증하나</h4><p>${esc(p.rt)}</p></div>` : ""}
        ${p.rm ? `<div class="field"><h4>어떻게 검증하나</h4><p>${esc(p.rm)}</p></div>` : ""}
        ${p.rl ? `<div class="field"><h4>한계</h4><p>${esc(p.rl)}</p></div>` : ""}
      </div>` : ""}
      <div class="field ai"><h4>실무 포인트</h4><p>${esc(p.pr)}</p></div>
      ${p.k && p.k.length ? `<div class="kw">${p.k.map((k) => `<span>${esc(k)}</span>`).join("")}</div>` : ""}`;
  }

  async function findPaper(id, d) {
    const day = await getJSON(`data/day/${d}.json`);
    return day.find((x) => x.i === id) || null;
  }

  app.addEventListener("click", async (e) => {
    const btn = e.target.closest("button.expand");
    if (!btn) return;
    const card = btn.closest(".card");
    const box = card.querySelector(".detail");
    const open = btn.getAttribute("aria-expanded") === "true";
    if (open) {
      box.hidden = true; btn.setAttribute("aria-expanded", "false"); btn.textContent = "자세히 ▾";
      return;
    }
    if (!box.dataset.loaded) {
      box.innerHTML = `<p class="loading" style="padding:8px 0">불러오는 중…</p>`;
      box.hidden = false;
      try {
        const p = await findPaper(card.dataset.id, card.dataset.d);
        box.innerHTML = p ? detailHTML(p) : `<p class="empty">상세 정보를 찾지 못했습니다.</p>`;
        box.dataset.loaded = "1";
      } catch (err) {
        box.innerHTML = `<p class="empty">불러오지 못했습니다.</p>`;
      }
    }
    box.hidden = false; btn.setAttribute("aria-expanded", "true"); btn.textContent = "접기 ▴";
  });

  // 목록 + 더보기
  function mountList(el, items, opts = {}) {
    let shown = 0;
    const listEl = document.createElement("div");
    listEl.className = "list";
    const moreBtn = document.createElement("button");
    moreBtn.className = "btn more";
    el.innerHTML = "";
    el.append(listEl, moreBtn);
    function more() {
      const next = items.slice(shown, shown + (opts.pageSize || PAGE_SIZE));
      listEl.insertAdjacentHTML("beforeend", next.map((it) => cardHTML(it, opts)).join(""));
      shown += next.length;
      moreBtn.hidden = shown >= items.length;
      moreBtn.textContent = `더 보기 (${items.length - shown}편 남음)`;
    }
    moreBtn.addEventListener("click", more);
    if (!items.length) { el.innerHTML = `<p class="empty">${opts.emptyText || "논문이 없습니다."}</p>`; return; }
    more();
  }

  async function loadTopicMonth(minors, month) {
    const parts = await Promise.all(minors.map((t) => tryJSON(`data/topic/${t}/${month}.json`)));
    const seen = new Set(), out = [];
    for (const arr of parts) for (const it of arr || []) if (!seen.has(it.i)) { seen.add(it.i); out.push(it); }
    out.sort((a, b) => (b.d > a.d ? 1 : b.d < a.d ? -1 : 0));
    return out;
  }

  function monthsFor(minors) {
    const s = new Set();
    for (const t of minors) for (const m of META.minor_months[t] || []) s.add(m);
    return [...s].sort().reverse();
  }

  // ---------- 페이지: 홈 ----------
  async function pageHome() {
    renderNav(null);
    setTitle("AI 논문 한국어 정리");
    const latest = META.days[0];
    const relMinors = MAJOR.reliability.minors.map((m) => m.slug);
    const months = monthsFor(relMinors);
    let spot = months.length ? await loadTopicMonth(relMinors, months[0]) : [];
    if (spot.length < 6 && months[1]) spot = spot.concat(await loadTopicMonth(relMinors, months[1]));
    spot = spot.filter((x) => !x.f).slice(0, 6);

    const lastW = META.weeks.length - 1;
    const majorCards = META.majors.map((m) => {
      const share = weeklyShare(META.week_major[m.slug]);
      const cur = META.week_major[m.slug][lastW] || 0;
      const d = lastW > 0 ? (share[lastW] - share[lastW - 1]) * 100 : 0;
      const cls = Math.abs(d) < 0.3 ? "flat" : d > 0 ? "up" : "down";
      const sign = cls === "flat" ? "±" : d > 0 ? "▲" : "▼";
      return `<a class="major-card ${m.slug === "reliability" ? "rel" : ""}" href="c.html?m=${m.slug}">
        <div class="name"><span class="dot" style="background:${MAJOR_COLOR[m.slug]}"></span>${esc(m.name)}</div>
        <div class="desc">${esc(m.desc)}</div>
        <div class="num"><span class="count">${cur}<small>편 · 이번 주</small></span>
          ${lastW > 0 ? `<span class="side">${sparkline(share.slice(-8), MAJOR_COLOR[m.slug])}<br><span class="delta ${cls}">비중 ${sign}${Math.abs(d).toFixed(1)}%p</span></span>` : ""}</div>
      </a>`;
    }).join("");

    const dg = META.digests[0];
    app.innerHTML = `
      <section class="hero">
        <h1>매일 쏟아지는 AI 논문,<br>분야별로 나누고 한국어로 정리합니다</h1>
        <div class="stats">
          <span><b>${META.total.toLocaleString()}</b>편 정리</span>
          <span><b>${latest ? latest.n : 0}</b>편 · ${latest ? fmtDate(latest.d) : ""} 수집분</span>
          <span><b>${META.majors.length}</b>개 분야</span>
        </div>
      </section>

      <section class="spot" style="margin-top:28px">
        <div class="section-head"><h2>신뢰성·검증</h2><a href="c.html?m=reliability">전체 보기 →</a></div>
        <p class="lead">AI의 출력이 맞는지, 얼마나 믿을 수 있는지를 다루는 연구. 평가·벤치마크, 환각, 불확실성, 검증기, 해석가능성까지.</p>
        <div class="spot-list">${spot.map((it) => `<a class="mini" href="${paperURL(it)}">
          <div class="t">${esc(it.t.filter((t) => MINOR[t] && MINOR[t].major === "reliability").map((t) => MINOR[t].name).join(" · "))}</div>
          <div class="h">${esc(it.h)}</div><div class="o">${esc(it.o)}</div></a>`).join("") || `<p class="empty">아직 없습니다.</p>`}</div>
      </section>

      ${dg ? `<div class="section-head"><h2>주간 다이제스트</h2><a href="w.html">지난 호 →</a></div>
      <a class="digest-card" href="w.html?w=${dg.week}"><div class="when">${dg.week} · ${fmtDate(dg.start)} – ${fmtDate(dg.end)}</div>
        <div class="title">${esc(dg.title)}</div><p>${esc(dg.intro)}</p></a>` : ""}

      <h2>분야별 흐름</h2>
      <p class="lead" style="font-size:14px">숫자는 이번 주 정리된 논문 수${lastW > 0 ? ", 그래프와 증감은 전체 대비 비중의 주별 변화" : ""}입니다.</p>
      <div class="grid">${majorCards}</div>

      <div class="section-head"><h2>${latest ? fmtDate(latest.d) : ""} 새 논문</h2>${latest ? `<a href="d.html?d=${latest.d}">${latest.n}편 모두 보기 →</a>` : ""}</div>
      <div id="latest"></div>`;

    if (latest) {
      const day = await getJSON(`data/day/${latest.d}.json`);
      const items = day.slice().sort((a, b) => (a.j[0] === "reliability" ? -1 : 0) - (b.j[0] === "reliability" ? -1 : 0));
      mountList(document.getElementById("latest"), items.slice(0, 10), { showDate: false });
    }
  }

  // ---------- 페이지: 분야 ----------
  async function pageCategory() {
    const m = MAJOR[Q.get("m")] ? Q.get("m") : "reliability";
    const major = MAJOR[m];
    const sub = major.minors.some((x) => x.slug === Q.get("s")) ? Q.get("s") : "";
    renderNav(m);
    setTitle(sub ? `${MINOR[sub].name} · ${major.name}` : major.name);
    const minors = sub ? [sub] : major.minors.map((x) => x.slug);
    const months = monthsFor(major.minors.map((x) => x.slug));
    const month = months.includes(Q.get("mo")) ? Q.get("mo") : months[0];
    const kw = Q.get("k") || "";

    const allInMonth = month ? await loadTopicMonth(major.minors.map((x) => x.slug), month) : [];
    const counts = {};
    for (const it of allInMonth) for (const t of it.t) counts[t] = (counts[t] || 0) + 1;
    let items = sub ? allInMonth.filter((it) => it.t.includes(sub)) : allInMonth;

    const kwCount = {};
    for (const it of items) for (const k of it.k || []) { const key = k.toLowerCase(); kwCount[key] = (kwCount[key] || 0) + 1; }
    const topKw = Object.entries(kwCount).filter(([, n]) => n >= 2).sort((a, b) => b[1] - a[1]).slice(0, 14);
    if (kw) items = items.filter((it) => (it.k || []).some((k) => k.toLowerCase() === kw));

    const series = sub ? META.week_minor[sub] : META.week_major[m];
    const share = weeklyShare(series || []).slice(-12);
    const link = (o) => `c.html?${qs({ m, s: sub, mo: month, k: kw, ...o })}`;

    app.innerHTML = `
      <h1>${esc(major.name)}${sub ? ` <span style="color:var(--muted);font-weight:600">· ${esc(MINOR[sub].name)}</span>` : ""}</h1>
      <p class="lead">${esc(major.desc)}</p>
      <div class="chips">
        <a class="chip ${sub ? "" : "on"}" href="${link({ s: "", k: "" })}">전체<span class="n">${allInMonth.length}</span></a>
        ${major.minors.map((x) => `<a class="chip ${x.slug === sub ? "on" : ""}" href="${link({ s: x.slug, k: "" })}">${esc(x.name)}<span class="n">${counts[x.slug] || 0}</span></a>`).join("")}
      </div>
      <div class="toolbar">
        <label>월 <select id="month">${months.map((mo) => `<option value="${mo}" ${mo === month ? "selected" : ""}>${mo.replace("-", "년 ")}월</option>`).join("")}</select></label>
        <span>${items.length}편</span>
        ${share.length > 1 ? `<span style="margin-left:auto;display:flex;align-items:center;gap:6px">최근 ${share.length}주 비중 ${sparkline(share, MAJOR_COLOR[m], 110, 26)}</span>` : ""}
      </div>
      ${topKw.length ? `<div class="chips">${kw ? `<a class="chip on" href="${link({ k: "" })}">${esc(kw)} ✕</a>` : ""}
        ${topKw.filter(([k]) => k !== kw).map(([k, n]) => `<a class="chip" href="${link({ k })}">${esc(k)}<span class="n">${n}</span></a>`).join("")}</div>` : ""}
      <div id="list"></div>`;
    document.getElementById("month").addEventListener("change", (e) => { location.href = link({ mo: e.target.value }); });
    mountList(document.getElementById("list"), items, { emptyText: "이 달에는 정리된 논문이 없습니다." });
  }

  // ---------- 페이지: 날짜 ----------
  async function pageDay() {
    renderNav(null);
    const days = META.days.map((x) => x.d);
    const d = days.includes(Q.get("d")) ? Q.get("d") : days[0];
    if (!d) { app.innerHTML = `<p class="empty">데이터가 없습니다.</p>`; return; }
    setTitle(`${fmtDate(d)} 논문`);
    const idx = days.indexOf(d);
    const newer = days[idx - 1], older = days[idx + 1];
    const mj = MAJOR[Q.get("m")] ? Q.get("m") : "";
    const day = await getJSON(`data/day/${d}.json`);
    const counts = {};
    for (const it of day) for (const j of it.j) counts[j] = (counts[j] || 0) + 1;
    const items = mj ? day.filter((it) => it.j.includes(mj)) : day;
    app.innerHTML = `
      <h1>${fmtDate(d)} 수집 논문</h1>
      <div class="toolbar daynav">
        ${older ? `<a class="btn" href="d.html?d=${older}">← ${fmtDate(older)}</a>` : ""}
        ${newer ? `<a class="btn" href="d.html?d=${newer}">${fmtDate(newer)} →</a>` : ""}
        <span>${day.length}편</span>
      </div>
      <div class="chips">
        <a class="chip ${mj ? "" : "on"}" href="d.html?d=${d}">전체<span class="n">${day.length}</span></a>
        ${META.majors.filter((m) => counts[m.slug]).map((m) => `<a class="chip ${m.slug === mj ? "on" : ""}" href="d.html?${qs({ d, m: m.slug })}">${esc(m.name)}<span class="n">${counts[m.slug]}</span></a>`).join("")}
      </div>
      <div id="list"></div>`;
    mountList(document.getElementById("list"), items, { showDate: false });
  }

  // ---------- 페이지: 논문 ----------
  async function pagePaper() {
    const id = Q.get("id"), d = Q.get("d");
    let p = null;
    if (id && d && META.days.some((x) => x.d === d)) p = await findPaper(id, d).catch(() => null);
    if (!p) { renderNav(null); app.innerHTML = `<p class="empty">논문을 찾지 못했습니다.</p>`; return; }
    renderNav(p.j[0]);
    setTitle(p.h);
    const more = p.an > p.au.length ? ` 외 ${p.an - p.au.length}명` : "";
    app.innerHTML = `<article class="paper">
      <div class="card-top" style="margin-top:30px">${tagsHTML(p.t)}<span class="date">게시 ${fmtDate(p.p)} · 수집 ${fmtDate(p.d)}</span></div>
      <h1>${esc(p.h)}</h1>
      <div class="orig">${p.m ? `<span class="method">${esc(p.m)}</span>` : ""}${esc(p.o)}</div>
      <div class="authors">${esc(p.au.join(", "))}${more} · ${esc(p.cat || "")}</div>
      ${p.f ? `<p><span class="flag">수치 확인 필요</span> <span style="font-size:13.5px;color:var(--muted)">요약에 초록에서 확인되지 않은 수치가 있을 수 있습니다.</span></p>` : ""}
      <div class="summary-box">
        <div class="field"><h4>한 줄 요약</h4><p>${esc(p.s)}</p></div>
        ${detailHTML(p)}
      </div>
      <div class="links">
        <a class="btn" href="https://arxiv.org/abs/${esc(p.a)}" target="_blank" rel="noopener">arXiv 원문 ↗</a>
        ${p.pdf ? `<a class="btn" href="${esc(p.pdf)}" target="_blank" rel="noopener">PDF ↗</a>` : ""}
        <a class="btn" href="d.html?d=${p.d}">같은 날 논문</a>
      </div>
    </article>`;
  }

  // ---------- 페이지: 주간 다이제스트 ----------
  async function pageWeekly() {
    renderNav(null);
    const w = Q.get("w");
    const list = META.digests;
    if (!w || !list.some((x) => x.week === w)) {
      setTitle("주간 다이제스트");
      app.innerHTML = `<h1>주간 다이제스트</h1><p class="lead">한 주 동안 정리된 논문의 흐름을 분야별로 묶었습니다.</p>
        <div class="list">${list.map((dg) => `<a class="digest-card" href="w.html?w=${dg.week}"><div class="when">${dg.week} · ${fmtDate(dg.start)} – ${fmtDate(dg.end)}</div><div class="title">${esc(dg.title)}</div><p>${esc(dg.intro)}</p></a>`).join("") || `<p class="empty">아직 발행된 다이제스트가 없습니다.</p>`}</div>`;
      return;
    }
    const dg = await getJSON(`data/digest/${w}.json`);
    setTitle(dg.title);
    const ref = (ids) => ids.length ? `<ul class="refs">${ids.map((id) => {
      const p = dg.papers[id]; if (!p) return "";
      return `<li><a href="p.html?${qs({ id: p.base_id, d: p.dt })}">${esc(p.headline)}</a></li>`;
    }).join("")}</ul>` : "";
    const para = (t) => esc(t).split(/\n+/).map((x) => `<p>${x}</p>`).join("");
    const st = dg.stats;
    app.innerHTML = `<article class="digest">
      <p class="lead" style="margin:30px 0 0">${dg.week} · ${fmtDate(dg.start)} – ${fmtDate(dg.end)} · 논문 ${st.papers.toLocaleString()}편</p>
      <h1>${esc(dg.title)}</h1>
      <div class="intro">${para(dg.intro)}</div>
      <section class="block rel"><h3>신뢰성·검증 포커스</h3>${para(dg.reliability_focus.body)}${ref(dg.reliability_focus.paper_ids)}</section>
      ${dg.sections.map((s) => `<section class="block"><h3><span class="dot" style="background:${MAJOR_COLOR[s.major] || "#999"};margin-right:8px;vertical-align:3px"></span>${esc(s.title)}</h3>${para(s.body)}${ref(s.paper_ids)}</section>`).join("")}
      ${st.rising && st.rising.length ? `<h2>비중이 늘어난 주제</h2>
      <table class="rise"><thead><tr><th>중분류</th><th class="num">이번 주</th><th class="num">지난주</th><th class="num">비중 변화</th></tr></thead><tbody>
      ${st.rising.map((r) => `<tr><td><a href="c.html?${qs({ m: (MINOR[r.topic] || {}).major, s: r.topic })}">${esc(r.name)}</a></td><td class="num">${r.count}</td><td class="num">${r.prev}</td><td class="num">+${(r.share_change * 100).toFixed(1)}%p</td></tr>`).join("")}
      </tbody></table>` : ""}
      <p class="lead" style="margin-top:24px;font-size:13px">다이제스트는 ${esc(dg.model)}가 주간 통계와 논문 요약만 보고 작성했습니다.</p>
    </article>`;
  }

  // ---------- 페이지: 검색 ----------
  function pageSearch() {
    renderNav(null);
    setTitle("검색");
    app.innerHTML = `<h1>검색</h1><p class="lead">한국어 헤드라인·요약, 영어 원제, 키워드로 찾을 수 있습니다.</p><div id="search"></div>`;
    if (!window.PagefindUI) { app.insertAdjacentHTML("beforeend", `<p class="empty">검색 인덱스를 불러오지 못했습니다.</p>`); return; }
    const base = location.pathname.replace(/[^/]*$/, "");
    const ui = new window.PagefindUI({
      element: "#search", showSubResults: false, showImages: false, resetStyles: false, baseUrl: base,
      processResult: (r) => { r.meta.title = r.meta.title || r.url; return r; },
    });
    const q = Q.get("q");
    if (q) ui.triggerSearch(q);
  }

  // ---------- 페이지: 소개 ----------
  function pageAbout() {
    renderNav(null);
    setTitle("소개");
    app.innerHTML = `<div class="prose">
      <h1>소개</h1>
      <p>Paper Lens는 arXiv에 매일 올라오는 AI·머신러닝 논문을 14개 대분류와 50개 중분류로 나누고, 한국어로 정리하는 사이트입니다. 특히 <b>신뢰성·검증</b> 분야(평가·벤치마크, 환각, 불확실성, 검증기, 형식 검증, 견고성, 해석가능성)를 대표 분야로 다룹니다.</p>
      <h2>어떻게 만들어지나</h2>
      <ol>
        <li>매일 수집된 arXiv 논문 메타데이터(제목·초록)를 읽습니다.</li>
        <li>AI 모델(Gemini)이 초록만 근거로 헤드라인, 요약, 해설, 분류를 작성합니다.</li>
        <li>요약에 나온 숫자가 초록에 실제로 있는지 자동으로 대조합니다. 확인되지 않으면 <span class="flag">수치 확인 필요</span> 표시가 붙습니다.</li>
        <li>"실무 포인트"는 초록에 없는 AI의 해석이므로 <span class="flag">AI 해석</span>으로 구분합니다.</li>
      </ol>
      <h2>주의</h2>
      <p>모든 정리는 초록만 보고 자동 생성되므로 틀릴 수 있습니다. 인용하거나 의사결정에 쓰기 전에 반드시 arXiv 원문을 확인하세요.</p>
      <p style="color:var(--faint);font-size:14px">분류 체계 버전 ${esc(META.taxonomy_version)} · 마지막 갱신 ${esc(META.generated_at.replace("T", " ").replace("Z", " UTC"))}</p>
    </div>`;
  }

  function pageInsights() {
    renderNav(null);
    setTitle("시각화");
    if (!window.PaperLensViz) { app.innerHTML = `<p class="empty">시각화 스크립트를 불러오지 못했습니다.</p>`; return; }
    return window.PaperLensViz.render({ app, META, MINOR, MAJOR, MAJOR_COLOR, getJSON, esc, fmtDate, qs, sparkline });
  }

  const PAGES = { home: pageHome, category: pageCategory, day: pageDay, paper: pagePaper, weekly: pageWeekly, search: pageSearch, about: pageAbout, insights: pageInsights };

  getJSON("data/meta.json").then((meta) => {
    indexMeta(meta);
    return (PAGES[PAGE] || pageHome)();
  }).catch((err) => {
    console.error(err);
    app.innerHTML = `<p class="empty">데이터를 불러오지 못했습니다. 잠시 후 다시 시도해 주세요.</p>`;
  });
})();

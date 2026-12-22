/* AI 논문 일보 — 정적 데이터(JSON 조각)를 불러와 페이지를 그린다. 프레임워크 없음.
 *
 * 피드(index.html, d.html): 일간 / 주간 / 월간 전환 + 날짜 이동 + 분야 필터 + 옆 패널
 * 분야(c.html): m 없으면 분야 개요, 있으면 분야별 목록
 * 그 외: 논문 상세(p), 주간 다이제스트(w), 검색, 소개, 시각화(viz.js)
 */
(() => {
  "use strict";

  const app = document.getElementById("app");
  const PAGE = document.body.dataset.page;
  const BUILD = document.body.dataset.build || "";
  const Q = new URLSearchParams(location.search);
  const PAGE_SIZE = 30;
  const REL = "reliability";

  // ---------- 테마 ----------
  const ICON_SUN = `<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="4.2"/><path d="M12 2.5v2M12 19.5v2M2.5 12h2M19.5 12h2M5.3 5.3l1.4 1.4M17.3 17.3l1.4 1.4M5.3 18.7l1.4-1.4M17.3 6.7l1.4-1.4"/></svg>`;
  const ICON_MOON = `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20.5 14.2A8.5 8.5 0 0 1 9.8 3.5a8.5 8.5 0 1 0 10.7 10.7z"/></svg>`;
  const themeBtn = document.getElementById("theme-btn");
  function paintThemeBtn() {
    const dark = document.documentElement.dataset.theme === "dark";
    themeBtn.innerHTML = dark ? ICON_SUN : ICON_MOON;
    themeBtn.setAttribute("aria-label", dark ? "라이트 모드로 전환" : "다크 모드로 전환");
  }
  themeBtn.addEventListener("click", () => {
    const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = next;
    try { localStorage.setItem("theme", next); } catch (e) { /* 저장 불가 환경 */ }
    paintThemeBtn();
    document.dispatchEvent(new CustomEvent("themechange", { detail: next }));
  });
  paintThemeBtn();

  // ---------- 유틸 ----------
  const cache = new Map();
  function getJSON(path) {
    if (!cache.has(path)) {
      // 일시적인 실패(배포·재빌드 중 등)는 잠깐 쉬었다가 두 번 더 시도한다. 404는 바로 실패.
      const url = BUILD ? `${path}${path.includes("?") ? "&" : "?"}v=${BUILD}` : path;
      const load = (left) => fetch(url).then((r) => {
        if (r.status === 404) throw Object.assign(new Error(`${path}: 404`), { final: true });
        if (!r.ok) throw new Error(`${path}: ${r.status}`);
        return r.json();
      }).catch((err) => {
        if (err.final || left <= 0) throw err;
        return new Promise((res) => setTimeout(res, left === 2 ? 400 : 1200)).then(() => load(left - 1));
      });
      const p = load(2);
      p.catch(() => cache.delete(path)); // 실패한 요청은 캐시에 남기지 않는다
      cache.set(path, p);
    }
    return cache.get(path);
  }
  const tryJSON = (path) => getJSON(path).catch(() => null);
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const fmtDate = (d) => { if (!d) return ""; const [y, m, dd] = d.split("-"); return `${y}.${m}.${dd}`; };
  const DOW = ["일", "월", "화", "수", "목", "금", "토"];
  const dateObj = (d) => { const [y, m, dd] = d.split("-").map(Number); return new Date(Date.UTC(y, m - 1, dd)); };
  const fmtDay = (d) => { const o = dateObj(d); return `${o.getUTCMonth() + 1}월 ${o.getUTCDate()}일 (${DOW[o.getUTCDay()]})`; };
  const fmtMonth = (mo) => { const [y, m] = mo.split("-"); return `${y}년 ${Number(m)}월`; };
  const fmtShort = (d) => { const o = dateObj(d); return `${o.getUTCMonth() + 1}.${o.getUTCDate()}`; };
  const setTitle = (t) => { document.title = `${t} · AI 논문 일보`; };
  const qs = (obj) => Object.entries(obj).filter(([, v]) => v !== undefined && v !== null && v !== "").map(([k, v]) => `${k}=${encodeURIComponent(v)}`).join("&");
  const byDateDesc = (a, b) => (b.d > a.d ? 1 : b.d < a.d ? -1 : b.i > a.i ? 1 : b.i < a.i ? -1 : 0);

  let META = null;
  const MINOR = {}; // slug -> {name, major}
  const MAJOR = {}; // slug -> {name, desc, minors}
  const MAJOR_ORDER = {};

  function indexMeta(meta) {
    META = meta;
    meta.majors.forEach((mj, i) => {
      MAJOR[mj.slug] = mj;
      MAJOR_ORDER[mj.slug] = i;
      for (const mn of mj.minors) MINOR[mn.slug] = { name: mn.name, major: mj.slug };
    });
    MINOR.other = { name: "기타", major: "other" };
    MAJOR.other = { slug: "other", name: "기타", desc: "", minors: [{ slug: "other", name: "기타" }] };
    MAJOR_ORDER.other = 999;
  }

  function markNav(key) {
    document.querySelectorAll(".main-nav a").forEach((a) => a.classList.toggle("on", a.dataset.nav === key));
    const input = document.getElementById("q");
    if (input && Q.get("q") && PAGE === "search") input.value = Q.get("q");
  }

  function sparkline(values, color = "currentColor", w = 92, h = 28) {
    if (!values.length) return "";
    const max = Math.max(...values, 1e-9), min = Math.min(...values);
    const span = max - min || 1;
    const step = values.length > 1 ? w / (values.length - 1) : 0;
    const pts = values.map((v, i) => `${(i * step).toFixed(1)},${(h - 3 - ((v - min) / span) * (h - 6)).toFixed(1)}`);
    return `<svg class="spark" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" aria-hidden="true"><polyline fill="none" stroke="${color}" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round" points="${pts.join(" ")}"/></svg>`;
  }
  const weeklyShare = (counts) => counts.map((c, i) => (META.week_total[i] ? c / META.week_total[i] : 0));
  const isRel = (it) => (it.t || []).some((t) => MINOR[t] && MINOR[t].major === REL);

  // ---------- 카드 ----------
  function tagsHTML(topics) {
    return topics.map((t) => {
      const mn = MINOR[t] || { name: t, major: "other" };
      return `<a class="tag${mn.major === REL ? " rel" : ""}" href="c.html?${qs({ m: mn.major, s: t })}">${esc(mn.name)}</a>`;
    }).join(", ");
  }
  const paperURL = (it) => `p.html?${qs({ id: it.i, d: it.d })}`;
  const arxivId = (it) => it.a || it.i;

  // ---------- 저장함 (이 브라우저에만 저장) ----------
  const SAVE_KEY = "pl_saved";
  const SAVE_FIELDS = ["i", "a", "d", "o", "h", "m", "t", "j", "k", "s", "an", "f", "c"];
  function loadSaved() {
    try { return JSON.parse(localStorage.getItem(SAVE_KEY) || "{}"); } catch (e) { return {}; }
  }
  function storeSaved(obj) {
    try { localStorage.setItem(SAVE_KEY, JSON.stringify(obj)); return true; } catch (e) { return false; }
  }
  const isSaved = (id) => Object.prototype.hasOwnProperty.call(loadSaved(), id);
  const SEEN = new Map(); // 화면에 그린 항목 (저장할 때 쓴다)
  const saveBtn = (it) => {
    const on = isSaved(it.i);
    return `<button type="button" class="save${on ? " on" : ""}" aria-pressed="${on}" title="${on ? "저장함에서 빼기" : "저장함에 넣기"}">${on ? "저장됨" : "저장"}</button>`;
  };
  const safeURL = (u) => (/^https?:\/\//.test(u || "") ? u : "");

  function cardHTML(it, { showDate = true } = {}) {
    SEEN.set(it.i, it);
    const code = safeURL(it.c);
    return `<article class="card${isRel(it) ? " rel" : ""}" data-id="${esc(it.i)}" data-d="${esc(it.d)}">
      <div class="card-tags">${isRel(it) ? `<b class="kick">신뢰성</b><span class="sep">/</span>` : ""}<span class="tags">${tagsHTML(it.t)}</span>${showDate ? `<span class="date">${fmtDate(it.d)}</span>` : ""}</div>
      <h3 class="headline"><a href="${paperURL(it)}">${esc(it.h)}</a></h3>
      <div class="orig">${it.m ? `<span class="method">${esc(it.m)}</span>` : ""}${esc(it.o)}</div>
      <p class="summary clamp">${esc(it.s)}</p>
      <div class="detail" hidden></div>
      <div class="card-foot">
        <button type="button" class="expand" aria-expanded="false">자세히 ▾</button>
        <a href="https://arxiv.org/abs/${esc(arxivId(it))}" target="_blank" rel="noopener">원문</a>
        <a href="https://arxiv.org/pdf/${esc(arxivId(it))}" target="_blank" rel="noopener">PDF</a>
        ${code ? `<a class="code" href="${esc(code)}" target="_blank" rel="noopener" title="초록에 적힌 코드 저장소">코드 ↗</a>` : ""}
        ${it.an ? `<span>저자 ${it.an}명</span>` : ""}
        ${saveBtn(it)}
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
      ${p.k && p.k.length ? `<div class="kw">${p.k.map((k) => `<a href="search.html?q=${encodeURIComponent(k)}">${esc(k)}</a>`).join("")}</div>` : ""}`;
  }

  async function findPaper(id, d) {
    const day = await getJSON(`data/day/${d}.json`);
    return day.find((x) => x.i === id) || null;
  }

  app.addEventListener("click", async (e) => {
    const sv = e.target.closest("button.save");
    if (sv) {
      const id = sv.closest("[data-id]").dataset.id;
      const saved = loadSaved();
      if (saved[id]) delete saved[id];
      else {
        const it = SEEN.get(id);
        if (!it) return;
        saved[id] = Object.fromEntries(SAVE_FIELDS.filter((k) => it[k] !== undefined).map((k) => [k, it[k]]));
        saved[id].at = Date.now();
      }
      if (!storeSaved(saved)) { sv.textContent = "저장 실패"; return; }
      const on = !!saved[id];
      document.querySelectorAll(`[data-id="${CSS.escape(id)}"] button.save`).forEach((b) => {
        b.classList.toggle("on", on); b.setAttribute("aria-pressed", on); b.textContent = on ? "저장됨" : "저장";
        b.title = on ? "저장함에서 빼기" : "저장함에 넣기";
      });
      return;
    }
    const btn = e.target.closest("button.expand");
    if (!btn) return;
    const card = btn.closest(".card");
    const box = card.querySelector(".detail");
    const open = btn.getAttribute("aria-expanded") === "true";
    if (open) {
      box.hidden = true; card.classList.remove("open");
      btn.setAttribute("aria-expanded", "false"); btn.textContent = "자세히 ▾";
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
    box.hidden = false; card.classList.add("open");
    btn.setAttribute("aria-expanded", "true"); btn.textContent = "접기 ▴";
  });

  // 목록 + 더보기. group: 항목 → 묶음 키 (바뀔 때마다 묶음 제목을 넣는다)
  function mountList(el, items, opts = {}) {
    let shown = 0, lastGroup = null;
    const listEl = document.createElement("div");
    listEl.className = "list";
    const moreBtn = document.createElement("button");
    moreBtn.className = "btn more";
    el.innerHTML = "";
    if (!items.length) { el.innerHTML = `<p class="empty">${opts.emptyText || "논문이 없습니다."}</p>`; return; }
    el.append(listEl, moreBtn);
    const groupCount = {};
    if (opts.group) for (const it of items) { const g = opts.group(it); groupCount[g] = (groupCount[g] || 0) + 1; }
    function more() {
      const next = items.slice(shown, shown + (opts.pageSize || PAGE_SIZE));
      let html = "";
      for (const it of next) {
        if (opts.group) {
          const g = opts.group(it);
          if (g !== lastGroup) { html += opts.groupHead(g, groupCount[g]); lastGroup = g; }
        }
        html += cardHTML(it, opts);
      }
      listEl.insertAdjacentHTML("beforeend", html);
      shown += next.length;
      moreBtn.hidden = shown >= items.length;
      moreBtn.textContent = `더 보기 (${items.length - shown}편 남음)`;
    }
    moreBtn.addEventListener("click", more);
    more();
  }

  async function loadTopicMonth(minors, month) {
    const parts = await Promise.all(minors.map((t) => tryJSON(`data/topic/${t}/${month}.json`)));
    const seen = new Set(), out = [];
    for (const arr of parts) for (const it of arr || []) if (!seen.has(it.i)) { seen.add(it.i); out.push(it); }
    return out.sort(byDateDesc);
  }
  function monthsFor(minors) {
    const s = new Set();
    for (const t of minors) for (const m of META.minor_months[t] || []) s.add(m);
    return [...s].sort().reverse();
  }
  const allMonths = () => [...new Set(META.days.map((x) => x.d.slice(0, 7)))].sort().reverse();

  // ---------- 옆 패널 ----------
  function spotlightPanel(items, title, moreHref) {
    const rel = items.filter((it) => isRel(it) && !it.f).slice(0, 5);
    if (!rel.length) return "";
    return `<section class="panel rel"><h3>${esc(title)}<a href="${moreHref}">더 보기</a></h3>
      ${rel.map((it) => `<a class="side-item" href="${paperURL(it)}">
        <div class="t">${esc(it.t.filter((t) => MINOR[t] && MINOR[t].major === REL).map((t) => MINOR[t].name).join(" · "))}</div>
        <div class="h">${esc(it.h)}</div></a>`).join("")}</section>`;
  }
  function digestPanel() {
    const dg = META.digests[0];
    if (!dg) return "";
    return `<section class="panel"><h3>주간 다이제스트<a href="w.html">지난 호</a></h3>
      <a class="digest-card" href="w.html?w=${dg.week}"><div class="when">${fmtDate(dg.start)} – ${fmtDate(dg.end)}</div>
      <div class="title">${esc(dg.title)}</div><p>${esc(dg.intro)}</p></a></section>`;
  }
  function barsPanel(counts, title, hrefFor, active) {
    const rows = META.majors.map((m) => [m, counts[m.slug] || 0]).filter(([, n]) => n > 0).sort((a, b) => b[1] - a[1]);
    if (!rows.length) return "";
    const max = rows[0][1];
    return `<section class="panel"><h3>${esc(title)}</h3><div class="bars">
      ${rows.map(([m, n]) => `<a class="bar${m.slug === REL ? " rel" : ""}${m.slug === active ? " on" : ""}" href="${hrefFor(m.slug)}" title="${esc(m.name)} ${n}편">
        <span>${esc(m.name)}</span><span class="track"><span class="fill" style="display:block;width:${(100 * n / max).toFixed(1)}%"></span></span><span class="v">${n}</span></a>`).join("")}
      </div><p class="muted" style="font-size:12px;margin:8px 0 0">한 논문이 여러 분야에 들어갈 수 있습니다.</p></section>`;
  }

  // ---------- 페이지: 피드 ----------
  async function pageFeed() {
    markNav("feed");
    const v = ["day", "week", "month"].includes(Q.get("v")) ? Q.get("v") : "day";
    const sort = Q.get("s") === "new" ? "new" : "field";
    const codeOnly = Q.get("code") === "1";
    if (!META.days.length) { app.innerHTML = `<p class="empty">아직 정리된 논문이 없습니다.</p>`; return; }

    const link = (o) => `./?${qs({ v, d: Q.get("d"), w: Q.get("w"), mo: Q.get("mo"), m: Q.get("m"), s: sort === "new" ? "new" : "", code: codeOnly ? "1" : "", ...o })}`;
    const seg = `<nav class="seg" aria-label="기간">
      <a class="${v === "day" ? "on" : ""}" href="./?v=day">일간</a>
      <a class="${v === "week" ? "on" : ""}" href="./?v=week">주간</a>
      <a class="${v === "month" ? "on" : ""}" href="./?v=month">월간</a></nav>`;
    const navBox = (prevHref, label, nextHref) => `<div class="datenav">
      <a href="${prevHref || "#"}" aria-label="이전" ${prevHref ? "" : 'aria-disabled="true"'}>‹</a>
      <span class="cur">${label}</span>
      <a href="${nextHref || "#"}" aria-label="다음" ${nextHref ? "" : 'aria-disabled="true"'}>›</a></div>`;
    const intro = `<p class="intro-line">arXiv AI 논문을 분야별로 나누고 한국어로 정리합니다 · 지금까지 <b>${META.total.toLocaleString()}</b>편 · 매일 갱신</p>`;

    if (v === "month") return feedMonth({ seg, navBox, intro });

    let items, title, label, prevHref, nextHref, spotTitle, spotHref;
    if (v === "day") {
      const days = META.days.map((x) => x.d);
      const d = days.includes(Q.get("d")) ? Q.get("d") : days[0];
      const i = days.indexOf(d);
      items = await getJSON(`data/day/${d}.json`);
      title = `${fmtDay(d)} 논문`; label = fmtDate(d);
      prevHref = days[i + 1] && link({ d: days[i + 1], m: "" });
      nextHref = days[i - 1] && link({ d: days[i - 1], m: "" });
      spotTitle = "이날의 신뢰성·검증"; spotHref = link({ d, m: REL });
      setTitle(i === 0 ? "오늘의 AI 논문" : `${fmtDate(d)} 논문`);
    } else {
      const weeks = META.weeks.slice().reverse();
      const w = weeks.includes(Q.get("w")) ? Q.get("w") : weeks[0];
      const i = weeks.indexOf(w);
      const [ws, we] = META.week_range[w];
      items = (await tryJSON(`data/week/${w}.json`)) || [];
      title = `${fmtShort(ws)} – ${fmtShort(we)} 주간 논문`; label = `${fmtDate(ws)} 주`;
      prevHref = weeks[i + 1] && link({ w: weeks[i + 1], m: "" });
      nextHref = weeks[i - 1] && link({ w: weeks[i - 1], m: "" });
      spotTitle = "이번 주 신뢰성·검증"; spotHref = link({ w, m: REL });
      setTitle(`${fmtDate(ws)} 주간 논문`);
    }

    const counts = {};
    for (const it of items) for (const j of it.j) counts[j] = (counts[j] || 0) + 1;
    const mj = MAJOR[Q.get("m")] && counts[Q.get("m")] ? Q.get("m") : "";
    const nCode = items.filter((it) => safeURL(it.c)).length;
    let list = mj ? items.filter((it) => it.j.includes(mj)) : items.slice();
    if (codeOnly) list = list.filter((it) => safeURL(it.c));
    const grouped = sort === "field" && !mj;
    if (sort === "new") list.sort(byDateDesc);
    else list.sort((a, b) => (MAJOR_ORDER[a.j[0]] ?? 999) - (MAJOR_ORDER[b.j[0]] ?? 999) || byDateDesc(a, b));

    app.innerHTML = `
      <div class="feed-head">
        <h1 class="feed-title">${esc(title)}<span class="count">${items.length.toLocaleString()}편</span></h1>
        <div class="feed-ctrl">${seg}${navBox(prevHref, label, nextHref)}</div>
      </div>
      ${intro}
      <div class="layout">
        <div class="main">
          <div class="filter-row">
            <div class="chips scroll" aria-label="분야 필터">
              <a class="chip ${mj ? "" : "on"}" href="${link({ m: "" })}">전체<span class="n">${items.length}</span></a>
              ${META.majors.filter((m) => counts[m.slug]).map((m) => `<a class="chip${m.slug === REL ? " rel" : ""}${m.slug === mj ? " on" : ""}" href="${link({ m: m.slug })}">${esc(m.name)}<span class="n">${counts[m.slug]}</span></a>`).join("")}
            </div>
            <div class="sort" role="group" aria-label="정렬">
              <button type="button" class="${sort === "field" ? "on" : ""}" data-s="">분야순</button>
              <button type="button" class="${sort === "new" ? "on" : ""}" data-s="new">최신순</button>
              <a class="code-toggle${codeOnly ? " on" : ""}" href="${link({ code: codeOnly ? "" : "1" })}" title="초록에 코드 저장소 링크가 있는 논문만">코드 공개 ${nCode}</a>
            </div>
          </div>
          <div id="list"></div>
        </div>
        <aside class="side">
          ${spotlightPanel(items, spotTitle, spotHref)}
          ${barsPanel(counts, v === "day" ? "이날 분야 분포" : "이번 주 분야 분포", (s) => link({ m: s }), mj)}
          ${digestPanel()}
        </aside>
      </div>`;
    app.querySelectorAll(".sort button").forEach((b) => b.addEventListener("click", () => { location.href = link({ s: b.dataset.s }); }));
    mountList(document.getElementById("list"), list, {
      showDate: v !== "day",
      group: grouped ? (it) => it.j[0] : null,
      groupHead: (g, n) => `<div class="group-head${g === REL ? " rel" : ""}">${esc((MAJOR[g] || MAJOR.other).name)} <span class="n" title="논문의 첫 번째 분류 기준. 위 필터 숫자는 해당 분야가 붙은 논문 전체">대표 분야 ${n}편</span><a href="${link({ m: g })}">이 분야 전체 보기</a></div>`,
    });
  }

  async function feedMonth({ seg, navBox, intro }) {
    const months = allMonths();
    const mo = months.includes(Q.get("mo")) ? Q.get("mo") : months[0];
    const i = months.indexOf(mo);
    const mj = MAJOR[Q.get("m")] ? Q.get("m") : REL;
    const link = (o) => `./?${qs({ v: "month", mo, m: mj, ...o })}`;
    setTitle(`${fmtMonth(mo)} 논문`);

    // 달력: 날짜별 정리 편수 (진할수록 많음)
    const dayN = Object.fromEntries(META.days.filter((x) => x.d.startsWith(mo)).map((x) => [x.d, x.n]));
    const [y, m] = mo.split("-").map(Number);
    const first = new Date(Date.UTC(y, m - 1, 1)).getUTCDay();
    const last = new Date(Date.UTC(y, m, 0)).getUTCDate();
    const maxN = Math.max(1, ...Object.values(dayN));
    const total = Object.values(dayN).reduce((a, b) => a + b, 0);
    let cells = DOW.map((d) => `<div class="dow">${d}</div>`).join("");
    for (let k = 0; k < first; k++) cells += `<div class="c blank"></div>`;
    for (let dd = 1; dd <= last; dd++) {
      const d = `${mo}-${String(dd).padStart(2, "0")}`;
      const n = dayN[d];
      if (n) {
        const t = Math.sqrt(n / maxN);
        cells += `<a class="c has" href="./?v=day&d=${d}" title="${fmtDate(d)} · ${n}편" style="background:color-mix(in srgb, var(--accent) ${Math.round(12 + 50 * t)}%, var(--surface))"><span>${dd}</span><span class="n">${n}</span></a>`;
      } else cells += `<div class="c"><span>${dd}</span></div>`;
    }

    const minors = MAJOR[mj].minors.map((x) => x.slug);
    const items = await loadTopicMonth(minors, mo);
    app.innerHTML = `
      <div class="feed-head">
        <h1 class="feed-title">${fmtMonth(mo)} 논문<span class="count">${total.toLocaleString()}편</span></h1>
        <div class="feed-ctrl">${seg}${navBox(months[i + 1] && link({ mo: months[i + 1] }), fmtMonth(mo), months[i - 1] && link({ mo: months[i - 1] }))}</div>
      </div>
      ${intro}
      <div class="cal-wrap" style="margin:14px 0 8px">
        <div class="cal" aria-label="날짜별 정리 편수">${cells}</div>
        <div class="cal-side"><p>날짜를 누르면 그날 논문을 봅니다. 색이 진할수록 정리된 논문이 많은 날입니다.</p>
          <p>한 달 치를 한 번에 보여주면 너무 많아서, 월간 보기는 <b>분야를 하나 골라서</b> 봅니다.</p></div>
      </div>
      <div class="filter-row"><div class="chips scroll" aria-label="분야">
        ${META.majors.map((x) => `<a class="chip${x.slug === REL ? " rel" : ""}${x.slug === mj ? " on" : ""}" href="${link({ m: x.slug })}">${esc(x.name)}</a>`).join("")}
      </div></div>
      <h2 style="margin-top:18px">${esc(MAJOR[mj].name)} <span class="muted">${items.length.toLocaleString()}편</span></h2>
      <div id="list"></div>`;
    mountList(document.getElementById("list"), items, { emptyText: "이 달에는 이 분야 논문이 없습니다." });
  }

  // ---------- 페이지: 분야 ----------
  function majorTabs(active) {
    return `<div class="chips scroll" style="margin-top:22px" aria-label="대분류">
      <a class="chip ${active ? "" : "on"}" href="c.html">전체 분야</a>
      ${META.majors.map((m) => `<a class="chip${m.slug === REL ? " rel" : ""}${m.slug === active ? " on" : ""}" href="c.html?m=${m.slug}">${esc(m.name)}</a>`).join("")}</div>`;
  }

  function categoryOverview() {
    setTitle("분야");
    const lastW = META.weeks.length - 1;
    const totals = {};
    for (const m of META.majors) totals[m.slug] = META.week_major[m.slug].reduce((a, b) => a + b, 0);
    app.innerHTML = `${majorTabs("")}
      <h1>분야</h1>
      <p class="lead">대분류 ${META.majors.length}개, 중분류 ${META.majors.reduce((a, m) => a + m.minors.length, 0)}개로 나눴습니다. 한 논문은 최대 3개 중분류에 들어갑니다.</p>
      <div class="grid">${META.majors.map((m) => {
        const share = weeklyShare(META.week_major[m.slug]);
        const cur = META.week_major[m.slug][lastW] || 0;
        const d = lastW > 0 ? (share[lastW] - share[lastW - 1]) * 100 : 0;
        const cls = Math.abs(d) < 0.3 ? "flat" : d > 0 ? "up" : "down";
        const sign = cls === "flat" ? "±" : d > 0 ? "▲" : "▼";
        return `<a class="major-card${m.slug === REL ? " rel" : ""}" href="c.html?m=${m.slug}">
          <div class="name">${esc(m.name)}</div>
          <div class="desc">${esc(m.desc)}</div>
          <div class="minors">${m.minors.map((x) => esc(x.name)).join(" · ")}</div>
          <div class="num"><span class="count">${totals[m.slug].toLocaleString()}<small>편 · 이번 주 ${cur}</small></span>
            ${lastW > 0 ? `<span class="side-n">${sparkline(share.slice(-8), m.slug === REL ? "var(--accent)" : "var(--faint)")}<span class="delta ${cls}">비중 ${sign}${Math.abs(d).toFixed(1)}%p</span></span>` : ""}</div>
        </a>`;
      }).join("")}</div>
      ${lastW > 0 ? `<p class="muted" style="font-size:12.5px;margin-top:10px">작은 그래프와 증감은 전체 논문 중 그 분야가 차지한 비중의 주별 변화입니다. 과거 데이터를 채우는 동안에는 흔들릴 수 있습니다.</p>` : ""}`;
  }

  async function pageCategory() {
    markNav("category");
    if (!MAJOR[Q.get("m")] || Q.get("m") === "other") return categoryOverview();
    const m = Q.get("m");
    const major = MAJOR[m];
    const sub = major.minors.some((x) => x.slug === Q.get("s")) ? Q.get("s") : "";
    setTitle(sub ? `${MINOR[sub].name} · ${major.name}` : major.name);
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

    app.innerHTML = `${majorTabs(m)}
      <div class="cat-head${m === REL ? " rel" : ""}"><h1>${esc(major.name)}${sub ? ` <span class="sub">· ${esc(MINOR[sub].name)}</span>` : ""}</h1></div>
      <p class="lead">${esc(major.desc)}</p>
      <div class="chips">
        <a class="chip ${sub ? "" : "on"}" href="${link({ s: "", k: "" })}">전체<span class="n">${allInMonth.length}</span></a>
        ${major.minors.map((x) => `<a class="chip ${x.slug === sub ? "on" : ""}" href="${link({ s: x.slug, k: "" })}">${esc(x.name)}<span class="n">${counts[x.slug] || 0}</span></a>`).join("")}
      </div>
      <div class="toolbar">
        <label>월 <select id="month">${months.map((mo) => `<option value="${mo}" ${mo === month ? "selected" : ""}>${fmtMonth(mo)}</option>`).join("")}</select></label>
        <span>${items.length}편</span>
        ${share.length > 1 ? `<span style="margin-left:auto;display:flex;align-items:center;gap:6px">최근 ${share.length}주 비중 ${sparkline(share, m === REL ? "var(--accent)" : "var(--muted)", 110, 26)}</span>` : ""}
      </div>
      ${topKw.length ? `<div class="chips">${kw ? `<a class="chip on" href="${link({ k: "" })}">${esc(kw)} ✕</a>` : ""}
        ${topKw.filter(([k]) => k !== kw).map(([k, n]) => `<a class="chip" href="${link({ k })}">${esc(k)}<span class="n">${n}</span></a>`).join("")}</div>` : ""}
      <div id="list"></div>`;
    document.getElementById("month").addEventListener("change", (e) => { location.href = link({ mo: e.target.value }); });
    mountList(document.getElementById("list"), items, { emptyText: "이 달에는 정리된 논문이 없습니다." });
  }

  // ---------- 페이지: 논문 ----------
  async function pagePaper() {
    markNav("feed");
    const id = Q.get("id"), d = Q.get("d");
    let p = null;
    if (id && d && META.days.some((x) => x.d === d)) p = await findPaper(id, d).catch(() => null);
    if (!p) { app.innerHTML = `<p class="empty">논문을 찾지 못했습니다.</p>`; return; }
    setTitle(p.h);
    const more = p.an > p.au.length ? ` 외 ${p.an - p.au.length}명` : "";
    const first = MINOR[p.t[0]] || MINOR.other;
    SEEN.set(p.i, p);
    app.innerHTML = `<article class="paper" data-id="${esc(p.i)}">
      <div class="crumbs"><a href="c.html?m=${first.major}">${esc((MAJOR[first.major] || MAJOR.other).name)}</a> › <a href="c.html?${qs({ m: first.major, s: p.t[0] })}">${esc(first.name)}</a> · <a href="./?v=day&d=${p.d}">${fmtDate(p.d)} 수집</a></div>
      <h1>${esc(p.h)}</h1>
      <div class="orig">${p.m ? `<span class="method">${esc(p.m)}</span>` : ""}${esc(p.o)}</div>
      <div class="authors">${esc(p.au.join(", "))}${more} · ${esc(p.cat || "")} · 게시 ${fmtDate(p.p)}</div>
      <div class="card-tags" style="margin-bottom:12px"><span class="tags">${tagsHTML(p.t)}</span></div>
      ${p.f ? `<p><span class="flag">수치 확인 필요</span> <span style="font-size:13.5px;color:var(--muted)">요약에 초록에서 확인되지 않은 수치가 있을 수 있습니다.</span></p>` : ""}
      <div class="summary-box">
        <div class="field"><h4>한 줄 요약</h4><p>${esc(p.s)}</p></div>
        ${detailHTML(p)}
      </div>
      <div class="links">
        <a class="btn" href="https://arxiv.org/abs/${esc(p.a)}" target="_blank" rel="noopener">arXiv 원문 ↗</a>
        ${p.pdf ? `<a class="btn" href="${esc(p.pdf)}" target="_blank" rel="noopener">PDF ↗</a>` : ""}
        ${safeURL(p.c) ? `<a class="btn" href="${esc(p.c)}" target="_blank" rel="noopener">코드 ↗</a>` : ""}
        ${safeURL(p.pg) ? `<a class="btn" href="${esc(p.pg)}" target="_blank" rel="noopener">프로젝트 페이지 ↗</a>` : ""}
        <a class="btn" href="./?v=day&d=${p.d}">같은 날 논문</a>
        <span class="btn-save">${saveBtn(p)}</span>
      </div>
      <section class="related" id="related"></section>
    </article>`;
    const rel = (await tryJSON(`data/topic/${p.t[0]}/${p.d.slice(0, 7)}.json`)) || [];
    const pick = rel.filter((x) => x.i !== p.i).sort(byDateDesc).slice(0, 5);
    if (pick.length) {
      document.getElementById("related").innerHTML = `<div class="section-head"><h2>같은 주제 · ${esc(first.name)}</h2><a href="c.html?${qs({ m: first.major, s: p.t[0] })}">전체 보기 →</a></div>
        <div class="list">${pick.map((x) => cardHTML(x)).join("")}</div>`;
    }
  }

  // ---------- 페이지: 주간 다이제스트 ----------
  async function pageWeekly() {
    markNav("weekly");
    const w = Q.get("w");
    const list = META.digests;
    if (!w || !list.some((x) => x.week === w)) {
      setTitle("주간 다이제스트");
      app.innerHTML = `<div class="digest"><h1>주간 다이제스트</h1><p class="lead">한 주 동안 정리된 논문의 흐름을 분야별로 묶었습니다. 매주 월요일 발행됩니다.</p>
        <div class="list">${list.map((dg) => `<a class="digest-card" href="w.html?w=${dg.week}"><div class="when">${dg.week} · ${fmtDate(dg.start)} – ${fmtDate(dg.end)}</div><div class="title">${esc(dg.title)}</div><p>${esc(dg.intro)}</p></a>`).join("") || `<p class="empty">아직 발행된 다이제스트가 없습니다. 한 주 분량이 모이면 발행됩니다.</p>`}</div></div>`;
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
      <p class="lead" style="margin:28px 0 0">${dg.week} · ${fmtDate(dg.start)} – ${fmtDate(dg.end)} · 논문 ${st.papers.toLocaleString()}편 · <a href="./?v=week&w=${dg.week}">이 주 논문 목록</a></p>
      <h1>${esc(dg.title)}</h1>
      <div class="intro">${para(dg.intro)}</div>
      <section class="block rel"><h3>신뢰성·검증 포커스</h3>${para(dg.reliability_focus.body)}${ref(dg.reliability_focus.paper_ids)}</section>
      ${dg.sections.map((s) => `<section class="block"><h3>${esc(s.title)}<span class="mj">${esc((MAJOR[s.major] || MAJOR.other).name)}</span></h3>${para(s.body)}${ref(s.paper_ids)}</section>`).join("")}
      ${st.rising && st.rising.length ? `<h2>비중이 늘어난 주제</h2>
      <table class="rise"><thead><tr><th>중분류</th><th class="num">이번 주</th><th class="num">지난주</th><th class="num">비중 변화</th></tr></thead><tbody>
      ${st.rising.map((r) => `<tr><td><a href="c.html?${qs({ m: (MINOR[r.topic] || {}).major, s: r.topic })}">${esc(r.name)}</a></td><td class="num">${r.count}</td><td class="num">${r.prev}</td><td class="num">+${(r.share_change * 100).toFixed(1)}%p</td></tr>`).join("")}
      </tbody></table>` : ""}
      <p class="lead" style="margin-top:24px;font-size:13px">다이제스트는 ${esc(dg.model)}가 주간 통계와 논문 요약만 보고 작성했습니다.</p>
    </article>`;
  }

  // ---------- 페이지: 검색 ----------
  function pageSearch() {
    markNav("");
    setTitle("검색");
    app.innerHTML = `<h1>검색</h1><p class="lead">한국어 헤드라인·요약, 영어 원제, 방법 이름, 키워드로 찾을 수 있습니다.</p><div id="search"></div>`;
    if (!window.PagefindUI) { app.insertAdjacentHTML("beforeend", `<p class="empty">검색 인덱스를 불러오지 못했습니다.</p>`); return; }
    const base = location.pathname.replace(/[^/]*$/, "");
    const ui = new window.PagefindUI({
      element: "#search", showSubResults: false, showImages: false, resetStyles: false, baseUrl: base,
      processResult: (r) => { if (r.meta.link) r.url = base + r.meta.link; delete r.meta.link; r.meta.title = r.meta.title || r.url; return r; },
    });
    const q = Q.get("q");
    if (q) ui.triggerSearch(q);
  }

  // ---------- 페이지: 소개 ----------
  function pageAbout() {
    markNav("about");
    setTitle("소개");
    app.innerHTML = `<div class="prose">
      <h1>소개</h1>
      <p>AI 논문 일보는 arXiv에 매일 올라오는 AI·머신러닝 논문을 ${META.majors.length}개 대분류와 50개 중분류로 나누고, 한국어로 정리하는 사이트입니다. 특히 <b>신뢰성·검증</b> 분야(평가·벤치마크, 환각, 불확실성, 검증기, 형식 검증, 견고성, 해석가능성)를 대표 분야로 다룹니다.</p>
      <h2>어떻게 만들어지나</h2>
      <ol>
        <li>매일 수집된 arXiv 논문 메타데이터(제목·초록)를 읽습니다.</li>
        <li>AI 모델(Gemini)이 초록만 근거로 헤드라인, 요약, 해설, 분류를 작성합니다.</li>
        <li>요약에 나온 숫자가 초록에 실제로 있는지 자동으로 대조합니다. 확인되지 않으면 <span class="flag">수치 확인 필요</span> 표시가 붙습니다.</li>
        <li>"실무 포인트"는 초록에 없는 AI의 해석이므로 <span class="flag">AI 해석</span>으로 구분합니다.</li>
      </ol>
      <h2 id="feeds">구독 (RSS / Atom)</h2>
      <p>피드 리더(Feedly, Inoreader, Slack RSS 앱 등)에 주소를 넣으면 새 논문을 받아볼 수 있습니다.</p>
      <ul>
        <li><a href="feed.xml">새 논문 전체</a> (최신 100편)</li>
        ${META.majors.map((m) => `<li><a href="feeds/${m.slug}.xml">${esc(m.name)}</a></li>`).join("")}
      </ul>
      <h2>순서에 대해</h2>
      <p>추천수 같은 인기 신호가 없기 때문에 목록은 인기순이 아닙니다. 기본은 분야순(신뢰성·검증 먼저)이고, 최신순으로 바꿀 수 있습니다.</p>
      <h2>주의</h2>
      <p>모든 정리는 초록만 보고 자동 생성되므로 틀릴 수 있습니다. 인용하거나 의사결정에 쓰기 전에 반드시 arXiv 원문을 확인하세요.</p>
      <p style="color:var(--faint);font-size:14px">분류 체계 버전 ${esc(META.taxonomy_version)} · 마지막 갱신 ${esc(META.generated_at.replace("T", " ").replace("Z", " UTC"))}</p>
    </div>`;
  }

  function pageSaved() {
    markNav("saved");
    setTitle("저장함");
    const items = Object.values(loadSaved()).sort((a, b) => (b.at || 0) - (a.at || 0));
    app.innerHTML = `<h1>저장함 <span class="muted" style="font-size:16px">${items.length}편</span></h1>
      <p class="lead">카드의 "저장"을 누른 논문이 모입니다. 이 브라우저에만 저장되고, 서버로 보내지 않습니다.</p>
      ${items.length ? `<div class="toolbar"><button type="button" class="btn" id="export">목록 내보내기 (Markdown)</button><button type="button" class="btn" id="clear">모두 비우기</button></div>` : ""}
      <div id="list"></div>`;
    mountList(document.getElementById("list"), items, { emptyText: "아직 저장한 논문이 없습니다." });
    const ex = document.getElementById("export");
    if (ex) ex.addEventListener("click", () => {
      const md = items.map((it) => `- [${it.h}](https://arxiv.org/abs/${arxivId(it)}) — ${it.o}`).join("\n");
      const a = document.createElement("a");
      a.href = URL.createObjectURL(new Blob([md + "\n"], { type: "text/markdown" }));
      a.download = "paper-lens-saved.md"; a.click();
    });
    const cl = document.getElementById("clear");
    if (cl) cl.addEventListener("click", () => {
      if (confirm("저장한 논문을 모두 지울까요?")) { storeSaved({}); pageSaved(); }
    });
  }

  function pageInsights() {
    markNav("insights");
    setTitle("시각화");
    if (!window.PaperLensViz) { app.innerHTML = `<p class="empty">시각화 스크립트를 불러오지 못했습니다.</p>`; return; }
    const api = { app, META, MINOR, MAJOR, getJSON, esc, fmtDate, qs, sparkline };
    document.addEventListener("themechange", () => window.PaperLensViz.render(api));
    return window.PaperLensViz.render(api);
  }

  const PAGES = { saved: pageSaved, home: pageFeed, day: pageFeed, category: pageCategory, paper: pagePaper, weekly: pageWeekly, search: pageSearch, about: pageAbout, insights: pageInsights };

  getJSON("data/meta.json").then((meta) => {
    indexMeta(meta);
    return (PAGES[PAGE] || pageFeed)();
  }).catch((err) => {
    console.error(err);
    app.innerHTML = `<div class="empty"><p>데이터를 불러오지 못했습니다.</p><button type="button" class="retry" onclick="location.reload()">다시 시도</button></div>`;
  });
})();

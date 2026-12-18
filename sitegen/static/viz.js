/* Paper Lens — 시각화 페이지 (insights.html). 외부 라이브러리 없이 SVG로 그린다.
 *
 * 1. 분야 마인드맵   대분류 → 중분류 → 키워드 (접고 펼치는 트리)
 * 2. 주제 흐름       대분류별 주간 비중 (작은 차트 여러 개) + 급상승 키워드
 * 3. 분야 교차       대분류×대분류, 신뢰성 중분류×다른 대분류 히트맵
 * 4. 키워드 연결망   같은 논문에 함께 나온 키워드
 *
 * 색 원칙: 대분류가 14개라 색으로 구분하지 않는다. 신뢰성·검증만 강조색, 나머지는 중립색.
 * 크기(양)는 파란 단색 계열, 연관도(기대보다 많음/적음)는 파랑↔빨강 + 회색 중간값.
 */
(() => {
  "use strict";

  // 라이트/다크 색. 다크는 같은 계열을 어두운 배경에 맞게 따로 고른 값 (자동 반전 아님).
  const BLUE = ["#cce3fd", "#b6d5f8", "#9dc8f7", "#84b9f3", "#6aabf1", "#519ced", "#338ced", "#257de0", "#2370cd", "#1b64be", "#1757ac", "#0f4a96", "#0e3d7e"];
  const THEMES = {
    light: {
      ACCENT: "#0f6e63", NEUTRAL: "#8d9099", INK: "#1c1d21", INK2: "#62656e", INK3: "#8d9099", GRID: "#e7e7e7", AXIS: "#c2c2c2",
      SURFACE: "#ffffff", EMPTY: "#f4f3ef", NA: "#eeede8", LINK1: "#d6d4cd", LINK2: "#dcdad3", LINK3: "#e6e5e0",
      ACCENT_LINE: "#9fcfc6", EDGE: "#b9b7b0", RAMP: BLUE, DIV_NEG: "#ec4647", DIV_POS: "#257de0", DIV_MID: "#efefef",
    },
    dark: {
      ACCENT: "#00b89a", NEUTRAL: "#6b6e77", INK: "#e9e9ec", INK2: "#a2a5ad", INK3: "#7d8089", GRID: "#303030", AXIS: "#474747",
      SURFACE: "#18191c", EMPTY: "#212327", NA: "#1d1f22", LINK1: "#3a3c42", LINK2: "#34363b", LINK3: "#2c2e33",
      ACCENT_LINE: "#1e6b5e", EDGE: "#5a5d64", RAMP: BLUE.slice().reverse(), DIV_NEG: "#eb6263", DIV_POS: "#338ced", DIV_MID: "#383838",
    },
  };
  let T = THEMES.light;
  const MIN_COVERAGE = 0.5;
  const SVGNS = "http://www.w3.org/2000/svg";

  let A; // app.js가 넘겨주는 공통 함수·데이터
  let tip;

  // ---------- 공통 ----------
  function hexToRgb(h) { const n = parseInt(h.slice(1), 16); return [n >> 16, (n >> 8) & 255, n & 255]; }
  function mix(a, b, t) {
    const x = hexToRgb(a), y = hexToRgb(b);
    return "#" + x.map((v, i) => Math.round(v + (y[i] - v) * t).toString(16).padStart(2, "0")).join("");
  }
  function seq(t) { // 0..1 → 파란 단색 계열
    const i = Math.max(0, Math.min(T.RAMP.length - 1, Math.round(t * (T.RAMP.length - 1))));
    return T.RAMP[i];
  }
  function diverging(v) { // -1..1 → 빨강 ↔ 회색 ↔ 파랑
    const t = Math.max(-1, Math.min(1, v));
    return t >= 0 ? mix(T.DIV_MID, T.DIV_POS, t) : mix(T.DIV_MID, T.DIV_NEG, -t);
  }
  function weekStart(w) {
    const [y, ww] = w.split("-W").map(Number);
    const jan4 = new Date(Date.UTC(y, 0, 4));
    const day = jan4.getUTCDay() || 7;
    const mon = new Date(jan4);
    mon.setUTCDate(jan4.getUTCDate() - day + 1 + (ww - 1) * 7);
    return mon;
  }
  const weekLabel = (w) => { const d = weekStart(w); return `${d.getUTCMonth() + 1}/${d.getUTCDate()}주`; };
  const pct = (v, d = 1) => `${(v * 100).toFixed(d)}%`;
  const majorName = (s) => (A.MAJOR[s] ? A.MAJOR[s].name : s);

  function showTip(html, ev) {
    tip.innerHTML = html;
    tip.hidden = false;
    const pad = 14, r = tip.getBoundingClientRect();
    let x = ev.clientX + pad, y = ev.clientY + pad;
    if (x + r.width > window.innerWidth - 8) x = ev.clientX - r.width - pad;
    if (y + r.height > window.innerHeight - 8) y = ev.clientY - r.height - pad;
    tip.style.left = `${x}px`; tip.style.top = `${y}px`;
  }
  function hideTip() { tip.hidden = true; }

  function el(tag, attrs = {}, parent) {
    const e = document.createElementNS(SVGNS, tag);
    for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
    if (parent) parent.appendChild(e);
    return e;
  }

  function tableHTML(head, rows) {
    return `<details class="tableview"><summary>표로 보기</summary><div class="tablewrap"><table class="rise">
      <thead><tr>${head.map((h, i) => `<th class="${i ? "num" : ""}">${A.esc(h)}</th>`).join("")}</tr></thead>
      <tbody>${rows.map((r) => `<tr>${r.map((c, i) => `<td class="${i ? "num" : ""}">${A.esc(c)}</td>`).join("")}</tr>`).join("")}</tbody>
    </table></div></details>`;
  }

  // ---------- 1. 분야 마인드맵 ----------
  function mindmap(root, V) {
    const open = new Set(["reliability"]);
    const openMinor = new Set();
    const maxN = Math.max(1, ...V.tree.map((m) => m.n));
    const rad = (n, base) => base + 9 * Math.sqrt(n / maxN);
    const COLS = [0, 150, 380, 600];
    const ROW = 24;

    function draw() {
      // 보이는 노드를 행으로 펼친다
      const rows = [];
      const links = [];
      for (const m of V.tree) {
        const mRow = { kind: "major", d: m, depth: 1, kids: [] };
        if (open.has(m.slug)) {
          for (const mn of m.minors) {
            const nRow = { kind: "minor", d: mn, major: m.slug, depth: 2, kids: [] };
            if (openMinor.has(mn.slug)) {
              for (const [k, c] of mn.kw) nRow.kids.push({ kind: "kw", d: { name: k, n: c }, major: m.slug, minor: mn.slug, depth: 3, kids: [] });
            }
            mRow.kids.push(nRow);
          }
        }
        rows.push(mRow);
      }
      // y 배치: 잎은 한 줄씩, 부모는 자식들의 가운데
      let y = 0;
      function place(node) {
        if (node.kids.length) {
          node.kids.forEach(place);
          node.y = (node.kids[0].y + node.kids[node.kids.length - 1].y) / 2;
        } else { node.y = y; y += ROW; }
      }
      rows.forEach(place);
      const height = Math.max(y, ROW) + 20;
      const rootNode = { kind: "root", y: (rows[0].y + rows[rows.length - 1].y) / 2 };

      root.innerHTML = "";
      const width = 860;
      const svg = el("svg", { viewBox: `0 0 ${width} ${height}`, width: "100%", role: "img", "aria-label": "분야 마인드맵" }, root);
      const g = el("g", { transform: "translate(14,14)" }, svg);
      const linkG = el("g", {}, g), nodeG = el("g", {}, g);

      function link(a, b, x1, x2, color) {
        const mx = (x1 + x2) / 2;
        el("path", { d: `M${x1},${a.y} C${mx},${a.y} ${mx},${b.y} ${x2},${b.y}`, fill: "none", stroke: color, "stroke-width": 1.4, opacity: 0.9 }, linkG);
      }
      function node(n, x, r, color, filled, label, sub, onClick, href) {
        const grp = el("g", { class: "mm-node", transform: `translate(${x},${n.y})` }, nodeG);
        const hit = el("circle", { r: Math.max(r + 6, 11), fill: "transparent" }, grp);
        el("circle", { r, fill: filled ? color : T.SURFACE, stroke: color, "stroke-width": 2 }, grp);
        const textG = href ? el("a", { href }, grp) : grp;
        const t = el("text", { x: r + 7, y: 4.5, "font-size": n.kind === "major" ? 14 : 13, "font-weight": n.kind === "major" ? 700 : n.kind === "minor" ? 600 : 400, fill: n.kind === "kw" ? T.INK2 : T.INK }, textG);
        t.textContent = label;
        if (sub) { const s = el("tspan", { fill: T.INK3, "font-size": 12, "font-weight": 400, dx: 6 }, t); s.textContent = sub; }
        if (onClick) { hit.style.cursor = "pointer"; grp.querySelector("circle:nth-child(2)").style.cursor = "pointer"; [hit, grp.querySelector("circle:nth-child(2)")].forEach((c) => c.addEventListener("click", onClick)); }
        return grp;
      }

      // 루트
      for (const m of rows) link(rootNode, m, COLS[0], COLS[1], m.d.slug === "reliability" ? T.ACCENT : T.LINK1);
      node(rootNode, COLS[0], 7, T.INK, true, "", "", null, null);
      for (const m of rows) {
        const c = m.d.slug === "reliability" ? T.ACCENT : T.INK2;
        for (const mn of m.kids) {
          link(m, mn, COLS[1], COLS[2], m.d.slug === "reliability" ? T.ACCENT_LINE : T.LINK2);
          for (const k of mn.kids) link(mn, k, COLS[2], COLS[3], T.LINK3);
        }
        const g1 = node(m, COLS[1], rad(m.d.n, 4), c, !open.has(m.d.slug), m.d.name, `${m.d.n.toLocaleString()}`,
          () => { open.has(m.d.slug) ? open.delete(m.d.slug) : open.add(m.d.slug); draw(); },
          `c.html?m=${m.d.slug}`);
        g1.addEventListener("mousemove", (ev) => showTip(`<b>${A.esc(m.d.name)}</b><br>${m.d.n.toLocaleString()}편 · 중분류 ${m.d.minors.length}개<br><span class="muted">원을 누르면 ${open.has(m.d.slug) ? "접기" : "펼치기"}</span>`, ev));
        g1.addEventListener("mouseleave", hideTip);
        for (const mn of m.kids) {
          const hasKw = mn.d.kw.length > 0;
          const g2 = node(mn, COLS[2], rad(mn.d.n, 3), c, hasKw && !openMinor.has(mn.d.slug), mn.d.name, `${mn.d.n.toLocaleString()}`,
            hasKw ? () => { openMinor.has(mn.d.slug) ? openMinor.delete(mn.d.slug) : openMinor.add(mn.d.slug); draw(); } : null,
            `c.html?${A.qs({ m: m.d.slug, s: mn.d.slug })}`);
          g2.addEventListener("mousemove", (ev) => showTip(`<b>${A.esc(mn.d.name)}</b><br>전체 ${mn.d.n.toLocaleString()}편 · 최근 4주 ${mn.d.recent.toLocaleString()}편${hasKw ? `<br>자주 나온 키워드: ${mn.d.kw.slice(0, 3).map((x) => A.esc(x[0])).join(", ")}<br><span class="muted">원을 누르면 키워드 ${openMinor.has(mn.d.slug) ? "접기" : "펼치기"}</span>` : ""}`, ev));
          g2.addEventListener("mouseleave", hideTip);
          for (const k of mn.kids) {
            const g3 = node(k, COLS[3], 3.5, T.EDGE, true, k.d.name, `${k.d.n}`, null,
              `c.html?${A.qs({ m: m.d.slug, s: mn.d.slug, k: k.d.name.toLowerCase() })}`);
            g3.addEventListener("mousemove", (ev) => showTip(`<b>${A.esc(k.d.name)}</b><br>${A.esc(mn.d.name)} 논문 중 ${k.d.n}편`, ev));
            g3.addEventListener("mouseleave", hideTip);
          }
        }
      }
    }
    draw();
  }

  // ---------- 2. 주제 흐름 ----------
  function eligibleWeeks(V) {
    // 처리율이 낮은 주(백필 진행 중)는 추이를 왜곡하므로 뺀다
    return V.weeks.map((w, i) => ({ w, i })).filter(({ w }) => (V.coverage[w] || 0) >= MIN_COVERAGE);
  }

  function smallMultiples(root, V) {
    const ew = eligibleWeeks(V);
    if (ew.length < 2) {
      root.innerHTML = `<p class="viz-note">아직 과거 데이터를 채우는 중이라 추이를 그릴 수 있는 주가 ${ew.length}주뿐입니다. 원본의 ${pct(MIN_COVERAGE, 0)} 이상이 처리된 주가 2주 이상 모이면 자동으로 나타납니다.</p>`;
      return;
    }
    const M = A.META;
    const W = 220, H = 74, PADL = 4, PADR = 4, PADT = 8, PADB = 16;
    const panels = M.majors.map((m) => {
      const counts = ew.map(({ i }) => M.week_major[m.slug][i] || 0);
      const totals = ew.map(({ i }) => M.week_total[i] || 0);
      const share = counts.map((c, j) => (totals[j] ? c / totals[j] : 0));
      return { m, counts, share };
    });
    root.innerHTML = `<div class="sm-grid">${panels.map((p, idx) => `
      <div class="sm" data-idx="${idx}">
        <div class="sm-head"><span class="sm-name ${p.m.slug === "reliability" ? "rel" : ""}">${A.esc(p.m.name)}</span>
          <span class="sm-val">${pct(p.share[p.share.length - 1])}</span></div>
        <div class="sm-plot"></div>
      </div>`).join("")}</div>`;
    root.querySelectorAll(".sm").forEach((box) => {
      const p = panels[+box.dataset.idx];
      const color = p.m.slug === "reliability" ? T.ACCENT : T.INK2;
      const top = Math.max(...p.share, 0.01), max = top * 1.25, min = 0; // 위쪽 여유: 최댓값 라벨이 선과 겹치지 않게
      const x = (j) => PADL + (j * (W - PADL - PADR)) / (ew.length - 1);
      const y = (v) => PADT + (1 - (v - min) / (max - min)) * (H - PADT - PADB);
      const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, width: "100%", role: "img", "aria-label": `${p.m.name} 주별 비중` }, box.querySelector(".sm-plot"));
      el("line", { x1: PADL, x2: W - PADR, y1: y(0), y2: y(0), stroke: T.AXIS, "stroke-width": 1 }, svg);
      el("line", { x1: PADL, x2: W - PADR, y1: y(top), y2: y(top), stroke: T.GRID, "stroke-width": 1 }, svg);
      const mt = el("text", { x: PADL, y: y(top) - 3, "font-size": 10, fill: T.INK3 }, svg); mt.textContent = `최고 ${pct(top, 0)}`;
      el("polyline", { points: p.share.map((v, j) => `${x(j)},${y(v)}`).join(" "), fill: "none", stroke: color, "stroke-width": 2, "stroke-linejoin": "round", "stroke-linecap": "round" }, svg);
      const lab0 = el("text", { x: PADL, y: H - 3, "font-size": 10, fill: T.INK3 }, svg); lab0.textContent = weekLabel(ew[0].w);
      const lab1 = el("text", { x: W - PADR, y: H - 3, "font-size": 10, fill: T.INK3, "text-anchor": "end" }, svg); lab1.textContent = weekLabel(ew[ew.length - 1].w);
      const cross = el("line", { y1: PADT, y2: H - PADB, stroke: T.AXIS, "stroke-width": 1, visibility: "hidden" }, svg);
      const dot = el("circle", { r: 4, fill: color, stroke: T.SURFACE, "stroke-width": 2, visibility: "hidden" }, svg);
      const hit = el("rect", { x: 0, y: 0, width: W, height: H, fill: "transparent" }, svg);
      hit.addEventListener("mousemove", (ev) => {
        const r = svg.getBoundingClientRect();
        const px = ((ev.clientX - r.left) / r.width) * W;
        const j = Math.max(0, Math.min(ew.length - 1, Math.round(((px - PADL) / (W - PADL - PADR)) * (ew.length - 1))));
        cross.setAttribute("x1", x(j)); cross.setAttribute("x2", x(j)); cross.setAttribute("visibility", "visible");
        dot.setAttribute("cx", x(j)); dot.setAttribute("cy", y(p.share[j])); dot.setAttribute("visibility", "visible");
        showTip(`<b>${A.esc(p.m.name)}</b> · ${weekLabel(ew[j].w)}<br>비중 ${pct(p.share[j])} · ${p.counts[j].toLocaleString()}편`, ev);
      });
      hit.addEventListener("mouseleave", () => { cross.setAttribute("visibility", "hidden"); dot.setAttribute("visibility", "hidden"); hideTip(); });
    });
    root.insertAdjacentHTML("beforeend", tableHTML(["대분류", ...ew.map((e) => weekLabel(e.w))],
      panels.map((p) => [p.m.name, ...p.share.map((v) => pct(v))])));
  }

  function risingKeywords(root, V) {
    const ew = eligibleWeeks(V);
    if (ew.length < 2) { root.innerHTML = ""; return; }
    const cur = ew[ew.length - 1], prev = ew[ew.length - 2];
    const tc = A.META.week_total[cur.i] || 1, tp = A.META.week_total[prev.i] || 1;
    const rows = Object.entries(V.kw_weeks).map(([k, arr]) => ({
      k, c: arr[cur.i], p: arr[prev.i], d: arr[cur.i] / tc - arr[prev.i] / tp,
      spark: ew.map(({ i }) => arr[i] / (A.META.week_total[i] || 1)),
    })).filter((r) => r.c >= 3).sort((a, b) => b.d - a.d).slice(0, 12);
    if (!rows.length) { root.innerHTML = ""; return; }
    root.innerHTML = `<h3 class="viz-sub">${weekLabel(cur.w)} 급상승 키워드 <span class="muted">(지난주 대비 비중 변화)</span></h3>
      <table class="rise"><thead><tr><th>키워드</th><th class="num">이번 주</th><th class="num">지난주</th><th class="num">비중 변화</th><th>추이</th></tr></thead>
      <tbody>${rows.map((r) => `<tr><td><a href="search.html?q=${encodeURIComponent(r.k)}">${A.esc(r.k)}</a></td><td class="num">${r.c}</td><td class="num">${r.p}</td>
        <td class="num">${r.d >= 0 ? "+" : ""}${(r.d * 100).toFixed(2)}%p</td><td>${A.sparkline(r.spark, T.INK2, 90, 22)}</td></tr>`).join("")}</tbody></table>`;
  }

  // ---------- 3. 분야 교차 히트맵 ----------
  function heatmap(root, { rowLabels, colLabels, value, color, tipFn, legend, cell = 34, rowW = 120, colH = 96 }) {
    const W = rowW + colLabels.length * cell + 84, H = colH + rowLabels.length * cell + 4;
    const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, width: "100%", style: `max-width:${W}px`, role: "img" }, root);
    colLabels.forEach((c, j) => {
      const t = el("text", { transform: `translate(${rowW + j * cell + cell / 2 + 4},${colH - 6}) rotate(-50)`, "font-size": 12, fill: T.INK2 }, svg);
      t.textContent = c;
    });
    rowLabels.forEach((r, i) => {
      const t = el("text", { x: rowW - 8, y: colH + i * cell + cell / 2 + 4, "text-anchor": "end", "font-size": 12.5, fill: T.INK }, svg);
      t.textContent = r;
      colLabels.forEach((_, j) => {
        const v = value(i, j);
        const rect = el("rect", { x: rowW + j * cell + 1, y: colH + i * cell + 1, width: cell - 2, height: cell - 2, rx: 4, fill: v === null ? T.EMPTY : color(v, i, j) }, svg);
        if (v === null) return;
        rect.addEventListener("mousemove", (ev) => { rect.setAttribute("stroke", T.INK); rect.setAttribute("stroke-width", 1.5); showTip(tipFn(i, j), ev); });
        rect.addEventListener("mouseleave", () => { rect.removeAttribute("stroke"); hideTip(); });
      });
    });
    if (legend) root.insertAdjacentHTML("beforeend", legend);
  }

  function crossViews(root, V) {
    const C = V.cooc_major, labels = C.labels.map(majorName), K = C.labels.length;
    let mode = "count";
    root.innerHTML = `<div class="viz-controls" role="tablist">
        <button class="chip on" data-mode="count">함께 나온 논문 수</button>
        <button class="chip" data-mode="lift">연관도 (우연 대비)</button></div>
      <div id="hm-major" class="hm"></div>
      <h3 class="viz-sub">신뢰성·검증은 어디에 적용되나 <span class="muted">(신뢰성 중분류 × 다른 대분류, 논문 수)</span></h3>
      <div id="hm-rel" class="hm"></div>`;
    const box = root.querySelector("#hm-major");
    const maxOff = Math.max(1, ...C.m.flatMap((row, i) => row.filter((_, j) => j !== i)));
    function lift(i, j) {
      const a = C.m[i][i], b = C.m[j][j];
      return a && b ? (C.m[i][j] * C.n) / (a * b) : 0;
    }
    function drawMajor() {
      box.innerHTML = "";
      heatmap(box, {
        rowLabels: labels, colLabels: labels,
        value: (i, j) => (i === j ? null : mode === "count" ? C.m[i][j] : (C.m[i][j] >= 5 ? lift(i, j) : -1)),
        color: (v) => (mode === "count" ? (v ? seq(Math.sqrt(v / maxOff)) : T.EMPTY) : v < 0 ? T.NA : diverging(Math.log2(v) / 2)),
        tipFn: (i, j) => `<b>${A.esc(labels[i])} × ${A.esc(labels[j])}</b><br>함께 붙은 논문 ${C.m[i][j].toLocaleString()}편` +
          (C.m[i][j] >= 5 ? `<br>연관도 ${lift(i, j).toFixed(2)}배 <span class="muted">(1보다 크면 우연보다 자주 함께)</span>` : `<br><span class="muted">표본이 적어 연관도 생략</span>`),
        legend: mode === "count"
          ? `<div class="legend"><span>적음</span><span class="ramp" style="background:linear-gradient(90deg,${T.RAMP[0]},${T.RAMP[6]},${T.RAMP[12]})"></span><span>많음</span><span class="muted">· 칸에 올리면 숫자가 보입니다</span></div>`
          : `<div class="legend"><span>우연보다 드묾 (¼배)</span><span class="ramp" style="background:linear-gradient(90deg,${T.DIV_NEG},${T.DIV_MID},${T.DIV_POS})"></span><span>우연보다 잦음 (4배)</span><span class="muted">· 회색 칸은 표본 5편 미만</span></div>`,
      });
    }
    root.querySelectorAll("[data-mode]").forEach((b) => b.addEventListener("click", () => {
      mode = b.dataset.mode;
      root.querySelectorAll("[data-mode]").forEach((x) => x.classList.toggle("on", x === b));
      drawMajor();
    }));
    drawMajor();
    box.insertAdjacentHTML("afterend", tableHTML(["대분류", ...labels], labels.map((l, i) => [l, ...C.m[i].map((v, j) => (i === j ? `(${v})` : v))])));

    // 좁은 화면: 히트맵 대신 먼저 보여줄 상위 쌍 목록 (히트맵은 아래에서 가로로 스크롤)
    const pairs = [];
    for (let i = 0; i < K; i++) for (let j = i + 1; j < K; j++) if (C.m[i][j]) pairs.push([labels[i], labels[j], C.m[i][j]]);
    pairs.sort((a, b) => b[2] - a[2]);
    const maxP = pairs.length ? pairs[0][2] : 1;
    root.insertAdjacentHTML("afterbegin", `<div class="mobile-only"><h3 class="viz-sub" style="margin-top:0">가장 자주 함께 나온 분야</h3>
      <ol class="rank">${pairs.slice(0, 10).map(([a, b, n]) => `<li><span>${A.esc(a)} × ${A.esc(b)}</span><span class="rank-bar"><span style="width:${(100 * n / maxP).toFixed(0)}%"></span></span><b>${n}</b></li>`).join("")}</ol>
      <p class="muted" style="font-size:12.5px">전체 히트맵은 아래에서 옆으로 밀어 볼 수 있습니다.</p></div>`);

    const R = V.cooc_rel;
    const rl = R.rows.map((s) => (A.MINOR[s] ? A.MINOR[s].name : s)), cl = R.cols.map(majorName);
    const maxR = Math.max(1, ...R.m.flat());
    heatmap(root.querySelector("#hm-rel"), {
      rowLabels: rl, colLabels: cl, value: (i, j) => R.m[i][j], rowW: 150,
      color: (v) => (v ? seq(Math.sqrt(v / maxR)) : T.EMPTY),
      tipFn: (i, j) => `<b>${A.esc(rl[i])} × ${A.esc(cl[j])}</b><br>${R.m[i][j].toLocaleString()}편`,
      legend: `<div class="legend"><span>적음</span><span class="ramp" style="background:linear-gradient(90deg,${T.RAMP[0]},${T.RAMP[6]},${T.RAMP[12]})"></span><span>많음</span></div>`,
    });
    root.querySelector("#hm-rel").insertAdjacentHTML("afterend", tableHTML(["신뢰성 중분류", ...cl], rl.map((l, i) => [l, ...R.m[i]])));
  }

  // ---------- 4. 키워드 연결망 ----------
  function layout(nodes, edges, W, H) {
    // 간단한 힘 기반 배치 (노드 60개 이하라 브라우저에서 바로 계산)
    const n = nodes.length, idx = new Map(nodes.map((d, i) => [d.id, i]));
    const P = nodes.map((_, i) => { const a = (i / n) * Math.PI * 2 * 3.7; const r = 40 + (i / n) * Math.min(W, H) * 0.4; return [W / 2 + r * Math.cos(a), H / 2 + r * Math.sin(a)]; });
    const E = edges.map(([a, b, w]) => [idx.get(a), idx.get(b), w]).filter((e) => e[0] !== undefined && e[1] !== undefined);
    const maxW = Math.max(1, ...E.map((e) => e[2]));
    const radius = nodes.map((d) => d.r);
    for (let it = 0; it < 420; it++) {
      const F = P.map(() => [0, 0]);
      const cool = 1 - it / 420;
      for (let i = 0; i < n; i++) for (let j = i + 1; j < n; j++) {
        let dx = P[i][0] - P[j][0], dy = P[i][1] - P[j][1];
        let d2 = dx * dx + dy * dy || 0.01, d = Math.sqrt(d2);
        const minD = radius[i] + radius[j] + 18;
        let f = 2600 / d2 + (d < minD ? (minD - d) * 0.6 : 0);
        F[i][0] += (dx / d) * f; F[i][1] += (dy / d) * f; F[j][0] -= (dx / d) * f; F[j][1] -= (dy / d) * f;
      }
      for (const [a, b, w] of E) {
        const dx = P[b][0] - P[a][0], dy = P[b][1] - P[a][1], d = Math.sqrt(dx * dx + dy * dy) || 0.01;
        const f = (d - 90) * 0.02 * (0.4 + w / maxW);
        F[a][0] += (dx / d) * f; F[a][1] += (dy / d) * f; F[b][0] -= (dx / d) * f; F[b][1] -= (dy / d) * f;
      }
      for (let i = 0; i < n; i++) {
        F[i][0] += (W / 2 - P[i][0]) * 0.012; F[i][1] += (H / 2 - P[i][1]) * 0.016;
        const m = Math.hypot(F[i][0], F[i][1]), cap = 18 * cool + 0.5;
        const s = m > cap ? cap / m : 1;
        P[i][0] = Math.max(radius[i] + 4, Math.min(W - radius[i] - 4, P[i][0] + F[i][0] * s));
        P[i][1] = Math.max(radius[i] + 4, Math.min(H - radius[i] - 4, P[i][1] + F[i][1] * s));
      }
    }
    return { P, E, maxW };
  }

  function network(root, V) {
    const keys = Object.keys(V.networks);
    root.innerHTML = `<div class="viz-controls"><label>분야 <select id="net-pick">${keys.map((k) => `<option value="${k}">${k === "all" ? "전체" : A.esc(majorName(k))}</option>`).join("")}</select></label>
      <span class="muted">원 크기 = 키워드가 나온 논문 수 · 선 굵기 = 같은 논문에 함께 나온 횟수 · 누르면 검색</span></div>
      <div id="net-svg" class="net"></div>
      <div class="legend"><span class="sw" style="background:${T.ACCENT}"></span><span>주로 신뢰성·검증 논문에 나온 키워드</span>
        <span class="sw" style="background:${T.NEUTRAL};margin-left:12px"></span><span>그 외</span></div>`;
    const box = root.querySelector("#net-svg");
    function draw(key) {
      const net = V.networks[key];
      box.innerHTML = "";
      if (!net || net.nodes.length < 3) { box.innerHTML = `<p class="viz-note">키워드가 충분히 모이지 않았습니다.</p>`; return; }
      const W = 900, H = 560;
      // 연결선이 하나도 없는 키워드는 빼서 덜 산만하게
      const linked = new Set(net.edges.flatMap((e) => [e[0], e[1]]));
      const kept = net.nodes.filter((d) => linked.has(d.id));
      if (kept.length < 3) { box.innerHTML = `<p class="viz-note">함께 나온 키워드 쌍이 아직 적습니다. 데이터가 더 쌓이면 연결망이 그려집니다.</p>`; return; }
      const topEdges = net.edges.slice().sort((a, b) => b[2] - a[2]).slice(0, 10);
      box.insertAdjacentHTML("beforeend", `<div class="mobile-only"><h3 class="viz-sub" style="margin-top:0">가장 자주 함께 나온 키워드</h3>
        <ol class="rank">${topEdges.map(([a, b, w]) => `<li><span>${A.esc(a)} + ${A.esc(b)}</span><b>${w}</b></li>`).join("")}</ol></div>`);
      const maxN = Math.max(...kept.map((d) => d.n));
      const nodes = kept.map((d) => ({ ...d, r: 4 + 14 * Math.sqrt(d.n / maxN) }));
      const { P, E, maxW } = layout(nodes, net.edges, W, H);
      const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, width: "100%", role: "img", "aria-label": "키워드 연결망" }, box);
      const eg = el("g", {}, svg), ng = el("g", {}, svg), lg = el("g", {}, svg);
      const lines = E.map(([a, b, w]) => el("line", { x1: P[a][0], y1: P[a][1], x2: P[b][0], y2: P[b][1], stroke: T.EDGE, "stroke-width": 0.6 + 2.6 * (w / maxW), opacity: 0.45 }, eg));
      const nb = nodes.map(() => new Set());
      E.forEach(([a, b], k) => { nb[a].add(b); nb[b].add(a); });
      const showLabel = new Set(nodes.map((d, i) => [d.n, i]).sort((a, b) => b[0] - a[0]).slice(0, 16).map((x) => x[1]));
      const circles = [], labels = [];
      nodes.forEach((d, i) => {
        const col = d.major === "reliability" ? T.ACCENT : T.NEUTRAL;
        const c = el("circle", { cx: P[i][0], cy: P[i][1], r: d.r, fill: col, stroke: T.SURFACE, "stroke-width": 2, style: "cursor:pointer" }, ng);
        circles.push(c);
        const t = el("text", { x: P[i][0], y: P[i][1] - d.r - 4, "text-anchor": "middle", "font-size": 12, fill: T.INK, "paint-order": "stroke", stroke: T.SURFACE, "stroke-width": 3, visibility: showLabel.has(i) ? "visible" : "hidden" }, lg);
        t.textContent = d.id;
        labels.push(t);
        c.addEventListener("mousemove", (ev) => {
          circles.forEach((cc, j) => cc.setAttribute("opacity", j === i || nb[i].has(j) ? 1 : 0.18));
          labels.forEach((tt, j) => tt.setAttribute("visibility", j === i || nb[i].has(j) ? "visible" : "hidden"));
          lines.forEach((ln, k) => ln.setAttribute("opacity", E[k][0] === i || E[k][1] === i ? 0.9 : 0.06));
          const top = [...nb[i]].map((j) => [nodes[j].id, E.find((e) => (e[0] === i && e[1] === j) || (e[1] === i && e[0] === j))[2]]).sort((a, b) => b[1] - a[1]).slice(0, 5);
          showTip(`<b>${A.esc(d.id)}</b> · ${d.n}편<br>주로 ${A.esc(majorName(d.major))}${top.length ? `<br>함께 자주: ${top.map(([k, w]) => `${A.esc(k)}(${w})`).join(", ")}` : ""}`, ev);
        });
        c.addEventListener("mouseleave", () => {
          circles.forEach((cc) => cc.setAttribute("opacity", 1));
          labels.forEach((tt, j) => tt.setAttribute("visibility", showLabel.has(j) ? "visible" : "hidden"));
          lines.forEach((ln) => ln.setAttribute("opacity", 0.45));
          hideTip();
        });
        c.addEventListener("click", () => { location.href = `search.html?q=${encodeURIComponent(d.id)}`; });
      });
    }
    root.querySelector("#net-pick").addEventListener("change", (e) => draw(e.target.value));
    draw("all");
  }

  // ---------- 페이지 ----------
  async function render(api) {
    A = api;
    T = THEMES[document.documentElement.dataset.theme === "dark" ? "dark" : "light"];
    if (!tip) {
      tip = document.createElement("div");
      tip.className = "viz-tip"; tip.hidden = true;
      document.body.appendChild(tip);
    }
    const V = await A.getJSON("data/viz.json");
    const covered = Object.values(V.coverage).filter((c) => c >= MIN_COVERAGE).length;
    A.app.innerHTML = `
      <h1>시각화</h1>
      <p class="lead">정리된 논문 ${A.META.total.toLocaleString()}편을 분야·키워드·시간 축으로 봅니다.
        ${covered < V.weeks.length ? `<br><span class="muted">과거 데이터를 채우는 중입니다 (${V.weeks.length}주 중 ${covered}주 처리 완료). 처리율이 낮은 주는 추이에서 제외합니다.</span>` : ""}</p>
      <section class="viz-sec"><h2>분야 마인드맵</h2>
        <p class="viz-desc">대분류 → 중분류 → 자주 나온 키워드. 원을 누르면 펼치고 접습니다. 이름을 누르면 해당 논문 목록으로 갑니다.</p>
        <div id="v-mind" class="viz-box"></div></section>
      <section class="viz-sec"><h2>주제 흐름</h2>
        <p class="viz-desc">대분류별로 그 주 전체 논문 중 차지한 비중입니다. 분야마다 세로 눈금이 다르니 모양(오르내림)을 보세요.</p>
        <div id="v-trend" class="viz-box"></div><div id="v-rising"></div></section>
      <section class="viz-sec"><h2>분야 교차</h2>
        <p class="viz-desc">한 논문에 여러 분야가 함께 붙은 경우를 셉니다. 어떤 분야끼리 같이 연구되는지 보여줍니다.</p>
        <div id="v-cross" class="viz-box"></div></section>
      <section class="viz-sec"><h2>키워드 연결망</h2>
        <p class="viz-desc">같은 논문에 함께 나온 키워드를 선으로 이었습니다. 원에 마우스를 올리면 연결된 키워드만 강조됩니다.</p>
        <div id="v-net" class="viz-box"></div></section>`;
    mindmap(document.getElementById("v-mind"), V);
    smallMultiples(document.getElementById("v-trend"), V);
    risingKeywords(document.getElementById("v-rising"), V);
    crossViews(document.getElementById("v-cross"), V);
    network(document.getElementById("v-net"), V);
  }

  window.PaperLensViz = { render };
})();

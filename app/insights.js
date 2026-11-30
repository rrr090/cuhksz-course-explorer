// Insights: the whole SIS catalogue at once. Prerequisite map, assessment and workload, topic overlap.
// The numbers come from /api/insights (computed on the server from the SIS snapshot); the map is laid out here.
// app.js passes in its helpers (initInsights) and calls render() for #/insights/<tab>/<arg>.

// The server's assessment groups folded into five series plus Other. Fixed order = fixed colours
// (validated for colour-blind separation on the dark panel, see insights.css).
const MIX = [
  { key: "final", label: "Final exam", parts: ["final"] },
  { key: "tests", label: "Midterm & tests", parts: ["midterm", "tests"] },
  { key: "project", label: "Projects & writing", parts: ["project"] },
  { key: "homework", label: "Homework & labs", parts: ["homework"] },
  { key: "class", label: "In class", parts: ["presentation", "participation"] },
  { key: "other", label: "Other", parts: ["other"] },
];
const SVG_NS = "http://www.w3.org/2000/svg";
const COL_W = 196, NODE_W = 156, NODE_H = 44, ROW = 56, TOP = 34, PER_COL = 12, MAX_UP = 7;

export function initInsights(env) {
  const { h, tr, api, CATALOG, CAT, planCodes, store } = env;
  let DATA = null, loading = null, token = 0;
  const load = () => (loading ??= api("/api/insights").then((d) => (DATA = d)).catch((e) => { loading = null; throw e; }));

  const UNLOCKS = {};
  for (const c of CATALOG.courses) for (const g of c.prereq || []) for (const x of g) (UNLOCKS[x] ??= []).includes(c.code) || UNLOCKS[x].push(c.code);
  const fact = (code) => DATA?.courses?.[code] || {};
  const reach = (code) => fact(code).reach || 0;
  const pct = (v) => `${Math.round(v)}%`;
  const plural = (n, one, many) => tr(n === 1 ? one : many, { n });
  const short = (t, n = 24) => (!t ? "" : t.length > n ? `${t.slice(0, n - 1)}…` : t);
  const courseHref = (code) => `#/course/${encodeURIComponent(code)}`;
  const mapHref = (code) => `#/insights/map/${encodeURIComponent(code)}`;
  const codeLink = (code, href = courseHref(code)) => h("a", { class: "ins-code", href }, code);

  function fold(mix = {}) {
    return MIX.map((m) => ({ ...m, v: m.parts.reduce((s, p) => s + (mix[p] || 0), 0) }));
  }
  function mixBar(mix, { label = "", big = false } = {}) {
    const parts = fold(mix).filter((p) => p.v > 0.5);
    return h("div", { class: `ins-mix${big ? " big" : ""}`, role: "img",
      "aria-label": `${label ? `${label}: ` : ""}${parts.map((p) => `${tr(p.label)} ${pct(p.v)}`).join(", ")}` },
      parts.map((p) => h("i", { class: `m-${p.key}`, style: `flex-grow:${p.v}`, title: `${tr(p.label)} ${pct(p.v)}` })));
  }
  const legend = () => h("div", { class: "ins-legend" }, MIX.map((m) => h("span", {}, h("i", { class: `m-${m.key}` }), tr(m.label))));

  // ---------------------------------------------------------------- page shell

  const TABS = [["map", "Prerequisite map"], ["workload", "Assessment & workload"], ["overlaps", "Topic overlap"]];

  function render(root, arg = "") {
    const [tabRaw, ...rest] = arg.split("/");
    const tab = TABS.some(([id]) => id === tabRaw) ? tabRaw : "map";
    const sub = decodeURIComponent(rest.join("/"));
    const my = ++token;
    root.replaceChildren(
      h("header", { class: "page-head with-seg" },
        h("div", {}, h("h1", {}, tr("Insights")),
          h("p", { class: "muted" }, tr("The whole SIS catalogue at once: what unlocks what, how courses are assessed, and which ones teach the same thing."))),
        h("nav", { class: "seg page-seg", "aria-label": tr("Insights") },
          TABS.map(([id, label]) => h("a", { href: `#/insights/${id}`, "aria-current": id === tab ? "page" : null }, tr(label))))),
      h("div", { class: "ins-body" }, h("div", { class: "boot inline" }, h("span", { class: "spinner" }), h("span", {}, tr("Loading…")))));
    load().then(() => {
      if (my !== token) return;
      const body = root.querySelector(".ins-body");
      body.replaceChildren(...(tab === "map" ? mapTab(sub) : tab === "workload" ? workloadTab() : overlapTab()));
    }).catch(() => {
      if (my === token) root.querySelector(".ins-body").replaceChildren(h("p", { class: "muted" }, tr("Could not load the course data.")));
    });
  }

  // ---------------------------------------------------------------- prerequisite map

  function pickOption(group, have) {
    const real = group.filter((x) => CAT[x]);
    const own = group.find((x) => have.has(x));
    if (own) return own;
    if (!real.length) return group[0];
    return real.reduce((best, x) => ((fact(x).depth || 0) < (fact(best).depth || 0) ? x : best), real[0]);
  }

  function buildGraph(focus, { pg = false } = {}) {
    const have = planCodes();
    const nodes = new Map([[focus, { code: focus, col: 0, kind: "focus" }]]);
    const edges = [];
    const level = { [focus]: 0 };
    const up = (code, lv) => {
      if (lv > MAX_UP) return;
      for (const g of CAT[code]?.prereq || []) {
        const p = pickOption(g, have);
        const n = nodes.get(p) || { code: p, col: 0, kind: "need", alts: [] };
        n.alts = [...new Set([...(n.alts || []), ...g.filter((x) => x !== p)])];
        nodes.set(p, n);
        if (!edges.some((e) => e.from === p && e.to === code)) edges.push({ from: p, to: code });
        if ((level[p] ?? -1) < lv) { level[p] = lv; n.col = -lv; up(p, lv + 1); }
      }
    };
    up(focus, 1);
    const keep = (c) => pg || CAT[c]?.career === "Undergraduate";
    const byReach = (a, b) => reach(b) - reach(a) || a.localeCompare(b);
    const first = (UNLOCKS[focus] || []).filter(keep).filter((c) => !nodes.has(c)).sort(byReach);
    const shown1 = first.slice(0, PER_COL);
    for (const c of shown1) { nodes.set(c, { code: c, col: 1, kind: "unlock" }); edges.push({ from: focus, to: c }); }
    if (first.length > PER_COL) nodes.set("+1", { code: "+1", col: 1, kind: "more", more: first.length - PER_COL });
    const second = new Map();
    for (const a of shown1) for (const b of UNLOCKS[a] || []) if (keep(b) && !nodes.has(b)) (second.get(b) || second.set(b, []).get(b)).push(a);
    const s2 = [...second.keys()].sort(byReach);
    for (const b of s2.slice(0, PER_COL)) { nodes.set(b, { code: b, col: 2, kind: "unlock" }); for (const a of second.get(b)) edges.push({ from: a, to: b }); }
    if (s2.length > PER_COL) nodes.set("+2", { code: "+2", col: 2, kind: "more", more: s2.length - PER_COL });

    const cols = {};
    for (const n of nodes.values()) (cols[n.col] ??= []).push(n);
    const order = (a, b) => (a.kind === "more") - (b.kind === "more") || (a.kind === "unlock" ? byReach(a.code, b.code) : a.code.localeCompare(b.code));
    const keys = Object.keys(cols).map(Number).sort((a, b) => a - b);
    const tallest = Math.max(...keys.map((k) => cols[k].length));
    keys.forEach((k, i) => {
      cols[k].sort(order);
      const offset = ((tallest - cols[k].length) * ROW) / 2;
      cols[k].forEach((n, j) => { n.x = i * COL_W + 8; n.y = TOP + offset + j * ROW; n.have = have.has(n.code); n.missing = n.kind !== "more" && !CAT[n.code]; });
    });
    return { nodes, edges, keys, width: keys.length * COL_W, height: TOP + tallest * ROW + 4 };
  }

  const svg = (tag, attrs = {}, ...kids) => {
    const el = document.createElementNS(SVG_NS, tag);
    for (const [k, v] of Object.entries(attrs)) if (v != null && v !== false) el.setAttribute(k, v);
    for (const kid of kids.flat()) if (kid != null && kid !== false) el.append(kid instanceof Node ? kid : document.createTextNode(String(kid)));
    return el;
  };

  function colLabel(col) {
    if (col === 0) return tr("This course");
    if (col === 1) return tr("Opens");
    if (col === 2) return tr("Then opens");
    return col === -1 ? tr("Needed first") : tr("{n} steps before", { n: -col });
  }

  function drawGraph(g, focus) {
    const root = svg("svg", { class: "ins-graph", width: g.width, height: g.height, viewBox: `0 0 ${g.width} ${g.height}`, role: "img",
      "aria-label": tr("Prerequisite map of {code}", { code: focus }) });
    g.keys.forEach((k, i) => root.append(svg("text", { class: "ins-col", x: i * COL_W + 8, y: 14 }, colLabel(k))));
    for (const e of g.edges) {
      const a = g.nodes.get(e.from), b = g.nodes.get(e.to);
      if (!a || !b) continue;
      const x1 = a.x + NODE_W, y1 = a.y + NODE_H / 2, x2 = b.x, y2 = b.y + NODE_H / 2, dx = Math.max(30, (x2 - x1) / 2);
      root.append(svg("path", { class: `ins-edge${e.to === focus || e.from === focus ? " near" : ""}`, d: `M${x1},${y1} C${x1 + dx},${y1} ${x2 - dx},${y2} ${x2},${y2}` }));
    }
    for (const n of g.nodes.values()) {
      const cls = ["ins-node", n.kind, n.have && "have", n.missing && "missing"].filter(Boolean).join(" ");
      if (n.kind === "more") {
        root.append(svg("g", { class: cls }, svg("rect", { x: n.x, y: n.y, width: NODE_W, height: NODE_H, rx: 8 }),
          svg("text", { class: "t2", x: n.x + 12, y: n.y + 27 }, tr("+{n} more", { n: n.more }))));
        continue;
      }
      const title = CAT[n.code]?.title || tr("Not in the SIS catalogue");
      const tip = [`${n.code} ${title}`, n.alts?.length ? `${tr("or")} ${n.alts.join(", ")}` : "",
        reach(n.code) ? plural(reach(n.code), "Leads to 1 course", "Leads to {n} courses") : "", n.have ? tr("In your plan") : ""].filter(Boolean).join("\n");
      const a = svg("a", { href: n.missing ? null : mapHref(n.code), class: cls, "aria-label": tip },
        svg("title", {}, tip),
        svg("rect", { x: n.x, y: n.y, width: NODE_W, height: NODE_H, rx: 8 }),
        svg("text", { class: "t1", x: n.x + 12, y: n.y + 18 }, n.code + (n.alts?.length ? `  ${tr("+{n} alt.", { n: n.alts.length })}` : "")),
        svg("text", { class: "t2", x: n.x + 12, y: n.y + 34 }, short(title)));
      root.append(a);
    }
    return root;
  }

  function mapTab(arg) {
    const wanted = (arg || "").toUpperCase();
    const focus = CAT[wanted] ? wanted : CAT[store.get("cx-map-focus", "")] ? store.get("cx-map-focus", "") : (DATA.gateways[0]?.code || CATALOG.courses[0].code);
    store.set("cx-map-focus", focus);
    const pg = store.get("cx-map-pg", false);
    const list = h("datalist", { id: "ins-codes" }, CATALOG.courses.map((c) => h("option", { value: `${c.code} ${c.title}` })));
    const input = h("input", { type: "search", class: "ins-pick", list: "ins-codes", placeholder: tr("Course code or title, e.g. AIE3007"),
      "aria-label": tr("Show the map of a course"), value: "" });
    const go = () => {
      const v = input.value.trim();
      const code = (v.split(/\s+/)[0] || "").toUpperCase();
      const hit = CAT[code] ? code : CATALOG.courses.find((c) => c.title.toLowerCase().includes(v.toLowerCase()))?.code;
      if (hit) location.hash = mapHref(hit);
    };
    input.addEventListener("change", go);
    input.addEventListener("keydown", (e) => { if (e.key === "Enter") go(); });
    const pgBox = h("input", { type: "checkbox", checked: pg || null, onchange: (e) => { store.set("cx-map-pg", e.target.checked); env.refresh(); } });

    const g = buildGraph(focus, { pg });
    const c = CAT[focus], f = fact(focus);
    const groups = (c.prereq || []).map((grp) => grp.length > 1 ? `(${grp.join(` ${tr("or")} `)})` : grp[0]);
    const info = h("div", { class: "panel ins-info" },
      h("div", { class: "ins-info-head" }, h("span", { class: "ins-code big" }, focus), h("b", {}, c.title),
        h("a", { class: "ins-btn", href: courseHref(focus) }, tr("Open course page"))),
      h("p", { class: "muted" }, [
        f.unlocks ? plural(f.unlocks, "Directly required by 1 course", "Directly required by {n} courses") : tr("No course requires it"),
        f.reach ? plural(f.reach, "leads to 1 course in total", "leads to {n} courses in total") : null,
        f.depth ? plural(f.depth, "1 step of prerequisites before it", "{n} steps of prerequisites before it") : tr("No prerequisites"),
      ].filter(Boolean).join(" · ")),
      groups.length ? h("p", {}, h("span", { class: "muted" }, `${tr("SIS requires")}: `), groups.join(` ${tr("and")} `)) : null);

    const scroller = h("div", { class: "ins-scroll" }, drawGraph(g, focus));
    return [
      h("div", { class: "filter-row ins-tools" }, h("div", { class: "search-box ins-search" }, input), list,
        h("label", { class: "toggle" }, pgBox, h("span", {}, tr("Include postgraduate")))),
      info,
      h("div", { class: "panel ins-map" }, scroller,
        h("div", { class: "ins-key muted small" },
          h("span", { class: "k focus" }, tr("This course")), h("span", { class: "k have" }, tr("In your plan")),
          h("span", { class: "k missing" }, tr("Not in the SIS catalogue")),
          h("span", {}, tr("Where SIS accepts several courses, the map follows the shortest route and lists the others on hover.")))),
      h("div", { class: "ins-cols" }, gatewaysPanel(), chainsPanel(), missingPanel()),
    ];
  }

  function gatewaysPanel() {
    const rows = DATA.gateways.slice(0, 15);
    const max = Math.max(...rows.map((r) => r.reach), 1);
    return h("section", { class: "panel" },
      h("div", { class: "panel-head" }, h("h2", {}, tr("Gateway courses"))),
      h("p", { class: "muted small" }, tr("Undergraduate courses that lead to the most other courses, counting every later step.")),
      h("ol", { class: "ins-bars" }, rows.map((r) => h("li", {},
        h("a", { class: "ins-code", href: mapHref(r.code) }, r.code),
        h("span", { class: "ins-bar-track", title: tr("Leads to {n} courses; {d} need it directly", { n: r.reach, d: r.unlocks }) },
          h("i", { style: `width:${(100 * r.reach) / max}%` })),
        h("b", {}, r.reach)))));
  }

  function chainsPanel() {
    return h("section", { class: "panel" },
      h("div", { class: "panel-head" }, h("h2", {}, tr("Longest prerequisite chains"))),
      h("p", { class: "muted small" }, tr("The shortest way to reach these courses still takes this many steps.")),
      h("ul", { class: "ins-chains" }, DATA.chains.slice(0, 8).map((ch) => h("li", {},
        h("b", { class: "ins-depth" }, ch.depth),
        h("span", { class: "chips" }, ch.path.flatMap((code, i) => [i ? h("span", { class: "muted" }, "→") : null, h("a", { class: "chip link ins-code", href: mapHref(code) }, code)]))))));
  }

  function missingPanel() {
    const rows = DATA.missing.slice(0, 10);
    return h("section", { class: "panel" },
      h("div", { class: "panel-head" }, h("h2", {}, tr("Codes SIS asks for but does not list"))),
      h("p", { class: "muted small" }, tr("These codes appear in enrollment requirements but have no catalogue entry, so no student can take them. They may have been renamed.")),
      rows.length ? h("ul", { class: "ins-missing" }, rows.map((m) => h("li", {},
        h("span", { class: "ins-code bad" }, m.code),
        h("span", {}, plural(m.needed_by.length, "required by 1 course", "required by {n} courses"), " ",
          h("span", { class: "chips inline" }, m.needed_by.slice(0, 4).map((c) => h("a", { class: "chip link ins-code", href: mapHref(c) }, c)),
            m.needed_by.length > 4 ? h("span", { class: "muted" }, "…") : null)))))
        : h("p", { class: "muted" }, tr("None.")));
  }

  // ---------------------------------------------------------------- assessment and workload

  const wl = store.get("cx-workload", {});
  let wlShown = 80;

  function workloadTab() {
    const rows = Object.entries(DATA.courses).filter(([code, f]) => f.mix && CAT[code]).map(([code, f]) => ({ code, f, c: CAT[code] }));
    const schools = [...new Set(rows.map((r) => r.c.school))].sort();
    const langs = [...new Set(rows.map((r) => r.f.language).filter(Boolean))].sort();
    const sel = (id, label, opts, value) => h("label", { class: "field-row" }, h("span", {}, label),
      h("select", { id, "aria-label": label }, opts.map(([v, t]) => h("option", { value: v, selected: v === value || null }, t))));
    const tools = h("div", { class: "ins-filters" },
      h("div", { class: "search-box" }, h("input", { id: "wl-q", type: "search", placeholder: tr("Filter by code or title"), value: wl.q || "", "aria-label": tr("Filter by code or title") })),
      sel("wl-school", tr("School"), [["", tr("All schools")], ...schools.map((s) => [s, s])], wl.school || ""),
      sel("wl-level", tr("Level"), [["", tr("Any level")], ...["1000", "2000", "3000", "4000"].map((l) => [l, tr("{n}-level", { n: l })])], wl.level || ""),
      sel("wl-lang", tr("Language"), [["", tr("Any language")], ...langs.map((l) => [l, l])], wl.lang || ""),
      sel("wl-sort", tr("Sort by"), [["final", tr("Final exam, lowest first")], ["exams", tr("All exams, lowest first")], ["project", tr("Projects, highest first")],
        ["contact", tr("Contact hours, lowest first")], ["code", tr("Code")]], wl.sort || "final"),
      ...[["wl-nofinal", "No final exam"], ["wl-lowexam", "Exams 30% or less"], ["wl-project", "Projects 40% or more"]].map(([id, t]) =>
        h("label", { class: "toggle" }, h("input", { type: "checkbox", id, checked: wl[id] || null }), h("span", {}, tr(t)))));
    const count = h("span", { class: "muted" });
    const table = h("table", { class: "ins-table" },
      h("thead", {}, h("tr", {}, [tr("Course"), tr("Assessment"), tr("Final"), tr("All exams"), tr("Projects"), tr("Contact h/wk"), tr("Language")]
        .map((t, i) => h("th", { class: i > 1 && i < 6 ? "num" : null }, t)))),
      h("tbody"));
    const more = h("button", { class: "ghost wide-btn", type: "button", hidden: true }, tr("Show more"));

    const update = () => {
      const q = tools.querySelector("#wl-q").value.trim().toLowerCase();
      const st = { q, school: tools.querySelector("#wl-school").value, level: tools.querySelector("#wl-level").value,
        lang: tools.querySelector("#wl-lang").value, sort: tools.querySelector("#wl-sort").value };
      for (const id of ["wl-nofinal", "wl-lowexam", "wl-project"]) st[id] = tools.querySelector(`#${id}`).checked;
      Object.assign(wl, st);
      store.set("cx-workload", wl);
      const out = rows.filter(({ code, f, c }) => (!q || code.toLowerCase().includes(q) || c.title.toLowerCase().includes(q))
        && (!st.school || c.school === st.school) && (!st.level || String(c.level) === st.level) && (!st.lang || f.language === st.lang)
        && (!st["wl-nofinal"] || !f.final) && (!st["wl-lowexam"] || f.exams <= 30) && (!st["wl-project"] || (f.mix.project || 0) >= 40));
      const key = { final: (r) => r.f.final, exams: (r) => r.f.exams, project: (r) => -(r.f.mix.project || 0), contact: (r) => r.f.contact ?? 99 }[st.sort];
      out.sort(key ? (a, b) => key(a) - key(b) || a.code.localeCompare(b.code) : (a, b) => a.code.localeCompare(b.code));
      count.textContent = tr("{n} courses with an outline", { n: out.length });
      table.tBodies[0].replaceChildren(...out.slice(0, wlShown).map(({ code, f, c }) => h("tr", {},
        h("td", {}, codeLink(code), " ", h("span", { class: "ins-title" }, c.title)),
        h("td", { class: "mixcell" }, mixBar(f.mix, { label: code })),
        h("td", { class: "num" }, pct(f.final)), h("td", { class: "num" }, pct(f.exams)), h("td", { class: "num" }, pct(f.mix.project || 0)),
        h("td", { class: "num" }, f.contact ?? "–"), h("td", { class: "muted small" }, f.language || "–"))));
      more.hidden = out.length <= wlShown;
    };
    tools.addEventListener("input", () => { wlShown = 80; update(); });
    tools.addEventListener("change", () => { wlShown = 80; update(); });
    more.addEventListener("click", () => { wlShown += 80; update(); });
    update();

    return [schoolChart(), h("section", { class: "panel" },
      h("div", { class: "panel-head" }, h("h2", {}, tr("Find courses by how they are assessed"))),
      tools, h("div", { class: "list-head" }, count, legend()), h("div", { class: "ins-table-wrap" }, table), more,
      h("p", { class: "muted small" }, tr("From the SIS course outlines. Weights are scaled to 100%; contact hours count lectures, tutorials, labs and seminars, not self-study.")))];
  }

  function schoolChart() {
    const asTable = store.get("cx-school-table", false);
    const rows = DATA.schools;
    const chart = h("div", { class: "ins-schools" }, rows.map((s) => h("div", { class: "ins-school" },
      h("span", { class: "name", title: s.school }, s.school.replace(/^School of /, "")),
      mixBar(s.mix, { label: s.school, big: true }),
      h("span", { class: "ins-side muted small" }, tr("{n} courses", { n: s.courses }), " · ", tr("{p} without a final", { p: pct(s.no_final) }),
        s.contact_median ? ` · ${tr("{n} h/wk", { n: s.contact_median })}` : ""))));
    const table = h("table", { class: "ins-table" },
      h("thead", {}, h("tr", {}, h("th", {}, tr("School")), MIX.map((m) => h("th", { class: "num" }, tr(m.label))), h("th", { class: "num" }, tr("No final")), h("th", { class: "num" }, tr("Courses")))),
      h("tbody", {}, rows.map((s) => h("tr", {}, h("td", {}, s.school), fold(s.mix).map((p) => h("td", { class: "num" }, pct(p.v))),
        h("td", { class: "num" }, pct(s.no_final)), h("td", { class: "num" }, s.courses)))));
    const box = h("section", { class: "panel" },
      h("div", { class: "panel-head" }, h("h2", {}, tr("How each school assesses its courses")),
        h("button", { class: "link", type: "button", onclick: (e) => {
          const t = !store.get("cx-school-table", false);
          store.set("cx-school-table", t);
          chart.hidden = t; table.hidden = !t; e.target.textContent = t ? tr("Show chart") : tr("Show table");
        } }, asTable ? tr("Show chart") : tr("Show table"))),
      h("p", { class: "muted small" }, tr("Average share of the grade, over the undergraduate courses with an outline.")),
      legend(), chart, table);
    chart.hidden = asTable;
    table.hidden = !asTable;
    return box;
  }

  // ---------------------------------------------------------------- topic overlap

  const ov = store.get("cx-overlap", { series: false, rel: "none", mine: false, q: "", reused: false });
  // The same outline text on two courses of one subject (four CHM labs, Music performance I-IV) is a reused
  // template, not a finding; across subjects (ENB4205 / GEC3501) it usually is one course under two codes.
  const reused = (p) => p.identical && p.a.slice(0, 3) === p.b.slice(0, 3);

  function relationBadge(p) {
    if (p.relation === "exclusion") return h("span", { class: "tag ok" }, tr("Exclusion rule: you can only take one"));
    if (p.relation === "prerequisite") return h("span", { class: "tag" }, tr("One is a prerequisite of the other"));
    return h("span", { class: "tag warn" }, tr("No exclusion rule: SIS lets you take both"));
  }

  function overlapCard(p) {
    const side = (code) => h("div", { class: "ins-ov-side" }, codeLink(code), h("span", { class: "ins-title" }, CAT[code]?.title || ""));
    return h("article", { class: "panel ins-ov" },
      h("div", { class: "ins-ov-head" }, side(p.a), h("span", { class: "ins-score", title: tr("Similarity of the weekly topics") }, pct(100 * p.score)), side(p.b)),
      h("div", { class: "tags" }, relationBadge(p),
        reused(p) ? h("span", { class: "tag" }, tr("Same outline reused in SIS"))
          : p.identical ? h("span", { class: "tag" }, tr("Identical weekly plan: probably one course under two codes")) : null,
        p.series ? h("span", { class: "tag" }, tr("Same course series")) : null),
      p.shared.length ? h("details", {}, h("summary", {}, tr("{n} matching weeks", { n: p.shared.length })),
        h("table", { class: "ins-table compact" }, h("thead", {}, h("tr", {}, h("th", {}, p.a), h("th", {}, p.b))),
          h("tbody", {}, p.shared.map(([x, y]) => h("tr", {}, h("td", {}, short(x, 90)), h("td", {}, short(y, 90))))))) : null);
  }

  function overlapTab() {
    const have = planCodes();
    const list = h("div", { class: "ins-ov-list" });
    const count = h("span", { class: "muted" });
    const tools = h("div", { class: "ins-filters" },
      h("div", { class: "search-box" }, h("input", { id: "ov-q", type: "search", placeholder: tr("Filter by code or subject, e.g. CSC"), value: ov.q || "", "aria-label": tr("Filter by code or subject, e.g. CSC") })),
      h("label", { class: "field-row" }, h("span", {}, tr("Show")),
        h("select", { id: "ov-rel" }, [["none", tr("Overlaps without an exclusion rule")], ["all", tr("All overlaps")], ["exclusion", tr("Overlaps with an exclusion rule")]]
          .map(([v, t]) => h("option", { value: v, selected: v === ov.rel || null }, t)))),
      h("label", { class: "toggle" }, h("input", { type: "checkbox", id: "ov-series", checked: ov.series || null }), h("span", {}, tr("Include course series (I, II, III…)"))),
      h("label", { class: "toggle", title: tr("Courses of one subject whose SIS outline is the same text") },
        h("input", { type: "checkbox", id: "ov-reused", checked: ov.reused || null }), h("span", {}, tr("Include reused outlines"))),
      h("label", { class: "toggle" }, h("input", { type: "checkbox", id: "ov-mine", checked: ov.mine || null }), h("span", {}, tr("Only courses in my plan"))));
    const update = () => {
      Object.assign(ov, { q: tools.querySelector("#ov-q").value.trim().toUpperCase(), rel: tools.querySelector("#ov-rel").value,
        series: tools.querySelector("#ov-series").checked, mine: tools.querySelector("#ov-mine").checked,
        reused: tools.querySelector("#ov-reused").checked });
      store.set("cx-overlap", ov);
      const out = DATA.overlaps.filter((p) => (ov.series || !p.series) && (ov.reused || !reused(p)) && (ov.rel === "all" || p.relation === ov.rel)
        && (!ov.mine || have.has(p.a) || have.has(p.b)) && (!ov.q || p.a.includes(ov.q) || p.b.includes(ov.q)));
      count.textContent = tr("{n} pairs", { n: out.length });
      list.replaceChildren(...out.slice(0, 60).map(overlapCard));
      if (!out.length) list.append(h("p", { class: "muted" }, tr("No pairs match these filters.")));
    };
    tools.addEventListener("input", update);
    tools.addEventListener("change", update);
    update();
    return [h("section", { class: "panel" },
      h("div", { class: "panel-head" }, h("h2", {}, tr("Courses that teach much the same thing"))),
      h("p", { class: "muted small" }, tr("We compare the weekly teaching plans in the SIS outlines. A high score means two courses list mostly the same weekly topics. Check the outlines before you rely on it: a shared plan can also be a copy-paste in SIS.")),
      tools, h("div", { class: "list-head" }, count)), list];
  }

  // ---------------------------------------------------------------- on a course page

  function courseExtras(code) {
    const box = h("div", { class: "ins-extras" });
    load().then(() => {
      const f = fact(code);
      const parts = [];
      if (f.mix) {
        const avg = DATA.schools.find((s) => s.school === CAT[code]?.school);
        parts.push(h("section", { class: "ins-extra" }, h("h3", {}, tr("Assessment at a glance")),
          h("div", { class: "ins-compare" },
            h("span", { class: "muted small" }, tr("This course")), mixBar(f.mix, { label: code, big: true }),
            avg ? h("span", { class: "muted small" }, tr("School average")) : null, avg ? mixBar(avg.mix, { label: avg.school, big: true }) : null),
          legend(),
          h("p", { class: "muted small" }, [tr("Final exam {p}", { p: pct(f.final) }), tr("all exams {p}", { p: pct(f.exams) }),
            f.contact ? tr("{n} contact hours a week", { n: f.contact }) : null].filter(Boolean).join(" · "))));
      }
      const pairs = DATA.overlaps.filter((p) => p.a === code || p.b === code).slice(0, 5);
      parts.push(h("section", { class: "ins-extra" }, h("h3", {}, tr("On the prerequisite map")),
        h("p", { class: "muted small" }, [f.reach ? plural(f.reach, "Leads to 1 course in total", "Leads to {n} courses in total") : tr("No course requires it"),
          f.depth ? plural(f.depth, "1 step of prerequisites before it", "{n} steps of prerequisites before it") : tr("No prerequisites")].join(" · ")),
        h("a", { class: "ins-btn", href: mapHref(code) }, tr("See it on the map"))));
      if (pairs.length) parts.push(h("section", { class: "ins-extra" }, h("h3", {}, tr("Teaches much the same as")),
        h("ul", { class: "ins-mini" }, pairs.map((p) => {
          const other = p.a === code ? p.b : p.a;
          return h("li", {}, codeLink(other), " ", h("span", { class: "ins-title" }, CAT[other]?.title || ""), " ",
            h("b", {}, pct(100 * p.score)), " ", relationBadge(p));
        })),
        h("a", { class: "link small", href: `#/insights/overlaps` }, tr("All overlaps"))));
      box.replaceChildren(...parts);
    }).catch(() => box.remove());
    return box;
  }

  // ---- term load (My plan): adds up the SIS outline numbers of the courses in one term.
  // Thresholds from the catalogue: a random 5-course term has ~16 contact h/wk (9 in 10 stay under 21) and 3 finals.
  const HEAVY_CONTACT = 22, HEAVY_FINALS = 5;
  let loadAsked = false;
  function termStats(codes) {
    const real = codes.filter((c) => !c.startsWith("@"));
    const s = { courses: real.length, known: 0, hoursKnown: 0, contact: 0, finals: 0, mix: {}, lines: [] };
    let units = 0;
    for (const c of real) {
      const f = fact(c);
      if (!f.mix) { s.lines.push(`${c}: ${tr("no SIS outline")}`); continue; }
      const u = CAT[c]?.units || 3;
      s.known++; units += u;
      for (const [k, v] of Object.entries(f.mix)) s.mix[k] = (s.mix[k] || 0) + v * u;
      if (f.final > 0) s.finals++;
      if (f.contact) { s.contact += f.contact; s.hoursKnown++; }
      s.lines.push(`${c}: ${f.contact ? tr("{n} h/wk", { n: Math.round(f.contact * 10) / 10 }) : "?"}, ${tr("Final exam {p}", { p: pct(f.final || 0) })}`);
    }
    for (const k in s.mix) s.mix[k] /= units;
    s.contact = Math.round(s.contact);
    s.heavy = s.contact >= HEAVY_CONTACT || s.finals >= HEAVY_FINALS;
    return s;
  }
  // The strip under a term's header, or null (no course with an outline, or the numbers are still loading).
  function termLoad(codes) {
    if (!DATA) {
      if (!loadAsked) { loadAsked = true; load().then(() => env.refresh()).catch(() => {}); }
      return null;
    }
    const s = termStats(codes);
    if (!s.known) return null;
    const partial = s.hoursKnown < s.courses;
    const title = [tr("Term load from the SIS outlines: contact hours a week (lectures, tutorials, labs) and final exams."),
      partial ? tr("Hours known for {k} of {n} courses.", { k: s.hoursKnown, n: s.courses }) : "",
      tr("Heavy: {h}+ contact hours a week or {f}+ final exams.", { h: HEAVY_CONTACT, f: HEAVY_FINALS })].filter(Boolean).join("\n")
      + `\n\n${s.lines.join("\n")}`;
    return h("div", { class: `term-load${s.heavy ? " heavy" : ""}`, title },
      mixBar(s.mix, { label: tr("Assessment") }),
      h("div", { class: "tl-row" },
        h("span", {}, tr("{n} h/wk", { n: `${s.contact}${partial ? "+" : ""}` }), " · ",
          s.finals === 1 ? tr("1 final exam") : tr("{n} final exams", { n: s.finals })),
        s.heavy ? h("span", { class: "tag warn" }, tr("Heavy term")) : null));
  }
  // Labels of the heavy columns among [[label, codes], …]; empty until the numbers have loaded.
  const heavyTerms = (cols) => (DATA ? cols.filter(([, codes]) => termStats(codes).heavy).map(([label]) => label) : []);

  return { render, courseExtras, mixBar, termLoad, heavyTerms };
}

// Timetable: pick one section of each course component for a term and see the week.
// Class times come from /api/timetable (one term). When the server marks it `sample`, it is a
// past term loaded for testing, and every part of the page says so.
// app.js passes in its helpers (initTimetable) and calls render() for #/timetable.

const DAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
const COMPONENTS = { LEC: "Lecture", TUT: "Tutorial", LAB: "Lab", SEM: "Seminar", PRA: "Practical", SUP: "Supervision",
  RSC: "Research", IND: "Independent study", IDV: "Individual study", WKS: "Workshop", EXM: "Exam", THE: "Thesis" };
const HOUR = 50;          // px per hour in the week grid
const MAX_NODES = 200000; // search budget for "Arrange without clashes"

export const fmtTime = (min) => `${String(Math.floor(min / 60)).padStart(2, "0")}:${String(min % 60).padStart(2, "0")}`;
const sig = (s) => s.m.map((m) => `${m[0]},${m[1]},${m[2]}`).join(";");
const overlaps = (a, b) => a[0] === b[0] && a[1] < b[2] && b[1] < a[2];
export const clashCount = (a, b) => {
  let n = 0;
  for (const x of a.m) for (const y of b.m) if (overlaps(x, y)) n++;
  return n;
};

// One choice per (course, component). `options` = sections grouped by identical times.
export function componentsOf(course) {
  const by = new Map();
  for (const s of course.sections) {
    if (!by.has(s.comp)) by.set(s.comp, []);
    by.get(s.comp).push(s);
  }
  return [...by].map(([comp, sections]) => {
    const groups = new Map();
    for (const s of sections) {
      const k = sig(s);
      if (!groups.has(k)) groups.set(k, []);
      groups.get(k).push(s);
    }
    return { comp, sections, options: [...groups.values()] };
  });
}

// Fewest clashing meetings over all components; current picks are tried first, so a clash-free
// arrangement keeps as many of them as it can. vars: [{key, opts: [section...]}] -> {key: section}, cost
export function arrange(vars) {
  vars = [...vars].sort((a, b) => a.opts.length - b.opts.length);
  const cur = [];
  let best = null, bestCost = Infinity, nodes = 0;
  const go = (i, cost) => {
    if (cost >= bestCost || nodes++ > MAX_NODES) return;
    if (i === vars.length) { bestCost = cost; best = cur.slice(); return; }
    for (const o of vars[i].opts) {
      let c = cost;
      for (let j = 0; j < i; j++) c += clashCount(o, cur[j]);
      cur[i] = o;
      go(i + 1, c);
      if (bestCost === 0) return;
    }
  };
  go(0, 0);
  return { pick: best ? Object.fromEntries(vars.map((v, i) => [v.key, best[i]])) : {}, cost: bestCost };
}

export function initTimetable(env) {
  const { h, tr, api, CAT, store, hueOf, toast, icon, nextTerm } = env;
  let DATA = null, loading = null, missing = false, token = 0;
  const load = () => (loading ??= api("/api/timetable").then((d) => (DATA = d)).catch((e) => {
    loading = null;
    if (/: 404$/.test(e.message)) missing = true;
    throw e;
  }));

  let state = store.get("cx-timetable", { courses: [], pick: {} });
  const save = () => store.set("cx-timetable", state);
  let focus = null; // key "CODE|COMP" whose other sections are shown on the grid
  let els = {};

  const keyOf = (code, comp) => `${code}|${comp}`;
  const short = (s) => s.sec.split("-")[0];
  const compName = (comp) => tr(COMPONENTS[comp] || comp);
  const day = (d) => tr(DAY_NAMES[d] || "?");
  function timesText(s) {
    if (!s.m.length) return tr("No set time");
    const by = new Map();
    for (const [d, a, b] of s.m) {
      const k = `${fmtTime(a)}–${fmtTime(b)}`;
      if (!by.has(k)) by.set(k, []);
      by.get(k).push(day(d));
    }
    return [...by].map(([t, ds]) => `${ds.join("/")} ${t}`).join(", ");
  }
  const unitsOf = (code) => (typeof CAT[code]?.units === "number" ? CAT[code].units : 0);

  // Every component of every added course, with its picked section.
  function chosen() {
    const out = [];
    for (const code of state.courses) {
      const c = DATA.courses[code];
      if (!c) continue;
      for (const g of componentsOf(c)) {
        const key = keyOf(code, g.comp);
        const s = g.sections.find((x) => x.nbr === state.pick[key]) || g.sections[0];
        out.push({ key, code, comp: g.comp, g, s });
      }
    }
    return out;
  }
  function clashes(items) {
    const out = [];
    for (let i = 0; i < items.length; i++)
      for (let j = i + 1; j < items.length; j++)
        for (const x of items[i].s.m) for (const y of items[j].s.m)
          if (overlaps(x, y)) out.push({ a: items[i], b: items[j], d: x[0], from: Math.max(x[1], y[1]), to: Math.min(x[2], y[2]) });
    return out;
  }
  const clashesWith = (s, key, items) => items.some((it) => it.key !== key && clashCount(s, it.s) > 0);

  // ---------------------------------------------------------------- actions

  function add(codes) {
    const fresh = codes.filter((c) => DATA.courses[c] && !state.courses.includes(c));
    if (!fresh.length) return 0;
    state.courses = [...state.courses, ...fresh];
    // place the new ones where they clash least, without moving what is already placed
    const items = chosen();
    const fixed = items.filter((it) => !fresh.includes(it.code));
    const vars = items.filter((it) => fresh.includes(it.code)).map((it) => ({ key: it.key, opts: it.g.options.map((o) => o[0]) }));
    const extra = fixed.map((it) => ({ key: it.key, opts: [it.s] }));
    const { pick } = arrange([...extra, ...vars]);
    for (const v of vars) if (pick[v.key]) state.pick[v.key] = pick[v.key].nbr;
    save();
    update();
    return fresh.length;
  }
  function remove(code) {
    state.courses = state.courses.filter((c) => c !== code);
    for (const k of Object.keys(state.pick)) if (k.startsWith(`${code}|`)) delete state.pick[k];
    if (focus?.startsWith(`${code}|`)) focus = null;
    save();
    update();
  }
  function choose(key, nbr) {
    state.pick[key] = nbr;
    save();
    update();
  }
  function arrangeAll() {
    const items = chosen();
    const vars = items.map((it) => {
      const opts = it.g.options.map((o) => o.find((s) => s.nbr === it.s.nbr) || o[0]);
      const mine = opts.findIndex((s) => s.nbr === it.s.nbr);
      if (mine > 0) opts.unshift(...opts.splice(mine, 1));
      return { key: it.key, opts };
    });
    const { pick, cost } = arrange(vars);
    for (const [k, s] of Object.entries(pick)) state.pick[k] = s.nbr;
    save();
    focus = null;
    update();
    toast(cost === 0 ? tr("No clashes left.") : tr("Every arrangement has a clash; this one has the fewest ({n}).", { n: cost }));
  }
  function fromPlan() {
    const { label, codes } = nextTerm();
    const real = [...new Set(codes)].filter((c) => /^[A-Z]{2,5}\d{4}/.test(c));
    const have = real.filter((c) => DATA.courses[c]);
    const n = add(have);
    const lost = real.filter((c) => !DATA.courses[c]);
    if (!real.length) toast(tr("{term} in My plan has no courses yet.", { term: label }));
    else toast([n ? tr("Added {n} from {term}.", { n, term: label }) : tr("Nothing new to add from {term}.", { term: label }),
      lost.length ? tr("Not in the {data} times: {list}", { data: DATA.term, list: lost.join(", ") }) : ""].filter(Boolean).join(" "));
  }

  // ---------------------------------------------------------------- page

  function render(root) {
    const my = ++token;
    root.replaceChildren(h("header", { class: "page-head" }, h("h1", {}, tr("Timetable"))),
      h("div", { class: "boot inline tt-boot" }, h("span", { class: "spinner" }), h("span", {}, tr("Loading…"))));
    load().then(() => { if (my === token) build(root); }).catch(() => {
      if (my !== token) return;
      root.replaceChildren(h("header", { class: "page-head" }, h("h1", {}, tr("Timetable"))),
        h("p", { class: "muted" }, missing ? tr("No class times have been loaded on this server yet.") : tr("Could not load the course data.")));
    });
  }

  function sampleBanner() {
    if (!DATA.sample) return null;
    return h("div", { class: "tt-sample", role: "note" },
      icon("alert"),
      h("div", {},
        h("b", {}, tr("Test data: these are {term} class times", { term: DATA.term })),
        h("p", {}, tr("They come from a past term and are here only so you can try the timetable. They are not the times for the coming term: sections, times and rooms will change. Check SIS for the real timetable before you enrol."))));
  }

  function build(root) {
    state.courses = state.courses.filter((c) => DATA.courses[c]);
    const search = h("input", { type: "search", placeholder: tr("Add a course: code or title"), "aria-label": tr("Add a course"), autocomplete: "off" });
    const results = h("ul", { class: "tt-results", role: "listbox", hidden: true });
    const find = (q) => {
      q = q.trim().toLowerCase().replace(/\s+/g, "");
      if (!q) return [];
      const all = Object.entries(DATA.courses);
      const byCode = all.filter(([c]) => c.toLowerCase().startsWith(q));
      const byText = all.filter(([c, x]) => !c.toLowerCase().startsWith(q) && (c.toLowerCase().includes(q) || (x.title || "").toLowerCase().replace(/\s+/g, "").includes(q)));
      return [...byCode, ...byText].slice(0, 8);
    };
    const showResults = () => {
      const hits = find(search.value);
      results.hidden = !hits.length;
      results.replaceChildren(...hits.map(([code, c]) => {
        const added = state.courses.includes(code);
        return h("li", {}, h("button", { type: "button", class: "tt-hit sub", style: `--h:${hueOf(code)}`, disabled: added || null,
          onclick: () => { add([code]); search.value = ""; showResults(); search.focus(); } },
          h("b", {}, code), h("span", {}, c.title), added ? h("em", {}, tr("added")) : null));
      }));
    };
    search.addEventListener("input", showResults);
    search.addEventListener("keydown", (e) => {
      if (e.key === "Enter") { e.preventDefault(); const [hit] = find(search.value); if (hit) { add([hit[0]]); search.value = ""; showResults(); } }
      if (e.key === "Escape") { search.value = ""; showResults(); }
    });

    els = { list: h("div", { class: "tt-list" }), grid: h("div", { class: "tt-grid-wrap" }), notes: h("div", { class: "tt-notes" }) };
    root.replaceChildren(
      h("header", { class: "page-head tt-head" },
        h("div", {}, h("h1", {}, tr("Timetable"), DATA.sample ? h("span", { class: "tt-pill" }, tr("{term} · test data", { term: DATA.term })) : null),
          h("p", { class: "muted" }, DATA.sample ? tr("Pick a section of each course and see your week. Clashes are marked in red.")
            : tr("{term}: pick a section of each course and see your week. Clashes are marked in red.", { term: DATA.term })))),
      sampleBanner(),
      h("div", { class: "tt-layout" },
        h("aside", { class: "tt-side panel" },
          h("div", { class: "tt-add" }, h("div", { class: "search-box small" }, icon("search"), search), results),
          h("button", { class: "ghost tt-from-plan", type: "button", onclick: fromPlan }, icon("plan"), tr("Add next term from My plan")),
          els.list),
        h("div", { class: "tt-main" }, els.grid, els.notes)));
    update();
  }

  function update() {
    if (!els.list) return;
    const items = chosen();
    const cl = clashes(items);
    const bad = new Set(cl.flatMap((c) => [c.a.key, c.b.key]));
    drawList(items, cl, bad);
    drawGrid(items, bad);
    drawNotes(items, cl);
  }

  function drawList(items, cl, bad) {
    if (!state.courses.length) {
      els.list.replaceChildren(h("p", { class: "muted small tt-hint" }, tr("Search for a course above, or add next term's courses from My plan. Each lecture, tutorial and lab gets a section you can change.")));
      return;
    }
    const units = state.courses.reduce((s, c) => s + unitsOf(c), 0);
    els.list.replaceChildren(
      ...state.courses.map((code) => {
        const mine = items.filter((it) => it.code === code);
        return h("div", { class: "tt-course sub", style: `--h:${hueOf(code)}` },
          h("div", { class: "tt-course-head" },
            h("a", { class: "tt-code", href: `#/course/${encodeURIComponent(code)}`, "data-peek": code }, code),
            h("span", { class: "tt-title" }, DATA.courses[code].title),
            h("button", { class: "icon-btn tt-x", type: "button", title: tr("Remove"), "aria-label": tr("Remove {code}", { code }), onclick: () => remove(code) }, icon("x"))),
          ...mine.map((it) => {
            const row = h("div", { class: `tt-comp${bad.has(it.key) ? " bad" : ""}${focus === it.key ? " focus" : ""}` },
              h("span", { class: "tt-comp-name" }, compName(it.comp)));
            if (it.g.sections.length === 1) row.append(h("span", { class: "tt-one" }, `${short(it.s)} · ${timesText(it.s)}`));
            else {
              const sel = h("select", { "aria-label": `${code} ${compName(it.comp)}`, onchange: (e) => choose(it.key, e.target.value),
                onfocus: () => { if (focus !== it.key) { focus = it.key; drawGrid(chosen(), bad); } } },
                it.g.sections.map((s) => h("option", { value: s.nbr, selected: s.nbr === it.s.nbr || null },
                  `${short(s)} · ${timesText(s)}${s.nbr !== it.s.nbr && clashesWith(s, it.key, items) ? ` · ${tr("clash")}` : ""}`)));
              row.append(sel);
            }
            return row;
          }));
      }),
      h("div", { class: "tt-foot" },
        h("span", { class: "muted small" }, tr("{n} courses · {u} units", { n: state.courses.length, u: units }),
          cl.length ? h("span", { class: "tt-bad-count" }, ` · ${tr(cl.length === 1 ? "1 clash" : "{n} clashes", { n: cl.length })}`) : null),
        h("div", { class: "tt-foot-btns" },
          h("button", { type: "button", class: cl.length ? "" : "ghost", onclick: arrangeAll, title: tr("Tries every combination of sections and keeps the one with the fewest clashes") },
            icon("sparkle"), tr("Arrange without clashes")),
          h("button", { type: "button", class: "link danger", onclick: () => { state = { courses: [], pick: {} }; focus = null; save(); update(); } }, tr("Clear")))));
  }

  // Overlapping events on one day share the column side by side.
  function lanes(events) {
    events.sort((a, b) => a.m[1] - b.m[1] || b.m[2] - a.m[2]);
    let group = [], end = -1;
    const flush = () => {
      const laneEnds = [];
      for (const e of group) {
        let l = laneEnds.findIndex((t) => t <= e.m[1]);
        if (l < 0) { l = laneEnds.length; laneEnds.push(0); }
        laneEnds[l] = e.m[2];
        e.lane = l;
      }
      for (const e of group) e.lanes = laneEnds.length;
      group = [];
    };
    for (const e of events) {
      if (e.m[1] >= end) { flush(); end = e.m[2]; } else end = Math.max(end, e.m[2]);
      group.push(e);
    }
    flush();
    return events;
  }

  function drawGrid(items, bad) {
    const events = [];
    for (const it of items) for (const m of it.s.m) events.push({ it, m, s: it.s });
    const focused = items.find((it) => it.key === focus);
    if (focused) {
      for (const opt of focused.g.options) {
        if (opt.some((s) => s.nbr === focused.s.nbr)) continue;
        const s = opt[0];
        const clash = clashesWith(s, focused.key, items);
        for (const m of s.m) events.push({ it: focused, m, s, ghost: true, count: opt.length, clash });
      }
    }
    const days = Math.max(5, ...events.map((e) => e.m[0] + 1));
    const from = Math.min(8 * 60, ...events.map((e) => Math.floor(e.m[1] / 60) * 60));
    const to = Math.max(21 * 60, ...events.map((e) => Math.ceil(e.m[2] / 60) * 60));
    const px = (min) => ((min - from) / 60) * HOUR;

    const cols = [];
    for (let d = 0; d < days; d++) {
      const col = h("div", { class: "tt-day", style: `height:${px(to)}px`, onclick: (e) => { if (e.target === col && focus) { focus = null; update(); } } });
      for (const e of lanes(events.filter((x) => x.m[0] === d))) {
        const { it, m, s } = e;
        const tall = m[2] - m[1] >= 70;
        const title = `${it.code} ${short(s)} (${compName(it.comp)})\n${day(m[0])} ${fmtTime(m[1])}–${fmtTime(m[2])}${m[3] ? `\n${m[3]}` : ""}`;
        const cls = ["tt-ev", "sub", e.ghost ? "ghost" : "", !e.ghost && bad.has(it.key) ? "bad" : "", e.ghost && e.clash ? "clash" : "",
          !e.ghost && focus === it.key ? "focus" : ""].filter(Boolean).join(" ");
        col.append(h("button", { type: "button", class: cls, title: e.ghost ? `${title}\n${tr("Click to switch to this section")}` : title,
          style: `--h:${hueOf(it.code)};top:${px(m[1])}px;height:${px(m[2]) - px(m[1])}px;left:calc(${e.lane} * 100% / ${e.lanes});width:calc(100% / ${e.lanes})`,
          onclick: (ev) => {
            ev.stopPropagation();
            if (e.ghost) choose(it.key, s.nbr);
            else { focus = focus === it.key ? null : it.key; update(); }
          } },
          h("b", {}, e.ghost ? short(s) : it.code, (e.ghost ? e.clash : bad.has(it.key)) ? h("em", { class: "c", "aria-label": tr("clash") }, "!") : null),
          e.ghost ? (e.count > 1 ? h("span", {}, tr("{n} sections", { n: e.count })) : null) : h("span", {}, `${short(s)} · ${compName(it.comp)}`),
          tall || e.ghost ? h("span", { class: "t" }, `${fmtTime(m[1])}–${fmtTime(m[2])}`) : null,
          tall && !e.ghost && m[3] ? h("span", { class: "r" }, m[3]) : null));
      }
      cols.push(col);
    }
    const hours = [];
    for (let t = from; t < to; t += 60) hours.push(h("span", { style: `top:${px(t)}px` }, fmtTime(t)));
    els.grid.replaceChildren(
      h("div", { class: "tt-grid", style: `--days:${days};--hour:${HOUR}px` },
        h("div", { class: "tt-corner" }, DATA.sample ? h("span", { class: "tt-stamp" }, tr("test data")) : null),
        ...Array.from({ length: days }, (_, d) => h("div", { class: "tt-dayname" }, day(d))),
        h("div", { class: "tt-hours", style: `height:${px(to)}px` }, hours),
        ...cols),
      DATA.sample ? h("p", { class: "tt-watermark", "aria-hidden": "true" }, tr("{term} · test data · not this year's times", { term: DATA.term })) : null);
  }

  function drawNotes(items, cl) {
    const tba = items.filter((it) => !it.s.m.length);
    const notes = [];
    if (cl.length) notes.push(h("div", { class: "tt-note bad" }, icon("alert"), h("div", {},
      h("b", {}, tr(cl.length === 1 ? "1 clash" : "{n} clashes", { n: cl.length })),
      h("ul", {}, cl.map((c) => h("li", {}, tr("{a} and {b} on {day} {from}–{to}", {
        a: `${c.a.code} ${short(c.a.s)}`, b: `${c.b.code} ${short(c.b.s)}`, day: day(c.d), from: fmtTime(c.from), to: fmtTime(c.to) })))))));
    if (tba.length) notes.push(h("div", { class: "tt-note" }, h("div", {},
      h("b", {}, tr("No set time")),
      h("p", { class: "muted small" }, tba.map((it) => `${it.code} ${short(it.s)} (${compName(it.comp)})`).join(", ")))));
    if (state.courses.length) notes.push(h("p", { class: "muted small" }, focus
      ? tr("Dashed boxes are the other sections of this class. Click one to switch; click the class again to hide them.")
      : tr("Click a class on the grid to see its other sections.")));
    els.notes.replaceChildren(...notes);
  }

  // Course page hook: is this course in the timetable data?
  const has = (code) => !!DATA?.courses?.[code];
  return { render, has, add: (code) => load().then(() => add([code])), load };
}

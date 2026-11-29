// Course Explorer workspace: one screen. The 4-year plan is the board; everything else
// (catalogue, course details, advisor, saved, plan checks) opens in a drawer on the right,
// and Ctrl+K searches everything. Logic comes from rules.js and advisor.js (unchanged).

import { UNIVERSITY_CORE, blockPool, canonical, checkPlan, entryLabel, evaluate, evaluateScheme, isCoreCode, patternToPlan, placeholderOptions, schemePattern, termName, unitsOf, variantOf } from "./rules.js";
import { recommend } from "./advisor.js";
import { LANG, setLang, termLong, tr, translateTree } from "./i18n.js";

// ================================================================ helpers
const $ = (sel, el = document) => el.querySelector(sel);
const $$ = (sel, el = document) => [...el.querySelectorAll(sel)];
const h = (tag, attrs = {}, ...kids) => {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v == null || v === false) continue;
    if (k === "class") el.className = v;
    else if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (k === "html") el.innerHTML = v;
    else el.setAttribute(k, v === true ? "" : v);
  }
  for (const kid of kids.flat(Infinity)) if (kid != null && kid !== false) el.append(kid instanceof Node ? kid : document.createTextNode(String(kid)));
  return el;
};
const fill = (el, ...kids) => el.replaceChildren(...kids.flat(Infinity).filter((k) => k != null && k !== false));
const SVG_NS = "http://www.w3.org/2000/svg";
function icon(name, cls = "ic") {
  const s = document.createElementNS(SVG_NS, "svg");
  s.setAttribute("class", cls);
  s.setAttribute("aria-hidden", "true");
  const u = document.createElementNS(SVG_NS, "use");
  u.setAttribute("href", `#i-${name}`);
  s.append(u);
  return s;
}
const store = {
  get: (k, d) => { try { return JSON.parse(localStorage.getItem(k)) ?? d; } catch { return d; } },
  set: (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch { /* private mode */ } },
};
async function api(url) {
  const r = await fetch(url, { credentials: "same-origin" });
  if (r.status === 401) { location.replace("/login.html"); throw new Error("login required"); }
  if (!r.ok) throw new Error(`${url}: ${r.status}`);
  return r.json();
}
async function post(url, body) {
  const r = await fetch(url, { method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  if (r.status === 401) { location.replace("/login.html"); throw new Error("login required"); }
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(data.detail || `error ${r.status}`);
  return data;
}
let toastTimer;
function toast(text) {
  const el = $("#toast");
  el.textContent = text;
  el.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.remove("show"), 2600);
}
const go = (hash) => { if (location.hash !== hash) location.hash = hash; else route(); };

// ================================================================ language
document.documentElement.lang = LANG === "zh" ? "zh-CN" : "en";
translateTree(document.body);

// ================================================================ data
let DATA, CATALOG, ME, SCHEME_INDEX;
try {
  [DATA, CATALOG, ME, SCHEME_INDEX] = await Promise.all([api("/api/ai"), api("/api/catalog"), api("/api/me"), api("/api/schemes")]);
} catch (err) {
  $("#boot").replaceChildren(h("span", {}, tr("Could not load the course data."), " ", h("a", { href: "", onclick: () => location.reload() }, tr("Try again"))));
  throw err;
}
const SCHEMES = SCHEME_INDEX.schemes;
const SCHEME_CACHE = {};
const loadScheme = async (id) => (SCHEME_CACHE[id] ??= await api(`/api/scheme/${encodeURIComponent(id)}`));
const isGeneric = (m) => !!m && m !== "ai" && m !== "other" && SCHEMES.some((s) => s.id === m);
const SCHOOL_NAMES = { SAI: "School of Artificial Intelligence", SDS: "School of Data Science", SSE: "School of Science and Engineering",
  SME: "School of Management and Economics", HSS: "School of Humanities and Social Science", MED: "School of Medicine", MUS: "School of Music", X: "Cross-school double majors" };
const S = DATA.scheme;
const C = DATA.courses;
const CAT = Object.fromEntries(CATALOG.courses.map((c) => [c.code, c]));
S.catalog_units = Object.fromEntries(CATALOG.courses.map((c) => [c.code, typeof c.units === "number" ? c.units : 3]));
const titleOf = (code) => C[code]?.title ?? CAT[code]?.title ?? C[canonical(S, code)]?.title;
const STREAMS = { none: tr("No stream"), theory: "AI Theory and Technology", embodied: "Embodied AI", science: "AI for Science", business: "AI for Business" };
const AI_SLOTS = { "@core": tr("Core AIE elective"), "@stream": tr("Stream elective"), "@elective": tr("Major elective") };
const unitsLabel = (n) => (Number(n) === 1 ? tr("1 unit") : tr("{n} units", { n }));
const offeredText = (usual) => usual.map((t) => (t === 3 ? tr("Summer") : `T${t}`)).join(" / ");
const termOfIndex = (t) => (t % 2 === 0 ? 1 : 2);
const shortTerm = (t) => termName(t);

// subject colours
const SUBJECT_HUE = {
  AIE: 262, DAI: 244, MAT: 214, STA: 288, CSC: 168, DDA: 190, PHY: 338, CHM: 92, BIO: 122, PED: 146,
  ENG: 30, ENB: 30, ENE: 30, CHI: 2, CLC: 2, GEA: 46, GEB: 46, GEC: 46, GED: 46, GFH: 46, GFN: 46, GEN: 46,
  ECO: 16, FIN: 52, ACT: 62, MKT: 322, MGT: 306, ECE: 200, EIE: 200, ERG: 206, MSE: 180, BME: 352,
  MUS: 298, PSY: 328, PHI: 272, HST: 24, MED: 356, TRA: 232,
};
const subjectOf = (code) => (/^[A-Z]+/.exec(code || "") || [""])[0];
function hueOf(code) {
  const sub = subjectOf(code);
  if (sub in SUBJECT_HUE) return SUBJECT_HUE[sub];
  let x = 7;
  for (const ch of sub) x = (x * 31 + ch.charCodeAt(0)) % 360;
  return x;
}
const hueStyle = (code) => `--h:${hueOf(code)}`;
const levelOf = (code) => Number((/\d/.exec(code) || ["0"])[0]) * 1000;

// prerequisites
const pick = (key) => Object.fromEntries(CATALOG.courses.filter((c) => c[key].length).map((c) => [c.code, c[key]]));
const PREREQS = pick("prereq");
const RULES = { prereqs: PREREQS, coreqs: pick("coreq"), exclusions: pick("exclusion") };
const unlocksOf = (code) => Object.entries(PREREQS).filter(([, groups]) => groups.some((alts) => alts.includes(code))).map(([k]) => k);
const UG = CATALOG.courses.filter((c) => c.career === "Undergraduate");
const ALL_CODES = UG.map((c) => c.code);

// ================================================================ plan state (same storage as the classic view)
const ENROLLED = (DATA.enrolled || []).map((e) => e.code);
const EMPTY = () => ({ major: ENROLLED.length ? "ai" : "", stream: "none", variant: null, now: 0, terms: Array.from({ length: 8 }, (_, i) => (i === 0 ? [...ENROLLED] : [])), done: [] });
let plan = Object.assign(EMPTY(), store.get("cx-plan", {}));
delete plan.noChinese;
if (isGeneric(plan.major)) await loadScheme(plan.major).catch(() => { plan.major = ""; });
const GS = () => (isGeneric(plan.major) ? SCHEME_CACHE[plan.major] : null);
const genericUnits = (code) => GS()?.units?.[code] ?? S.catalog_units[code] ?? C[code]?.units ?? (/^PED1[12]/.test(code) ? 1 : 3);
const uOf = (code) => (plan.major === "ai" ? unitsOf(S, code) : genericUnits(code));
const savePlan = () => store.set("cx-plan", plan);
const known = (code) => !!(C[code] || CAT[code] || C[canonical(S, code)]);
const courseOf = (code) => C[code] || C[canonical(S, code)];
const planCodes = () => new Set([...(plan.done || []), ...plan.terms.flat()]);
const termOfCode = (code) => plan.terms.findIndex((codes) => codes.includes(code));
const TERMS = () => plan.terms.map((_, i) => termName(i));
const DEFAULT_DEGREE_UNITS = 120;
let addTarget = null; // term index picked with a column's "Add course" button; the drawer then adds there

function ensureTerms(scheme) {
  let years = 4;
  for (const v of scheme?.variants || []) for (const b of v.blocks) { const m = /year\s*(\d)/i.exec(b.id + " " + b.label); if (m) years = Math.max(years, Number(m[1])); }
  for (const terms of Object.values(scheme?.pattern || {})) for (const t of terms) years = Math.max(years, Number(t.term[1]) || 4);
  while (plan.terms.length < years * 2) plan.terms.push([]);
}
function covered(code) {
  const inPlan = [...(plan.done || []), ...plan.terms.flat()];
  if (inPlan.includes(code)) return true;
  if (code === "CHI1000" && inPlan.some((c) => /^CLC\d{4}$/.test(c))) return true;
  const slot = UNIVERSITY_CORE.flatMap((b) => b.slots).find((s) => new RegExp(s.re).test(code));
  return !!slot && inPlan.some((c) => new RegExp(slot.re).test(c));
}
function addToPlan(code, t) {
  if (!plan.terms[t].includes(code) || courseOf(code)?.repeatable) { plan.terms[t].push(code); toast(tr("Added {code} to {term}", { code, term: termLong(t) })); }
  else toast(tr("{code} is already in {term}", { code, term: termLong(t) }));
  savePlan(); render();
}
function removeFromPlan(code) {
  const t = termOfCode(code);
  if (t < 0) return;
  plan.terms[t].splice(plan.terms[t].indexOf(code), 1);
  savePlan(); render();
  toast(tr("Removed {code}", { code }));
}
function moveInPlan(code, to) {
  const t = termOfCode(code);
  if (t < 0 || t === to) return;
  plan.terms[t].splice(plan.terms[t].indexOf(code), 1);
  plan.terms[to].push(code);
  savePlan(); render();
  toast(tr("Moved {code} to {term}", { code, term: termLong(to) }));
}
async function setMajor(value) {
  plan.major = value;
  if (isGeneric(value)) {
    const g = await loadScheme(value);
    if (!g.variants.some((v) => v.id === plan.variant)) plan.variant = g.variants[0].id;
    ensureTerms(g);
  }
  savePlan(); render();
}
function evaluateOther(p = plan) {
  const r = checkPlan(p, { ...RULES, units: S.catalog_units });
  return { ...r, requirements: [], hashOverflow: [], placeholders: p.terms.flat().filter((c) => c.startsWith("@")),
    overloadedTerms: r.termUnits.map((u, i) => (u > S.max_units_per_term_warning ? i : -1)).filter((i) => i >= 0), majorUnits: 0 };
}
function evaluatePlan(p = plan) {
  const G = GS();
  if (p.major === "ai") return evaluate(S, p, { stream: p.stream, ...RULES });
  if (G) return evaluateScheme(G, p.variant, p, { units: S.catalog_units, unitsFn: genericUnits, ...RULES, maxTermUnits: S.max_units_per_term_warning });
  return evaluateOther(p);
}
function planIssues(result) {
  const ai = plan.major === "ai";
  const or = (alts) => alts.map((a) => a.join(` ${tr("or")} `)).join(` ${tr("and")} `);
  return [
    ...result.prereqIssues.map((i) => tr("{code} ({term}) needs {x} in an earlier term", { code: i.code, term: TERMS()[i.term], x: or(i.unmet) })),
    ...result.coreqIssues.map((i) => tr("{code} ({term}) needs {x} in the same or an earlier term", { code: i.code, term: TERMS()[i.term], x: or(i.unmet) })),
    ...result.exclusionIssues.map((i) => tr("{code} and {other} exclude each other in SIS: only one can count", { code: i.code, other: i.other })),
    ...result.duplicates.map((d) => tr("{code} is listed twice", { code: d })),
    ...result.hashOverflow.map((c) => tr("{code} does not count: # courses are capped at {n} units", { code: c, n: S.hash_cap_units })),
    ...result.overloadedTerms.map((t) => tr("{term} has {n} units (over {max})", { term: TERMS()[t], n: result.termUnits[t], max: S.max_units_per_term_warning })),
    ...result.unknown.map((c) => (ai ? (CAT[c] ? tr("{code} is not in the AI scheme; it counts as a free elective", { code: c }) : tr("{code} is not in the scheme or the SIS catalogue", { code: c })) : tr("{code} is not in the SIS catalogue", { code: c }))),
  ];
}
function fillPattern() {
  const g = GS();
  if (g) {
    const pat = schemePattern(g, plan.variant, plan.terms.length);
    if (!pat.some((t) => t.length)) return false;
    ensureTerms(g);
    const placed = new Set(plan.terms.filter((codes, i) => i < plan.now).flat());
    plan.terms = plan.terms.map((codes, i) => {
      if (i < plan.now && codes.length) return codes;
      const keep = codes.filter((c) => isCoreCode(c));
      const add = (pat[i] || []).filter((c) => c.startsWith("@") || (!placed.has(c) && !keep.includes(c)));
      return [...keep, ...add];
    });
    return true;
  }
  if (plan.major !== "ai") return false;
  const p = patternToPlan(S, plan.stream);
  plan.terms = plan.terms.map((codes, i) => {
    const keep = codes.filter((c) => courseOf(c)?.core || courseOf(c)?.slot || (i === 0 && ENROLLED.includes(c)));
    return [...new Set([...keep, ...(p.terms[i] || [])])];
  });
  return true;
}
function addCore() {
  const eng = `ENG2002${{ SME: "B", HSS: "H", MUS: "H" }[GS()?.school] || "S"}`;
  const place = { CHI1000: 0, ENG1001: 0, DAI1000: 0, PED11XX: 0, ENG1002: 1, PED12XX: 1, GFH1000: 1, ENG2001: 2, GFN1000: 2, [eng]: 3, GEA: 3, GEB: 4, GEC: 5, GED: 6 };
  let n = 0;
  for (const [code, t] of Object.entries(place)) if (!covered(code)) { plan.terms[t].push(code); n++; }
  return n;
}
function fillRecommended() {
  if (!plan.major || plan.major === "other") { toast(tr("Choose your major first")); openSetup(); return; }
  const filled = fillPattern();
  addCore();
  savePlan(); render();
  toast(filled ? tr("Filled with the recommended courses and University Core") : tr("This scheme has no recommended pattern; added University Core"));
}
function majorName() {
  const G = GS();
  if (plan.major === "ai") return "Artificial Intelligence" + (plan.stream !== "none" ? ` · ${STREAMS[plan.stream]}` : "");
  if (G) return G.programme + (G.variants.length > 1 ? ` · ${variantOf(G, plan.variant).label}` : "");
  if (plan.major === "other") return tr("Other major");
  return null;
}
function majorBlocks() {
  const G = GS();
  const blockOf = {};
  if (G) for (const b of variantOf(G, plan.variant).blocks) for (const code of blockPool(b, [])) blockOf[code] ??= b.label;
  else if (plan.major === "ai") for (const [code, c] of Object.entries(C)) if (c.roles?.length && !c.slot) blockOf[code] = c.roles[0].label;
  return blockOf;
}
function groupUnits(result, group) {
  const list = result.requirements.filter((r) => r.group === group && r.needed);
  return { got: list.reduce((s, r) => s + Math.min(r.units, r.needed), 0), need: list.reduce((s, r) => s + r.needed, 0) };
}

// ================================================================ prerequisites and status
const unmetPrereqs = (code, have) => (CAT[code]?.prereq || []).filter((g) => !g.some((x) => have.has(x)));
const meetsPrereqs = (code, have) => !unmetPrereqs(code, have).length;
const prereqText = (groups) => groups.map((g) => (g.length > 1 ? `(${g.join(` ${tr("or")} `)})` : g[0])).join(` ${tr("and")} `);
function statusOf(code, have) {
  const t = termOfCode(code);
  if (t >= 0) return { kind: "in", text: tr("In your plan: {x}", { x: shortTerm(t) }) };
  if (have.has(code)) return { kind: "in", text: tr("Done") };
  if (!CAT[code]) return { kind: "", text: tr("Not in SIS yet") };
  if (!CAT[code].prereq.length) return { kind: "ok", text: tr("No prerequisites") };
  const miss = unmetPrereqs(code, have);
  if (!miss.length) return { kind: "ok", text: tr("You can take it") };
  return { kind: "lock", text: tr("Needs {x}", { x: prereqText(miss) }) };
}

// ================================================================ saved and compare
const anyCourse = (code) => !!(C[code] && !C[code].slot) || !!CAT[code];
let saved = store.get("cx-saved", []).filter(anyCourse);
let compare = store.get("cx-compare", []).filter(anyCourse);
const isSaved = (code) => saved.includes(code);
function toggleSave(code) {
  saved = isSaved(code) ? saved.filter((c) => c !== code) : [...saved, code];
  store.set("cx-saved", saved);
  toast(isSaved(code) ? tr("Saved {code}", { code }) : tr("Removed {code} from saved", { code }));
  render();
}
function heartBtn(code, { label = false } = {}) {
  const on = isSaved(code);
  return h("button", { type: "button", class: `heart ${on ? "on" : ""} ${label ? "btn ghost" : "icon-btn"}`, "aria-pressed": String(on),
    title: on ? tr("Remove from saved") : tr("Save"), "aria-label": on ? tr("Remove {code} from saved", { code }) : tr("Save {code}", { code }),
    onclick: (e) => { e.stopPropagation(); toggleSave(code); } }, icon("heart"), label ? (on ? tr("Saved") : tr("Save")) : null);
}
function toggleCompare(code) {
  compare = compare.includes(code) ? compare.filter((c) => c !== code) : [...compare, code].slice(-4);
  store.set("cx-compare", compare);
}

// ================================================================ popovers
function closePops() {
  for (const p of $$(".pop")) p.hidden = true;
  for (const b of $$("[aria-expanded=true]")) if (b.matches("#setup-open, #menu-open")) b.setAttribute("aria-expanded", "false");
}
function placePop(pop, anchor) {
  pop.hidden = false;
  const r = anchor.getBoundingClientRect();
  const w = pop.offsetWidth, hgt = pop.offsetHeight;
  let left = Math.min(innerWidth - w - 10, Math.max(10, r.right - w));
  if (r.left + w < innerWidth - 10 && pop.dataset.align === "left") left = r.left;
  let top = r.bottom + 8;
  if (top + hgt > innerHeight - 10) top = Math.max(10, r.top - hgt - 8);
  pop.style.left = `${left}px`;
  pop.style.top = `${top}px`;
}
document.addEventListener("click", (e) => {
  if (e.target.closest(".pop, #setup-open, #menu-open, [data-term-pick]")) return;
  closePops();
});

// Plan settings
function openSetup() {
  const pop = $("#setup-pop");
  if (!pop.hidden) { closePops(); return; }
  closePops();
  renderSetup();
  $("#setup-open").setAttribute("aria-expanded", "true");
  placePop(pop, $("#setup-open"));
}
function majorSelect({ build = false } = {}) {
  const sel = h("select", { id: "set-major", "aria-label": tr("Major"), onchange: async (e) => {
    await setMajor(e.target.value);
    if (build && e.target.value && e.target.value !== "other") fillRecommended();
    else if (!build) renderSetup();
  } },
    h("option", { value: "" }, tr("Choose your major…")), h("option", { value: "ai" }, "Artificial Intelligence"));
  const bySchool = {};
  for (const s of SCHEMES) if (s.id !== "ai") (bySchool[s.school] ||= []).push(s);
  for (const school of Object.keys(SCHOOL_NAMES)) if (bySchool[school]) sel.append(h("optgroup", { label: SCHOOL_NAMES[school] }, bySchool[school].map((s) => h("option", { value: s.id }, s.programme))));
  sel.append(h("option", { value: "other" }, tr("Other major (prerequisite checks only)")));
  sel.value = plan.major || "";
  return sel;
}
function renderSetup() {
  const pop = $("#setup-pop");
  const G = GS();
  const field = (label, control) => h("label", { class: "field" }, h("span", {}, label), control);
  const streamSel = plan.major === "ai" ? h("select", { onchange: (e) => { plan.stream = e.target.value; savePlan(); render(); renderSetup(); } },
    Object.entries(STREAMS).map(([k, v]) => h("option", { value: k, selected: k === plan.stream }, v))) : null;
  const variantSel = G && G.variants.length > 1 ? h("select", { onchange: (e) => { plan.variant = e.target.value; savePlan(); render(); renderSetup(); } },
    G.variants.map((v) => h("option", { value: v.id, selected: v.id === plan.variant }, v.label))) : null;
  const nowSel = h("select", { onchange: (e) => { plan.now = Number(e.target.value); savePlan(); render(); renderSetup(); } },
    TERMS().map((_, i) => h("option", { value: i, selected: i === plan.now }, termLong(i))));
  const act = (ic, label, fn, cls = "") => h("button", { type: "button", class: `menu-item ${cls}`, onclick: () => { closePops(); fn(); } }, icon(ic), label);
  const importInput = h("input", { type: "file", accept: "application/json", hidden: true, onchange: async (e) => {
    try { plan = Object.assign(EMPTY(), JSON.parse(await e.target.files[0].text())); if (isGeneric(plan.major)) await loadScheme(plan.major); savePlan(); render(); toast(tr("Plan imported")); } catch { toast(tr("Not a plan file.")); }
  } });
  fill(pop, 
    h("div", { class: "pop-head" }, h("b", {}, tr("Your plan")), h("span", { class: "muted" }, tr("Saved on this device"))),
    field(tr("Major"), majorSelect()),
    streamSel ? field(tr("Stream"), streamSel) : null,
    variantSel ? field(G.variant_label || tr("Stream"), variantSel) : null,
    field(tr("Next term"), nowSel),
    h("p", { class: "hint" }, tr("Terms before the next term count as done.")),
    h("div", { class: "pop-sep" }),
    act("layers", tr("Fill recommended plan"), fillRecommended),
    act("flag", tr("Add University Core"), () => { const n = addCore(); savePlan(); render(); toast(n ? tr("Added {n} University Core slots", { n }) : tr("University Core is already in your plan")); }),
    act("download", tr("Export plan"), exportPlan),
    h("label", { class: "menu-item" }, icon("upload"), tr("Import plan"), importInput),
    act("trash", tr("Clear plan"), () => { if (!confirm(tr("Clear your whole plan?"))) return; plan = EMPTY(); savePlan(); render(); toast(tr("Plan cleared")); }, "danger"));
}
function exportPlan() {
  const a = h("a", { href: URL.createObjectURL(new Blob([JSON.stringify(plan, null, 1)], { type: "application/json" })), download: "course-plan.json" });
  a.click();
}
$("#setup-open").addEventListener("click", openSetup);

// Menu
$("#menu-open").addEventListener("click", () => {
  const pop = $("#menu-pop");
  if (!pop.hidden) { closePops(); return; }
  closePops();
  const item = (ic, label, fn, extra = null) => h("button", { type: "button", class: "menu-item", onclick: () => { closePops(); fn(); } }, icon(ic), label, extra);
  fill(pop, 
    item("search", tr("Search"), () => openPalette(), h("kbd", { class: "kbd" }, "Ctrl K")),
    item("flag", tr("Plan checks"), () => go("#/checks")),
    item("compare", tr("Compare courses"), () => go("#/compare")),
    item("globe", LANG === "zh" ? "English" : "中文", () => setLang(LANG === "zh" ? "en" : "zh")),
    h("a", { class: "menu-item", href: "/" }, icon("back"), tr("Classic view")),
    ME.auth ? h("div", { class: "pop-sep" }) : null,
    ME.auth ? h("div", { class: "menu-note" }, ME.email) : null,
    ME.auth ? item("logout", tr("Sign out"), async () => { await fetch("/api/auth/logout", { method: "POST" }); location.replace("/login.html"); }) : null);
  $("#menu-open").setAttribute("aria-expanded", "true");
  placePop(pop, $("#menu-open"));
});

// Term picker: where to put a course
function openTermPick(anchor, code) {
  const pop = $("#term-pop");
  closePops();
  const result = evaluatePlan();
  const cur = termOfCode(code);
  fill(pop, h("div", { class: "pop-head" }, h("b", {}, cur >= 0 ? tr("Move {code} to", { code }) : tr("Add {code} to", { code }))),
    ...plan.terms.map((_, t) => h("button", { type: "button", class: `menu-item term-item ${t === plan.now ? "next" : ""} ${t < plan.now ? "past" : ""} ${t === cur ? "cur" : ""}`, disabled: t === cur,
      onclick: () => { closePops(); if (cur >= 0) moveInPlan(code, t); else addToPlan(code, t); } },
      h("span", {}, termLong(t)), t === plan.now ? h("em", { class: "tag-next" }, tr("Next")) : null, h("span", { class: "muted" }, `${result.termUnits[t]}u`))));
  placePop(pop, anchor);
}
function addButton(code, { big = false } = {}) {
  const inT = termOfCode(code);
  if (inT >= 0 && !big) return h("span", { class: "in-plan", title: tr("In your plan: {x}", { x: termLong(inT) }) }, icon("check"));
  return h("button", { type: "button", class: big ? "btn primary" : "icon-btn add", "data-term-pick": "", title: addTarget != null ? tr("Add to {term}", { term: termLong(addTarget) }) : tr("Add to plan"),
    "aria-label": tr("Add {code} to plan", { code }),
    onclick: (e) => { e.stopPropagation(); if (addTarget != null && !big) addToPlan(code, addTarget); else openTermPick(e.currentTarget, code); } },
    icon("plus"), big ? tr("Add to plan") : null);
}

// ================================================================ summary bar
function render() {
  const result = evaluatePlan();
  renderTop();
  renderSummary(result);
  renderBoard(result);
  if (drawer.mode) renderDrawer(true);
  if (!$("#compare").hidden) renderCompare();
}
function renderTop() {
  const name = majorName();
  $("#setup-text").textContent = name ? `${name} · ${tr("Next")} ${shortTerm(plan.now)}` : tr("Choose your major");
  $("#setup-open").classList.toggle("empty", !name);
  for (const el of [$("#saved-n"), $("#saved-n2")]) { el.textContent = saved.length; el.hidden = !saved.length; }
}
function meter(label, got, need, hue) {
  return h("div", { class: "meter", style: `--h:${hue}` },
    h("div", { class: "meter-top" }, h("span", {}, label), h("b", {}, `${got}`, h("span", { class: "muted" }, `/${need}`))),
    h("div", { class: "meter-bar" }, h("i", { style: `width:${need ? Math.min(100, (got / need) * 100) : 0}%` })));
}
function renderSummary(result) {
  const el = $("#summary");
  const ai = plan.major === "ai", G = GS();
  const need = ai ? S.total_units : DEFAULT_DEGREE_UNITS;
  const issues = planIssues(result);
  const pct = Math.min(100, (result.totalUnits / need) * 100);
  const ownCourses = plan.terms.flat().filter((c) => !ENROLLED.includes(c)).length;
  const status = !plan.major ? null : issues.length
    ? h("a", { class: "status-pill warn", href: "#/checks" }, icon("alert"), issues.length === 1 ? tr("1 thing to fix") : tr("{n} things to fix", { n: issues.length }))
    : result.placeholders.length ? h("a", { class: "status-pill slot", href: "#/checks" }, icon("layers"), tr("{n} slots to choose", { n: result.placeholders.length }))
    : h("a", { class: "status-pill ok", href: "#/checks" }, icon("check"), tr("All good"));
  el.replaceChildren(
    h("div", { class: "sum-total" },
      h("div", { class: "sum-num" }, h("b", {}, result.totalUnits), h("span", {}, `/ ${need} ${tr("units")}`)),
      h("div", { class: "sum-bar", role: "progressbar", "aria-valuemin": 0, "aria-valuemax": need, "aria-valuenow": result.totalUnits }, h("i", { style: `width:${pct}%` }))),
    ai || G ? h("div", { class: "meters" },
      meter(tr("Major"), groupUnits(result, "major").got, groupUnits(result, "major").need || (ai ? S.major_units : result.majorNeeded), 262),
      meter(tr("University Core"), groupUnits(result, "core").got, groupUnits(result, "core").need, 40),
      groupUnits(result, "free").need ? meter(tr("Free electives"), groupUnits(result, "free").got, groupUnits(result, "free").need, 168) : null) : h("div", { class: "meters muted small" }, plan.major === "other" ? tr("Prerequisite and unit checks only.") : tr("Choose your major to track degree requirements.")),
    h("div", { class: "sum-right" }, status,
      plan.major && plan.major !== "other" && ownCourses < 6 ? h("button", { type: "button", class: "btn primary", onclick: fillRecommended }, icon("layers"), tr("Fill recommended plan")) : null));
}

// ================================================================ board
const dragData = (e) => { try { return JSON.parse(e.dataTransfer.getData("text/plain")); } catch { return null; } };
let scrolledToNow = false;
function renderBoard(result) {
  const board = $("#board");
  if (!plan.major) { board.replaceChildren(onboarding()); return; }
  const G = GS();
  const ctx = {
    result, G,
    prereqBad: new Map(result.prereqIssues.map((i) => [i.code, i])),
    coreqBad: new Map(result.coreqIssues.map((i) => [i.code, i])),
    exclBad: new Map(result.exclusionIssues.flatMap((i) => [[i.code, i.other], [i.other, i.code]])),
  };
  const years = [];
  for (let y = 0; y * 2 < plan.terms.length; y++) {
    const cols = [y * 2, y * 2 + 1].filter((t) => t < plan.terms.length).map((t) => termCol(t, ctx));
    const units = [y * 2, y * 2 + 1].reduce((s, t) => s + (result.termUnits[t] || 0), 0);
    years.push(h("section", { class: "year" }, h("header", { class: "year-head" }, h("span", { class: "year-n" }, tr("Year {n}", { n: y + 1 })), h("span", { class: "muted" }, `${units}u`)), h("div", { class: "year-cols" }, cols)));
  }
  board.replaceChildren(...years);
  if (!scrolledToNow) {
    scrolledToNow = true;
    requestAnimationFrame(() => { const now = $(".col.now"); if (now && innerWidth > 760) $("#board-wrap").scrollLeft = Math.max(0, now.offsetLeft - 24); });
  }
}
function termCol(t, ctx) {
  const { result, prereqBad, coreqBad, exclBad, G } = ctx;
  const codes = plan.terms[t];
  const units = result.termUnits[t] || 0;
  const over = units > S.max_units_per_term_warning;
  const body = h("div", { class: "col-body" });
  const col = h("div", { class: `col ${t < plan.now ? "past" : t === plan.now ? "now" : ""}`, "data-term": t,
    ondragover: (e) => { e.preventDefault(); col.classList.add("drop"); },
    ondragleave: (e) => { if (!col.contains(e.relatedTarget)) col.classList.remove("drop"); },
    ondrop: (e) => {
      e.preventDefault(); col.classList.remove("drop");
      const d = dragData(e);
      if (!d) return;
      if (d.code && d.from == null) { addToPlan(d.code, t); return; }
      if (d.from === t) return;
      const [item] = plan.terms[d.from].splice(d.i, 1);
      plan.terms[t].push(item);
      savePlan(); render();
    } },
    h("header", { class: "col-head" },
      h("span", { class: "col-t" }, tr("Term {n}", { n: (t % 2) + 1 })),
      t === plan.now ? h("span", { class: "tag-next" }, tr("Next")) : t < plan.now ? h("span", { class: "tag-done" }, tr("Done")) : null,
      h("span", { class: `col-u ${over ? "over" : ""}`, title: over ? tr("Over {max} units", { max: S.max_units_per_term_warning }) : "" }, `${units}u`)),
    body,
    h("button", { type: "button", class: "col-add", onclick: () => { addTarget = t; go("#/find"); } }, icon("plus"), tr("Add course")));
  const drag = (el, i) => {
    el.draggable = true;
    el.addEventListener("dragstart", (e) => { e.dataTransfer.setData("text/plain", JSON.stringify({ from: t, i })); e.dataTransfer.effectAllowed = "move"; el.classList.add("dragging"); });
    el.addEventListener("dragend", () => el.classList.remove("dragging"));
  };
  const x = (i) => h("button", { type: "button", class: "card-x", title: tr("Remove"), "aria-label": tr("Remove"), onclick: (e) => { e.stopPropagation(); plan.terms[t].splice(i, 1); savePlan(); render(); } }, icon("x"));
  codes.forEach((code, i) => {
    if (code.startsWith("@")) {
      let name = AI_SLOTS[code] || code, opts = [];
      if (G) {
        const block = variantOf(G, plan.variant).blocks.find((b) => b.id === code.slice(1));
        const inPlan = new Set(plan.terms.flat());
        name = block?.label || code;
        opts = block ? blockPool(block, ALL_CODES).filter((o) => !inPlan.has(o)).sort() : [];
      } else opts = placeholderOptions(S, plan.stream === "none" && code === "@stream" ? "theory" : plan.stream, code).filter((o) => !plan.terms.flat().includes(o));
      const card = h("div", { class: "card slot" },
        h("div", { class: "card-top" }, h("span", { class: "slot-name" }, icon("layers"), name), x(i)),
        h("select", { "aria-label": tr("Choose a course for {x}", { x: name }), onchange: (e) => { plan.terms[t][i] = e.target.value; savePlan(); render(); } },
          h("option", { value: "" }, tr("Choose a course…")), opts.map((o) => h("option", { value: o }, `${o} ${titleOf(o) ?? ""}`))));
      drag(card, i);
      body.append(card);
      return;
    }
    const c = courseOf(code);
    const usual = c?.offerings?.usual_terms || [];
    const warnings = [];
    if (prereqBad.has(code)) warnings.push(tr("Needs first: {x}", { x: prereqBad.get(code).unmet.map((a) => a.join(` ${tr("or")} `)).join("; ") }));
    if (coreqBad.has(code)) warnings.push(tr("Needs (same term or earlier): {x}", { x: coreqBad.get(code).unmet.map((a) => a.join(` ${tr("or")} `)).join("; ") }));
    if (exclBad.has(code)) warnings.push(tr("Excludes {x}: SIS allows only one", { x: exclBad.get(code) }));
    if (usual.length && !usual.includes(termOfIndex(t))) warnings.push(c.offerings.runs.length >= 3 ? tr("Usually runs in {x}", { x: offeredText(usual) }) : tr("Has only run in {x} so far", { x: offeredText(usual) }));
    if (result.duplicates.includes(code)) warnings.push(tr("Listed twice"));
    const canOpen = (c && !c.slot) || CAT[code];
    const card = h("div", { class: `card ${warnings.length ? "warn" : ""}`, style: hueStyle(code), tabindex: canOpen ? 0 : null, role: canOpen ? "button" : null,
      onclick: () => canOpen && go(`#/course/${encodeURIComponent(code)}`),
      onkeydown: (e) => { if (e.key === "Enter" && canOpen && e.target === card) go(`#/course/${encodeURIComponent(code)}`); } },
      h("div", { class: "card-top" }, h("span", { class: "code" }, code), h("span", { class: "u" }, `${uOf(code)}u`), x(i)),
      h("div", { class: "card-title" }, (DATA.enrolled || []).find((e) => e.code === code)?.title || (titleOf(code) ?? tr("not in the SIS catalogue"))),
      warnings.length ? h("div", { class: "card-warn", title: warnings.join("\n") }, icon("alert"), h("span", {}, warnings[0])) : null);
    drag(card, i);
    body.append(card);
  });
  if (!codes.length) body.append(h("div", { class: "col-empty" }, tr("Drop a course here")));
  return col;
}
function onboarding() {
  return h("div", { class: "onboard" },
    h("div", { class: "ob-glow", "aria-hidden": "true" }),
    h("p", { class: "eyebrow" }, tr("CUHK-Shenzhen · every undergraduate course")),
    h("h1", {}, tr("Plan your whole degree on one screen.")),
    h("p", { class: "ob-sub" }, tr("Pick your major and we lay out the official recommended plan. Then drag courses around, and every move is checked against the SIS prerequisites.")),
    h("div", { class: "ob-actions" }, majorSelect({ build: true })),
    h("p", { class: "hint" }, tr("Your plan is saved on this device. You can change everything later.")),
    h("div", { class: "ob-or" }, h("button", { type: "button", class: "btn ghost", onclick: () => openPalette() }, icon("search"), tr("Or just browse courses"), h("kbd", { class: "kbd" }, "Ctrl K"))));
}

// ================================================================ drawer
const drawer = { mode: null, arg: "", from: null };
function route() {
  const raw = location.hash.replace(/^#\/?/, "");
  const [name, ...rest] = raw.split("/");
  const arg = decodeURIComponent(rest.join("/"));
  closePops();
  const isCompare = name === "compare";
  $("#compare").hidden = !isCompare;
  if (isCompare) { renderCompare(); return; }
  const mode = ["find", "course", "advisor", "saved", "checks"].includes(name) ? name : null;
  if (mode && mode !== "course") drawer.from = mode;
  if (!mode || (mode !== "find" && mode !== "course")) addTarget = mode === "find" ? addTarget : null;
  const changed = drawer.mode !== mode || drawer.arg !== arg;
  drawer.mode = mode; drawer.arg = arg;
  for (const a of $$(".tabbar a")) a.classList.toggle("on", a.dataset.tab === (mode === "course" ? drawer.from || "find" : mode || "plan"));
  const el = $("#drawer");
  if (!mode) {
    el.classList.remove("open"); $("#scrim").classList.remove("on");
    setTimeout(() => { if (!drawer.mode) { el.hidden = true; $("#scrim").hidden = true; } }, 220);
    return;
  }
  el.hidden = false; $("#scrim").hidden = false;
  requestAnimationFrame(() => { el.classList.add("open"); $("#scrim").classList.add("on"); });
  if (changed) renderDrawer(false);
}
const closeDrawer = () => go("#/");
$("#scrim").addEventListener("click", closeDrawer);
function renderDrawer(keepScroll) {
  const body = $("#drawer-body");
  const top = keepScroll ? body.scrollTop : 0;
  const focusId = keepScroll ? document.activeElement?.id : null;
  const caret = focusId && document.activeElement.selectionStart;
  const fn = { find: renderFind, course: renderCourse, advisor: renderAdvisor, saved: renderSaved, checks: renderChecks }[drawer.mode];
  fn(body, drawer.arg, keepScroll);
  body.scrollTop = top;
  if (focusId && $(`#${focusId}`)) { const f = $(`#${focusId}`); f.focus(); if (caret != null && f.setSelectionRange) f.setSelectionRange(caret, caret); }
}
function drawerHead(title, { back = null, sub = null } = {}) {
  return h("header", { class: "d-head" },
    back ? h("button", { type: "button", class: "icon-btn", "aria-label": tr("Back"), onclick: () => go(back) }, icon("back")) : null,
    h("div", { class: "d-title" }, h("h2", {}, title), sub ? h("p", {}, sub) : null),
    h("button", { type: "button", class: "icon-btn", "aria-label": tr("Close"), onclick: closeDrawer }, icon("x")));
}
function courseRow(code, have, { blockOf = {}, extra = null } = {}) {
  const st = statusOf(code, have);
  const meta = [unitsLabel(CAT[code]?.units ?? C[code]?.units ?? 3), blockOf[code]].filter(Boolean).join(" · ");
  const row = h("li", { class: "row", style: hueStyle(code) },
    h("button", { type: "button", class: "row-main", onclick: () => go(`#/course/${encodeURIComponent(code)}`) },
      h("span", { class: "row-code" }, code),
      h("span", { class: "row-title" }, titleOf(code) ?? ""),
      h("span", { class: "row-meta" }, meta, h("span", { class: `st ${st.kind}` }, h("i", {}), st.text))),
    h("div", { class: "row-act" }, extra, heartBtn(code), addButton(code)));
  row.draggable = true;
  row.addEventListener("dragstart", (e) => { e.dataTransfer.setData("text/plain", JSON.stringify({ code })); e.dataTransfer.effectAllowed = "copy"; document.body.classList.add("dragging-in"); });
  row.addEventListener("dragend", () => document.body.classList.remove("dragging-in"));
  return row;
}

// ---------------------------------------------------------------- find
const fs = { q: "", eligible: false, level: "", subject: "", noPrereq: false, shown: 60 };
const CAT_TEXT = Object.fromEntries(CATALOG.courses.map((c) => [c.code, `${c.code} ${c.title} ${c.subject_name} ${c.desc}`.toLowerCase()]));
function matchScore(c, words) {
  let s = 1;
  const code = c.code.toLowerCase(), title = c.title.toLowerCase();
  for (const w of words) {
    if (code === w) s += 100;
    else if (code.startsWith(w)) s += 40;
    else if (title.includes(w)) s += 10;
    else if (CAT_TEXT[c.code].includes(w)) s += 2;
    else return 0;
  }
  return s;
}
const searchWords = (text) => text.trim().toLowerCase().split(/\s+/).filter(Boolean);
const SUBJECTS = [...new Map(UG.map((c) => [subjectOf(c.code), c.subject_name])).entries()].sort((a, b) => a[0].localeCompare(b[0]));
function findResults() {
  const words = searchWords(fs.q);
  const have = planCodes();
  const blockOf = majorBlocks();
  let list = UG;
  if (fs.subject) list = list.filter((c) => subjectOf(c.code) === fs.subject);
  if (fs.level) list = list.filter((c) => Math.min(5000, levelOf(c.code)) === Number(fs.level));
  if (fs.noPrereq) list = list.filter((c) => !c.prereq.length);
  if (fs.eligible) list = list.filter((c) => !have.has(c.code) && meetsPrereqs(c.code, have));
  if (words.length) list = list.map((c) => [c, matchScore(c, words)]).filter((x) => x[1] > 0).sort((a, b) => b[1] - a[1]).map((x) => x[0]);
  else list = [...list].sort((a, b) => (blockOf[b.code] ? 1 : 0) - (blockOf[a.code] ? 1 : 0) || a.code.localeCompare(b.code));
  return { list, have, blockOf };
}
function renderFind(body, _arg, keep) {
  if (!keep) fs.shown = 60;
  const { list, have, blockOf } = findResults();
  const chip = (label, on, fn) => h("button", { type: "button", class: `fchip ${on ? "on" : ""}`, "aria-pressed": String(on), onclick: fn }, on ? icon("check") : null, label);
  const sel = (label, value, options, fn) => h("label", { class: `fchip sel ${value ? "on" : ""}` }, h("span", { class: "sr" }, label),
    h("select", { "aria-label": label, onchange: (e) => fn(e.target.value) }, options.map(([v, t]) => h("option", { value: v, selected: v === value }, t))));
  const q = h("input", { id: "find-q", type: "search", value: fs.q, placeholder: tr("Search by code, title or topic"), autocomplete: "off",
    oninput: (e) => { fs.q = e.target.value; fs.shown = 60; renderDrawer(true); } });
  fill(body, 
    drawerHead(tr("Find courses"), { sub: tr("{n} undergraduate courses with official prerequisites", { n: UG.length }) }),
    addTarget != null ? h("div", { class: "target" }, icon("plus"), h("span", {}, tr("Adding to {term}", { term: termLong(addTarget) })),
      h("button", { type: "button", class: "link", onclick: () => { addTarget = null; renderDrawer(true); } }, tr("Change"))) : null,
    h("div", { class: "d-search" }, icon("search"), q),
    h("div", { class: "fchips" },
      chip(tr("I can take it"), fs.eligible, () => { fs.eligible = !fs.eligible; renderDrawer(true); }),
      chip(tr("No prerequisites"), fs.noPrereq, () => { fs.noPrereq = !fs.noPrereq; renderDrawer(true); }),
      sel(tr("Level"), fs.level, [["", tr("Any level")], ["1000", "1000"], ["2000", "2000"], ["3000", "3000"], ["4000", "4000"], ["5000", "5000+"]], (v) => { fs.level = v; renderDrawer(true); }),
      sel(tr("Subject"), fs.subject, [["", tr("All subjects")], ...SUBJECTS.map(([k, n]) => [k, `${k} · ${n}`])], (v) => { fs.subject = v; renderDrawer(true); })),
    h("div", { class: "d-count" }, h("span", {}, list.length === 1 ? tr("1 course") : tr("{n} courses", { n: list.length })),
      fs.q || fs.eligible || fs.level || fs.subject || fs.noPrereq ? h("button", { type: "button", class: "link", onclick: () => { Object.assign(fs, { q: "", eligible: false, level: "", subject: "", noPrereq: false }); renderDrawer(true); } }, tr("Clear")) : null),
    list.length ? h("ul", { class: "rows" }, list.slice(0, fs.shown).map((c) => courseRow(c.code, have, { blockOf })))
      : h("div", { class: "d-empty" }, icon("search"), h("b", {}, tr("No courses found")), h("p", {}, tr("Try fewer words or clear the filters."))),
    list.length > fs.shown ? h("button", { type: "button", class: "btn ghost wide", onclick: () => { fs.shown += 80; renderDrawer(true); } }, tr("Show more ({n} left)", { n: list.length - fs.shown })) : null,
    h("p", { class: "d-foot" }, tr("Data from SIS, {date} · {n} courses", { date: CATALOG.snapshot, n: CATALOG.count })));
  if (!keep) setTimeout(() => innerWidth > 760 && q.focus(), 60);
}

// ---------------------------------------------------------------- course
const FULL = {};
const fullCourse = (code) => (FULL[code] ??= api(`/api/course/${encodeURIComponent(code)}`).catch(() => null));
const cLink = (code) => h("a", { href: `#/course/${encodeURIComponent(code)}`, class: "clink", style: hueStyle(code) }, code);
const orList = (codes) => codes.flatMap((k, i) => [i ? h("span", { class: "or" }, ` ${tr("or")} `) : null, cLink(k)]);
let courseToken = 0;
async function renderCourse(body, code, keep) {
  const my = ++courseToken;
  const a = C[code] && !C[code].slot ? C[code] : null;
  const cat = CAT[code];
  const back = drawer.from && drawer.from !== "course" ? `#/${drawer.from}` : null;
  if (!a && !cat) { fill(body, drawerHead(code, { back }), h("div", { class: "d-empty" }, icon("search"), h("b", {}, tr("Course not found")), h("p", {}, tr("No course with the code {code}.", { code })))); return; }
  if (!keep && cat && !FULL[code]?.done) fill(body, drawerHead("", { back }), h("div", { class: "c-hero", style: hueStyle(code) }, h("span", { class: "c-code" }, code), h("h1", {}, titleOf(code))),
    h("div", { class: "skel" }), h("div", { class: "skel s2" }), h("div", { class: "skel s3" }));
  const full = cat ? await fullCourse(code) : null;
  if (full) full.done = true;
  if (my !== courseToken) return;
  const sis = a?.sis || full;
  const meta = full || cat || {};
  const p = a?.profile || {};
  const o = sis?.outline || {};
  const have = planCodes();
  const title = a?.title || meta.title || code;
  const units = a?.units ?? meta.units;
  const level = a?.level ?? meta.level;
  const st = statusOf(code, have);
  const groups = sis?.prereq || [];
  const inT = termOfCode(code);
  const sec = (heading, ...kids) => { const real = kids.flat(Infinity).filter(Boolean); return real.length ? h("section", { class: "c-sec" }, h("h3", {}, heading), ...real) : null; };
  const chips = (list) => h("div", { class: "c-chips" }, list);
  const unlocks = unlocksOf(code);
  const similar = a ? (DATA.edges || []).filter((e) => e.type === "similar" && (e.from === code || e.to === code)).map((e) => [e.from === code ? e.to : e.from, e.weight]).sort((x, y) => y[1] - x[1]) : [];
  const recommended = (p.prereqs || []).filter((x) => x.kind === "recommended");
  const assessment = o.assessment?.length ? o.assessment.map((x) => ({ name: x.component, weight: x.weight })) : (p.assessment || []).map((x) => ({ name: x.item, weight: x.weight }));
  const usual = a?.offerings?.usual_terms || [];
  const facts = [
    [tr("School"), meta.school], [tr("Grading"), meta.grading], [tr("Language"), meta.language], [tr("Components"), meta.components?.join(", ")],
    [tr("Usually offered"), a?.offerings ? (a.offerings.runs.length ? offeredText(usual) : tr("Not run yet")) : null],
    [tr("Last ran"), a?.offerings?.runs?.length ? a.offerings.runs.slice(-3).map((r) => r.label).join(", ") : null],
  ].filter(([, v]) => v != null && v !== "");
  const assess = () => {
    const parts = assessment.map((x) => ({ name: x.name, w: Number(String(x.weight).replace(/[^\d.]/g, "")) || 0 })).filter((x) => x.w > 0);
    if (!parts.length) return assessment.length ? h("p", {}, assessment.map((x) => `${x.name} ${x.weight}`).join(" · ")) : null;
    const total = parts.reduce((s, x) => s + x.w, 0);
    return [h("div", { class: "assess" }, parts.map((x, i) => h("i", { style: `width:${(x.w / total) * 100}%; --k:${i}`, title: `${x.name} ${x.w}%` }))),
      h("ul", { class: "assess-legend" }, parts.map((x, i) => h("li", { style: `--k:${i}` }, h("i", {}), x.name, h("b", {}, `${x.w}%`))))];
  };
  const books = [
    ...(o.readings || []).map((b) => h("li", {}, b.title, b.author ? h("span", { class: "muted" }, ` — ${b.author}`) : null)),
    ...(p.textbooks || []).map((b) => h("li", {}, typeof b === "string" ? b : b.title)),
    ...(a?.guide?.books || []).map((b) => h("li", {}, b.library_url ? h("a", { href: b.library_url, target: "_blank", rel: "noopener" }, b.title) : b.title)),
  ];
  fill(body, 
    drawerHead("", { back }),
    h("div", { class: "c-hero", style: hueStyle(code) },
      h("div", { class: "c-top" }, h("span", { class: "c-code" }, code), meta.subject_name ? h("span", { class: "c-subj" }, meta.subject_name) : null),
      h("h1", {}, title),
      a?.title_zh ? h("p", { class: "c-zh" }, a.title_zh) : null,
      h("p", { class: "c-meta" }, [units != null ? unitsLabel(units) : null, level ? tr("{n}-level", { n: level }) : null, meta.career && meta.career !== "Undergraduate" ? meta.career : null].filter(Boolean).join(" · ")),
      a?.roles?.length ? chips(a.roles.map((r) => h("span", { class: "c-chip role" }, r.label))) : null,
      h("div", { class: "c-actions" },
        inT >= 0
          ? [h("button", { type: "button", class: "btn", "data-term-pick": "", onclick: (e) => openTermPick(e.currentTarget, code) }, icon("check"), tr("In {term}", { term: shortTerm(inT) }), icon("chevron", "ic sm")),
             h("button", { type: "button", class: "btn ghost", onclick: () => removeFromPlan(code) }, icon("trash"), tr("Remove"))]
          : addTarget != null
            ? h("button", { type: "button", class: "btn primary", onclick: () => addToPlan(code, addTarget) }, icon("plus"), tr("Add to {term}", { term: shortTerm(addTarget) }))
            : addButton(code, { big: true }),
        heartBtn(code, { label: true }),
        h("button", { type: "button", class: "btn ghost", onclick: () => { if (!compare.includes(code)) toggleCompare(code); go("#/compare"); } }, icon("compare"), tr("Compare")))),
    h("div", { class: `c-can ${st.kind}` },
      h("div", { class: "c-can-head" }, h("span", { class: "st-dot" }), h("b", {}, st.kind === "lock" ? tr("Not yet") : st.text)),
      h("p", {}, st.kind === "lock" ? tr("With the courses in your plan, you still need:") : st.kind === "in" ? tr("This course is already in your plan.")
        : !sis ? tr("SIS does not list this course yet, so there is no prerequisite data.") : groups.length ? tr("Your plan covers the prerequisites.") : tr("SIS lists no prerequisite.")),
      groups.length ? h("ul", { class: "req-list" }, groups.map((g) => { const met = g.some((x) => have.has(x)); return h("li", { class: met ? "met" : "unmet" }, icon(met ? "check" : "lock"), h("span", {}, orList(g))); })) : null),
    sec(tr("About"),
      sis?.description ? h("p", {}, sis.description) : p.summary ? h("p", {}, p.summary) : h("p", { class: "muted" }, tr("No description in SIS.")),
      sis?.description_zh ? h("details", {}, h("summary", {}, "中文简介"), h("p", {}, sis.description_zh)) : null,
      a?.guide?.url ? h("p", { class: "muted" }, h("a", { href: a.guide.url, target: "_blank", rel: "noopener" }, tr("Library course guide"), " ↗")) : null),
    sec(tr("Topics"), p.topics?.length ? chips(p.topics.map((x) => h("span", { class: "c-chip" }, x))) : null),
    sec(tr("Prerequisites"),
      groups.length ? h("ul", { class: "pre" }, groups.map((g) => h("li", {}, orList(g)))) : sis ? h("p", { class: "muted" }, tr("SIS lists no prerequisite.")) : null,
      sis?.coreq?.length ? [h("p", { class: "lbl" }, tr("Corequisite (same term or earlier)")), h("ul", { class: "pre" }, sis.coreq.map((g) => h("li", {}, orList(g))))] : null,
      sis?.exclusion?.length ? [h("p", { class: "lbl" }, tr("Excluded: SIS allows only one of these with this course")), chips(sis.exclusion.map(cLink))] : null,
      recommended.length ? [h("p", { class: "lbl" }, tr("Helpful background (not checked)")), chips(recommended.map((x) => cLink(x.code)))] : null,
      sis?.requirement ? h("details", {}, h("summary", {}, tr("SIS wording")), h("pre", {}, sis.requirement)) : null),
    sec(tr("Opens the way to"), unlocks.length ? chips(unlocks.slice(0, 40).map(cLink)) : null),
    sec(tr("What it's like"),
      p.intensity ? h("div", { class: "intens" }, Object.entries(p.intensity).map(([k, v]) => h("div", { class: "int" }, h("span", {}, k), h("div", { class: "int-bar" }, h("i", { style: `width:${(v / 5) * 100}%` })), h("b", {}, v)))) : null,
      assessment.length ? [h("p", { class: "lbl" }, tr("Assessment")), assess()] : null,
      o.hours_per_week?.length ? [h("p", { class: "lbl" }, tr("Workload")), h("p", {}, o.hours_per_week.map((x) => tr("{a}: {n} h/week", { a: x.activity, n: x.hours })).join(" · "))] : null),
    sec(tr("Weekly plan"), o.teaching_plan?.length ? h("details", {}, h("summary", {}, tr("Show {n} weeks", { n: o.teaching_plan.length })), h("ol", {}, o.teaching_plan.map((w) => h("li", {}, w.topic || w.week)))) : null),
    sec(tr("How to prepare"), p.prep?.before?.length ? h("ul", {}, p.prep.before.map((x) => h("li", {}, x))) : null),
    sec(tr("Books"), books.length ? h("ul", { class: "books" }, books) : null),
    sec(tr("Similar courses"), similar.length ? chips(similar.slice(0, 8).map(([k]) => cLink(k))) : null),
    sec(tr("Details"), facts.length ? h("dl", { class: "facts" }, facts.flatMap(([k, v]) => [h("dt", {}, k), h("dd", {}, String(v))])) : null),
    p.links?.length ? sec(tr("Links"), h("ul", {}, p.links.map((l) => h("li", {}, h("a", { href: l.url, target: "_blank", rel: "noopener" }, l.title))))) : null);
}

// ---------------------------------------------------------------- advisor
const TOKEN = /^([A-Z]{2,5}\d{4}[A-Z]{0,2}|PED1[12]XX|GE[A-D])$/;
const parseCodes = (text) => [...new Set((text || "").toUpperCase().replace(/([A-Z]{2,5})\s+(\d{4})/g, "$1$2").split(/[\s,;/、，]+/).filter((t) => TOKEN.test(t)))];
const adv = Object.assign({ interests: "", units: 18, avoid: "", intl: false }, store.get("cx-ws-adv", {}));
const saveAdv = () => store.set("cx-ws-adv", adv);
let last = null; // { result, scheme, variant, have, picks, ai, chat }
let advBusy = false;
const advScheme = () => (plan.major === "ai" ? { id: "ai", variant: plan.stream || "none" } : isGeneric(plan.major) ? { id: plan.major, variant: plan.variant } : null);
const planDone = (term) => [...(plan.done || []), ...plan.terms.slice(0, term).flat()].filter((c) => !c.startsWith("@"));
async function runAdvisor() {
  const sc = advScheme();
  const scheme = await loadScheme(sc.id);
  const variant = scheme.variants.some((v) => v.id === sc.variant) ? sc.variant : scheme.variants[0].id;
  const have = new Set(planDone(plan.now));
  const planned = plan.terms.slice(plan.now).flat().filter((c) => !c.startsWith("@"));
  const inTerm = (plan.terms[plan.now] || []).filter((c) => !c.startsWith("@"));
  const usedUnits = inTerm.reduce((sum, c) => sum + uOf(c), 0);
  const room = adv.units - usedUnits;
  const swap = room < 3;
  let interest = {};
  if (adv.interests.trim()) {
    const { hits } = await api(`/api/search?q=${encodeURIComponent(adv.interests.slice(0, 200))}&limit=150`);
    const top = hits[0]?.score || 1;
    interest = Object.fromEntries(hits.map((x) => [x.code, x.score / top]));
  }
  const offered = (code) => (C[code]?.offerings?.usual_terms?.length ? C[code].offerings.usual_terms : null);
  const avoid = new Set([...parseCodes(adv.avoid), ...planned]);
  const result = recommend({ scheme, variant, have, term: plan.now, catalog: CAT, maxUnits: swap ? adv.units : room, interest, avoid, offered, international: adv.intl });
  last = { result, scheme, variant, have, picks: [...result.picks], ai: null, chat: [], usedUnits, room, swap, inTerm };
}
const advContext = () => {
  const { result, scheme, variant, have, picks } = last;
  const v = scheme.variants.find((x) => x.id === variant);
  return { programme: scheme.programme, variant: scheme.variants.length > 1 ? v.label : "", term: result.termLabel, max_units: adv.units,
    taken: [...have], open: result.open, interests: adv.interests, avoid: adv.avoid, draft: picks.map((p) => p.code) };
};
const advCards = () => last.result.candidates.map((c) => ({ code: c.code, title: c.title, units: c.units, block: c.block, desc: c.desc, reasons: [...c.reasons, ...c.warnings] }));
function addPicks(codes) {
  const t = plan.now;
  const inPlan = new Set(plan.terms.flat());
  let n = 0;
  for (const c of codes) if (!inPlan.has(c)) { plan.terms[t].push(c); n++; }
  savePlan(); render();
  toast(n ? tr("Added {n} courses to {term}", { n, term: termLong(t) }) : tr("Those courses are already in your plan"));
}
async function suggest() {
  advBusy = true; renderDrawer(true);
  try { await runAdvisor(); } catch (err) { last = { error: err.message }; }
  advBusy = false; renderDrawer(true);
}
function renderAdvisor(body) {
  const sc = advScheme();
  const head = drawerHead(tr("Advisor"), { sub: tr("Course picks for {term}, from your plan", { term: termLong(plan.now) }) });
  if (!sc) {
    fill(body, head, h("div", { class: "d-empty" }, icon("sparkle"), h("b", {}, tr("Choose your major first")),
      h("p", {}, tr("The advisor reads your major, your finished courses and the official study scheme.")),
      h("button", { type: "button", class: "btn primary", onclick: () => { closeDrawer(); setTimeout(openSetup, 240); } }, icon("gear"), tr("Plan settings"))));
    return;
  }
  const done = planDone(plan.now);
  const form = h("div", { class: "adv-form" },
    h("label", { class: "field" }, h("span", {}, tr("What are you interested in?"), h("em", {}, tr("optional, any language"))),
      h("textarea", { id: "adv-interests", rows: 2, placeholder: tr("machine learning, robotics, a quant job, 金融科技"), oninput: (e) => { adv.interests = e.target.value; saveAdv(); } }, adv.interests)),
    h("div", { class: "adv-row" },
      h("label", { class: "field inline" }, h("span", {}, tr("Units")), h("input", { id: "adv-units", type: "number", min: 6, max: 21, value: adv.units, onchange: (e) => { adv.units = Math.max(6, Math.min(21, Number(e.target.value) || 18)); saveAdv(); } })),
      h("label", { class: "check" }, h("input", { type: "checkbox", checked: adv.intl, onchange: (e) => { adv.intl = e.target.checked; saveAdv(); } }), h("span", {}, tr("International student"))),
      h("button", { type: "button", class: "btn primary", disabled: advBusy, onclick: suggest }, advBusy ? h("span", { class: "spinner sm" }) : icon("sparkle"), advBusy ? tr("Thinking…") : tr("Suggest courses"))),
    h("p", { class: "hint" }, tr("Using {x}", { x: majorName() }), " · ", done.length === 1 ? tr("1 course done") : tr("{n} courses done", { n: done.length }),
      adv.avoid ? [" · ", tr("leaving out {x}", { x: adv.avoid }), " ", h("button", { type: "button", class: "link", onclick: () => { adv.avoid = ""; saveAdv(); renderDrawer(true); } }, tr("reset"))] : null));
  const out = [head, form];
  if (last?.error) out.push(h("p", { class: "bad" }, tr("Could not build suggestions: {x}", { x: last.error })));
  else if (last) {
    const { result, picks, ai, usedUnits, room, swap, inTerm } = last;
    const sum = picks.reduce((s, p) => s + p.units, 0);
    const term = shortTerm(plan.now);
    const chosen = new Set(picks.map((p) => p.code));
    const aiReason = Object.fromEntries((ai?.picks || []).map((p) => [p.code, p.reason]));
    out.push(
      inTerm.length ? h("div", { class: "adv-have" }, h("p", {}, swap
          ? tr("{term} already has {n} units planned, so these are courses you could swap in.", { term, n: usedUnits })
          : tr("{term} already has {n} units planned. These fill the remaining {r}.", { term, n: usedUnits, r: room })),
        h("div", { class: "c-chips" }, inTerm.map(cLink))) : null,
      h("div", { class: "adv-sum" }, h("div", {}, h("b", {}, `${sum}`), h("span", {}, `/ ${swap ? adv.units : room} ${tr("units")} · ${picks.length === 1 ? tr("1 course") : tr("{n} courses", { n: picks.length })}`)),
        picks.length ? h("button", { type: "button", class: "btn primary", onclick: () => addPicks(picks.map((p) => p.code)) }, icon("plus"), tr("Add all to {term}", { term: shortTerm(plan.now) })) : null),
      !picks.length ? h("p", { class: "hint" }, tr("No eligible course fills an open requirement. Check the courses you listed as done, or raise the unit cap.")) : null,
      h("ul", { class: "picks" }, picks.map((p) => h("li", { class: "pick", style: hueStyle(p.code) },
        h("div", { class: "pick-top" }, h("a", { class: "row-code", href: `#/course/${encodeURIComponent(p.code)}` }, p.code), h("span", { class: "pick-title" }, p.title), h("span", { class: "muted" }, `${p.units}u`),
          h("button", { type: "button", class: "icon-btn", title: tr("Remove"), "aria-label": tr("Remove {code}", { code: p.code }), onclick: () => { last.picks = last.picks.filter((x) => x.code !== p.code); renderDrawer(true); } }, icon("x"))),
        aiReason[p.code] ? h("p", { class: "pick-ai" }, icon("sparkle"), aiReason[p.code]) : null,
        h("ul", { class: "pick-why" }, p.reasons.slice(0, 3).map((r) => h("li", {}, r))),
        p.warnings.length ? h("p", { class: "pick-warn" }, icon("alert"), p.warnings.join(" · ")) : null,
        h("button", { type: "button", class: "link small", onclick: async () => { adv.avoid = [adv.avoid, p.code].filter(Boolean).join(", "); saveAdv(); await suggest(); } }, tr("Never suggest this"))))),
      result.alternatives.some((x) => !chosen.has(x.code)) ? [h("p", { class: "lbl" }, tr("Also possible")),
        h("div", { class: "c-chips" }, result.alternatives.filter((x) => !chosen.has(x.code)).slice(0, 12).map((x) =>
          h("button", { type: "button", class: "c-chip add", title: [...x.reasons, ...x.warnings].join("\n"), onclick: () => { last.picks = [...last.picks, x]; renderDrawer(true); } }, icon("plus"), `${x.code} · ${x.units}u`)))] : null,
      result.open.length ? h("details", { class: "fold" }, h("summary", {}, tr("Still open in your study scheme ({n})", { n: result.open.length })), h("ul", {}, result.open.map((x) => h("li", {}, x)))) : null,
      aiPanel(),
      h("p", { class: "d-foot" }, tr("Next term's timetable is not loaded: check in SIS that each course runs and has seats.")));
  } else {
    out.push(h("div", { class: "adv-intro" },
      h("ol", {}, h("li", {}, tr("Required courses due this term come first.")), h("li", {}, tr("Then courses that open the most later courses.")), h("li", {}, tr("Then electives that match your interests."))),
      h("p", { class: "hint" }, tr("Every suggestion meets the official SIS prerequisites."))));
  }
  fill(body, ...out.filter(Boolean));
}
function aiPanel() {
  if (!ME.advisor) return h("p", { class: "hint" }, tr("These suggestions are rule-based. AI review is off on this server."));
  const box = h("div", { class: "ai" });
  const log = h("ol", { class: "chat" }, last.chat.map((m) => h("li", { class: m.role === "user" ? "me" : "bot" }, m.content)));
  if (!last.ai && !last.chat.length) box.append(h("button", { type: "button", class: "btn ghost wide", onclick: async (e) => {
    e.currentTarget.disabled = true;
    try { last.ai = await post("/api/advisor/refine", { context: advContext(), candidates: advCards() }); ME.advisor_left = last.ai.left; } catch (err) { last.ai = { error: err.message }; }
    renderDrawer(true);
  } }, icon("sparkle"), tr("Ask the AI for a second opinion ({n} left today)", { n: ME.advisor_left ?? "?" })));
  if (last.ai?.error) box.append(h("p", { class: "bad" }, last.ai.error));
  else if (last.ai) {
    const byCode = Object.fromEntries(last.result.candidates.map((c) => [c.code, c]));
    box.append(h("div", { class: "ai-review" }, h("b", {}, icon("sparkle"), tr("AI review")), last.ai.summary ? h("p", {}, last.ai.summary) : null,
      h("button", { type: "button", class: "btn ghost", onclick: () => { last.picks = last.ai.picks.map((p) => byCode[p.code]).filter(Boolean); renderDrawer(true); } }, tr("Use the AI's picks"))));
  }
  box.append(log, h("form", { class: "chat-in", onsubmit: async (e) => {
    e.preventDefault();
    const input = e.target.elements.msg;
    const text = input.value.trim();
    if (!text) return;
    input.value = "";
    last.chat.push({ role: "user", content: text });
    renderDrawer(true);
    try {
      const outp = await post("/api/advisor/chat", { messages: last.chat.slice(-20), context: advContext(), candidates: advCards() });
      ME.advisor_left = outp.left;
      if (outp.reply) last.chat.push({ role: "assistant", content: outp.reply });
      if (outp.plan?.picks?.length) {
        const byCode = Object.fromEntries(last.result.candidates.map((c) => [c.code, c]));
        last.picks = outp.plan.picks.map((p) => byCode[p.code]).filter(Boolean);
      }
    } catch (err) { last.chat.push({ role: "assistant", content: tr("The AI did not answer ({x}).", { x: err.message }) }); }
    renderDrawer(true);
  } }, h("input", { name: "msg", id: "chat-msg", placeholder: tr("Ask a follow-up, e.g. \"something lighter\""), autocomplete: "off" }), h("button", { type: "submit", class: "icon-btn", "aria-label": tr("Send") }, icon("send"))));
  return box;
}

// ---------------------------------------------------------------- saved
function renderSaved(body) {
  const have = planCodes();
  const blockOf = majorBlocks();
  const cmpBox = (code) => h("button", { type: "button", class: `icon-btn cmp ${compare.includes(code) ? "on" : ""}`, title: tr("Compare"), "aria-pressed": String(compare.includes(code)),
    onclick: (e) => { e.stopPropagation(); toggleCompare(code); renderDrawer(true); } }, icon("compare"));
  fill(body, 
    drawerHead(tr("Saved"), { sub: tr("Courses you marked with the heart. They stay on this device.") }),
    saved.length ? h("div", { class: "d-count" }, h("span", {}, saved.length === 1 ? tr("1 course") : tr("{n} courses", { n: saved.length })),
      h("a", { class: `btn ${compare.length >= 2 ? "primary" : "ghost"} sm`, href: "#/compare" }, icon("compare"), tr("Compare ({n})", { n: compare.length }))) : null,
    saved.length ? h("ul", { class: "rows" }, saved.map((code) => courseRow(code, have, { blockOf, extra: cmpBox(code) })))
      : h("div", { class: "d-empty" }, icon("heart"), h("b", {}, tr("Nothing saved yet")), h("p", {}, tr("Press the heart on any course to keep it here.")),
        h("button", { type: "button", class: "btn primary", onclick: () => go("#/find") }, icon("search"), tr("Find courses"))));
}

// ---------------------------------------------------------------- checks
function reqLine(r) {
  const mark = r.manual ? "?" : r.met ? "✓" : "✗";
  const extra = [];
  if (r.missing?.length) extra.push(h("small", {}, tr("Missing: {x}", { x: r.missing.map((m) => (Array.isArray(m) ? entryLabel(m) : m)).join(", ") })));
  if (r.rule === "choose" && !r.met) extra.push(h("small", {}, tr("{n} more of: {x}", { n: r.remainingCount, x: r.options.map(entryLabel).join(", ") })));
  if (r.over?.length) extra.push(h("small", { class: "bad" }, r.over.map((x) => tr("{code} not counted ({x} limit)", { code: x.code, x: x.limit })).join("; ")));
  if (r.manual) extra.push(h("small", {}, r.note || tr("Check against the study scheme.")));
  return h("li", { class: `req ${r.manual ? "manual" : r.met ? "met" : "unmet"}`, title: r.note || "" },
    h("span", { class: "mk" }, mark), h("div", {}, h("div", { class: "req-top" }, h("span", {}, r.label), h("b", {}, r.needed ? `${r.units}/${r.needed}` : `${r.units}`)), ...extra));
}
function renderChecks(body) {
  const result = evaluatePlan();
  const G = GS(), ai = plan.major === "ai";
  const issues = planIssues(result);
  const slotName = (x) => (G ? variantOf(G, plan.variant).blocks.find((b) => b.id === x.slice(1))?.label : AI_SLOTS[x]) || x;
  const fold = (title, list) => {
    if (!list.length) return null;
    const n = list.filter((r) => r.met && !r.manual).length;
    return h("details", { class: "fold", open: n < list.length }, h("summary", {}, h("span", {}, title), h("span", { class: n === list.length ? "ok" : "muted" }, n === list.length ? `✓ ${tr("done")}` : tr("{a}/{b} done", { a: n, b: list.length }))),
      h("ul", { class: "reqs" }, list.map(reqLine)));
  };
  const out = [drawerHead(tr("Plan checks"), { sub: majorName() || tr("No major chosen") })];
  out.push(issues.length
    ? h("div", { class: "issues" }, h("b", {}, icon("alert"), issues.length === 1 ? tr("1 thing to fix") : tr("{n} things to fix", { n: issues.length })), h("ul", {}, issues.map((x) => h("li", {}, x))))
    : h("div", { class: "issues ok" }, h("b", {}, icon("check"), tr("No problems with order or units"))));
  if (result.placeholders.length) out.push(h("p", { class: "hint" }, tr("{n} slots still to choose:", { n: result.placeholders.length }), " ", [...new Set(result.placeholders.map(slotName))].join(", ")));
  if (result.manual?.length) out.push(h("details", { class: "fold" }, h("summary", {}, tr("Check by hand ({n})", { n: result.manual.length })), h("ul", {}, result.manual.map((m) => h("li", {}, m)))));
  if (G) {
    const major = result.requirements.filter((r) => r.group === "major");
    for (const g of [...new Set(major.map((r) => r.block.group || "Major"))]) out.push(fold(g === "Major" ? tr("Major") : g.replace(/^./, (x) => x.toUpperCase()), major.filter((x) => (x.block.group || "Major") === g)));
    out.push(fold(tr("University Core"), result.requirements.filter((r) => r.group === "core")));
    if (G.variants.length > 1) out.push(h("details", { class: "fold" }, h("summary", {}, tr("Which {x} fits me?", { x: (G.variant_label || "stream").toLowerCase() })),
      h("div", { class: "fits" }, G.variants.map((v) => { const r = evaluateScheme(G, v.id, plan, { units: S.catalog_units, unitsFn: genericUnits, ...RULES }); return meter(v.label, Math.min(r.majorUnits, v.total_units), v.total_units, 262); }))));
    out.push(h("details", { class: "fold" }, h("summary", {}, tr("About this study scheme")), h("p", { class: "hint" }, `${G.programme}, ${G.cohort}. `, h("a", { href: G.source, target: "_blank", rel: "noopener" }, tr("Official PDF"))),
      h("p", { class: "hint" }, tr("Converted from the registry PDF by this site. The registry's PDF and your school's advice are what count.")),
      G.notes?.length ? h("ul", { class: "hint" }, G.notes.map((n) => h("li", {}, n))) : null));
  } else if (ai) {
    for (const [g, title] of Object.entries({ major: tr("Major"), core: tr("University Core"), free: tr("Free electives") })) out.push(fold(title, result.requirements.filter((x) => x.group === g)));
    out.push(h("details", { class: "fold", open: true }, h("summary", {}, tr("Which stream fits me?")), h("div", { class: "fits" }, Object.keys(STREAMS).map((key) => {
      const r = evaluate(S, plan, { stream: key, ...RULES });
      const ids = key === "none" ? ["core_electives", "other_electives"] : ["stream_required", "stream_electives"];
      const parts = r.requirements.filter((x) => ids.includes(x.id));
      return meter(STREAMS[key], parts.reduce((s, x) => s + Math.min(x.units, x.needed), 0), parts.reduce((s, x) => s + x.needed, 0), 262);
    }))));
  } else out.push(h("p", { class: "hint" }, tr("Choose your major in plan settings to check your degree requirements. Prerequisites and units per term are checked anyway.")));
  fill(body, ...out.filter(Boolean));
}

// ================================================================ compare
function renderCompare() {
  const box = $("#compare-body");
  const prof = (c) => C[c]?.profile || {};
  const cat = (c) => CAT[c] || {};
  const topicCount = {};
  for (const c of compare) for (const t of prof(c).topics || []) topicCount[t] = (topicCount[t] || 0) + 1;
  const rows = [
    [tr("Units · level"), (c) => `${C[c]?.units ?? cat(c).units ?? "?"} · ${C[c]?.level ?? cat(c).level ?? levelOf(c)}`],
    [tr("Can I take it?"), (c) => { const st = statusOf(c, planCodes()); return h("span", { class: `st ${st.kind}` }, h("i", {}), st.text); }],
    [tr("School"), (c) => cat(c).school || ""],
    [tr("Usually offered"), (c) => { const o = C[c]?.offerings; return !o ? "" : !o.runs.length ? tr("Not run yet") : `${offeredText(o.usual_terms)} (${tr("last")} ${o.latest})`; }],
    [tr("Topics"), (c) => h("div", { class: "c-chips" }, (prof(c).topics || []).map((t) => h("span", { class: `c-chip ${topicCount[t] > 1 ? "shared" : ""}` }, t)))],
    [tr("Intensity"), (c) => (prof(c).intensity ? h("div", { class: "intens" }, Object.entries(prof(c).intensity).map(([k, v]) => h("div", { class: "int" }, h("span", {}, k), h("div", { class: "int-bar" }, h("i", { style: `width:${v * 20}%` })), h("b", {}, v)))) : "")],
    [tr("Prerequisites"), (c) => ((CAT[c]?.prereq || []).length ? h("span", {}, CAT[c].prereq.map((g, i) => [i ? "; " : null, orList(g)])) : h("span", { class: "muted" }, tr("none")))],
    [tr("Assessment"), (c) => (prof(c).assessment || []).map((a) => `${a.item} ${a.weight}`).join(" · ")],
    [tr("Description"), (c) => C[c]?.sis?.description || prof(c).summary || cat(c).desc || ""],
  ];
  const blank = (v) => v == null || v === "" || (v instanceof Node && !v.textContent.trim());
  const table = h("table", { class: "cmp" },
    h("thead", {}, h("tr", {}, h("th", {}), compare.map((c) => h("th", { style: hueStyle(c) },
      h("div", { class: "cmp-head" }, h("a", { class: "row-code", href: `#/course/${encodeURIComponent(c)}` }, c),
        h("button", { type: "button", class: "icon-btn", "aria-label": tr("Remove {code}", { code: c }), onclick: () => { toggleCompare(c); renderCompare(); } }, icon("x"))),
      h("div", { class: "cmp-title" }, titleOf(c) ?? ""))))),
    h("tbody", {}, rows.map(([name, fn]) => { const cells = compare.map(fn); return cells.every(blank) ? null : h("tr", {}, h("th", { scope: "row" }, name), cells.map((v) => h("td", {}, v))); })));
  const add = h("input", { list: "course-options", placeholder: tr("Add a course (code or title)"), "aria-label": tr("Add a course"),
    onchange: (e) => { const code = (e.target.value || "").trim().split(/\s|—/)[0].toUpperCase(); if (anyCourse(code) && !compare.includes(code)) { toggleCompare(code); renderCompare(); } else e.target.value = ""; } });
  fillOptions();
  fill(box, 
    h("header", { class: "m-head" }, h("div", {}, h("h2", {}, tr("Compare courses")), h("p", {}, tr("Up to 4 side by side. Shared topics are highlighted."))),
      h("button", { type: "button", class: "icon-btn", "aria-label": tr("Close"), onclick: () => history.length > 1 ? history.back() : go("#/") }, icon("x"))),
    h("div", { class: "m-add" }, icon("plus"), add, saved.filter((c) => !compare.includes(c)).slice(0, 6).map((c) => h("button", { type: "button", class: "c-chip add", onclick: () => { toggleCompare(c); renderCompare(); } }, icon("plus"), c))),
    compare.length ? h("div", { class: "cmp-wrap" }, table) : h("div", { class: "d-empty" }, icon("compare"), h("b", {}, tr("Nothing to compare yet")), h("p", {}, tr("Add courses above, or press Compare on any course."))));
}
let optionsFilled = false;
function fillOptions() {
  if (optionsFilled) return;
  optionsFilled = true;
  $("#course-options").append(...UG.map((c) => h("option", { value: `${c.code} — ${c.title}` })));
}
$("#compare").addEventListener("click", (e) => { if (e.target === $("#compare")) history.length > 1 ? history.back() : go("#/"); });

// ================================================================ command palette
let palItems = [], palIndex = 0;
function openPalette(q = "") {
  closePops();
  $("#palette").hidden = false;
  const input = $("#pal-q");
  input.value = q;
  renderPalette();
  input.focus();
}
const closePalette = () => { $("#palette").hidden = true; };
function commands() {
  return [
    { label: tr("Browse all courses"), ic: "search", run: () => go("#/find") },
    { label: tr("Get course suggestions"), ic: "sparkle", run: () => go("#/advisor") },
    { label: tr("Saved courses"), ic: "heart", run: () => go("#/saved") },
    { label: tr("Plan checks"), ic: "flag", run: () => go("#/checks") },
    { label: tr("Compare courses"), ic: "compare", run: () => go("#/compare") },
    { label: tr("Fill recommended plan"), ic: "layers", run: fillRecommended },
    { label: tr("Plan settings"), ic: "gear", run: () => setTimeout(openSetup, 0) },
    { label: tr("Export plan"), ic: "download", run: exportPlan },
    { label: LANG === "zh" ? "Switch to English" : "切换到中文", ic: "globe", run: () => setLang(LANG === "zh" ? "en" : "zh") },
  ];
}
function renderPalette() {
  const words = searchWords($("#pal-q").value);
  const have = planCodes();
  let courses = [];
  if (words.length) courses = CATALOG.courses.map((c) => [c, matchScore(c, words) + (c.career === "Undergraduate" ? 1 : 0)]).filter((x) => x[1] > 1).sort((a, b) => b[1] - a[1]).slice(0, 8).map((x) => x[0].code);
  else courses = saved.slice(0, 5);
  const cmds = commands().filter((c) => !words.length || words.every((w) => c.label.toLowerCase().includes(w)));
  palItems = [...courses.map((code) => ({ code, run: () => go(`#/course/${encodeURIComponent(code)}`) })), ...cmds];
  palIndex = Math.min(palIndex, Math.max(0, palItems.length - 1));
  const list = $("#pal-list");
  const item = (it, i) => h("li", { role: "option", class: `pal-item ${i === palIndex ? "on" : ""}`, "aria-selected": String(i === palIndex), style: it.code ? hueStyle(it.code) : null,
    onmousemove: () => { if (palIndex !== i) { palIndex = i; markPal(); } }, onclick: () => { closePalette(); it.run(); } },
    it.code ? [h("span", { class: "row-code" }, it.code), h("span", { class: "pal-title" }, titleOf(it.code) ?? ""), h("span", { class: `st ${statusOf(it.code, have).kind}` }, h("i", {}), statusOf(it.code, have).text)]
      : [icon(it.ic), h("span", { class: "pal-title" }, it.label)]);
  const kids = [];
  if (courses.length) kids.push(h("li", { class: "pal-group" }, words.length ? tr("Courses") : tr("Saved")), ...courses.map((_, i) => item(palItems[i], i)));
  if (cmds.length) kids.push(h("li", { class: "pal-group" }, tr("Actions")), ...cmds.map((_, j) => item(palItems[courses.length + j], courses.length + j)));
  if (!kids.length) kids.push(h("li", { class: "pal-none" }, tr("No matches. Try a course code like CSC3100.")));
  list.replaceChildren(...kids);
  $("#pal-count").textContent = words.length ? tr("{n} courses match", { n: CATALOG.courses.filter((c) => matchScore(c, words) > 0).length }) : "";
}
function markPal() {
  $$(".pal-item").forEach((el, i) => { el.classList.toggle("on", i === palIndex); el.setAttribute("aria-selected", String(i === palIndex)); });
  $(".pal-item.on")?.scrollIntoView({ block: "nearest" });
}
$("#pal-q").addEventListener("input", () => { palIndex = 0; renderPalette(); });
$("#pal-q").addEventListener("keydown", (e) => {
  if (e.key === "ArrowDown") { e.preventDefault(); palIndex = Math.min(palItems.length - 1, palIndex + 1); markPal(); }
  else if (e.key === "ArrowUp") { e.preventDefault(); palIndex = Math.max(0, palIndex - 1); markPal(); }
  else if (e.key === "Enter") { e.preventDefault(); const it = palItems[palIndex]; if (it) { closePalette(); it.run(); } }
});
$("#palette").addEventListener("click", (e) => { if (e.target === $("#palette")) closePalette(); });
$("#palette-open").addEventListener("click", () => openPalette());

// ================================================================ keyboard
document.addEventListener("keydown", (e) => {
  const typing = e.target.closest?.("input, textarea, select, [contenteditable]");
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); $("#palette").hidden ? openPalette() : closePalette(); return; }
  if (e.key === "Escape") {
    if (!$("#palette").hidden) { closePalette(); return; }
    if ($$(".pop").some((p) => !p.hidden)) { closePops(); return; }
    if (!$("#compare").hidden) { history.length > 1 ? history.back() : go("#/"); return; }
    if (drawer.mode) { closeDrawer(); return; }
  }
  if (typing) return;
  if (e.key === "/") { e.preventDefault(); openPalette(); }
});

// ================================================================ start
window.addEventListener("hashchange", route);
window.addEventListener("resize", closePops);
$("#board-wrap").addEventListener("scroll", closePops, { passive: true });
render();
route();

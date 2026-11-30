import { EXEMPTABLE, SUMMER_FREE_UNITS, UNIVERSITY_CORE, activeSummers, blockPool, canonical, checkPlan, entryLabel, evaluate, evaluateScheme, exemptCodes, isCoreCode, patternToPlan, placeholderOptions, schemePattern, summerOrder, termName, unitsOf, variantOf } from "./rules.js";
import { initAdvisor } from "./advisor-ui.js";
import { initInsights } from "./insights.js";
import { LANG, setLang, summerLong, termLong, tr, translateTree } from "./i18n.js";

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
  for (const kid of kids.flat()) if (kid != null && kid !== false) el.append(kid instanceof Node ? kid : document.createTextNode(String(kid)));
  return el;
};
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

// ---------- language ----------
document.documentElement.lang = LANG === "zh" ? "zh-CN" : "en";
translateTree(document.body);
$("#lang-label").textContent = LANG === "zh" ? "English" : "中文";
$("#lang-toggle").addEventListener("click", () => setLang(LANG === "zh" ? "en" : "zh"));

async function api(url) {
  const r = await fetch(url, { credentials: "same-origin" });
  if (r.status === 401) { location.replace("/login.html"); throw new Error("login required"); }
  if (!r.ok) throw new Error(`${url}: ${r.status}`);
  return r.json();
}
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
const C = DATA.courses; // AI-scheme courses (roles, profiles, offerings)
const CAT = Object.fromEntries(CATALOG.courses.map((c) => [c.code, c])); // every SIS course
S.catalog_units = Object.fromEntries(CATALOG.courses.map((c) => [c.code, typeof c.units === "number" ? c.units : 3]));
const titleOf = (code) => C[code]?.title ?? CAT[code]?.title ?? C[canonical(S, code)]?.title;

if (ME.auth) {
  $("#who").textContent = ME.email;
  $("#who-wrap").hidden = false;
  $("#logout").addEventListener("click", logout);
}
async function logout() { await fetch("/api/auth/logout", { method: "POST" }); location.replace("/login.html"); }
const STREAMS = { none: tr("No stream"), theory: "AI Theory and Technology", embodied: "Embodied AI", science: "AI for Science", business: "AI for Business" };
const CATS = {
  school: [tr("School Package"), "--c-school"], major: [tr("Major Required"), "--c-major"], core5: [tr("Core AIE elective"), "--c-core5"],
  theory: ["Theory & Tech", "--c-theory"], embodied: ["Embodied AI", "--c-embodied"], science: ["AI for Science", "--c-science"],
  business: ["AI for Business", "--c-business"], other: [tr("Several streams"), "--c-other"], uni: [tr("University Core"), "--c-uni"],
};
const css = (v) => getComputedStyle(document.documentElement).getPropertyValue(v).trim();

const label = (code) => `${code} ${titleOf(code) ?? ""}`;
const termOfIndex = (t) => (t % 2 === 0 ? 1 : 2);
const unitsLabel = (n) => (Number(n) === 1 ? tr("1 unit") : tr("{n} units", { n }));
const offeredText = (usual) => usual.map((t) => (t === 3 ? tr("Summer") : `T${t}`)).join(" / ");

$("#generated").textContent = tr("Data from SIS, {date} · {n} courses", { date: CATALOG.snapshot, n: CATALOG.count });
$("#brand").title = tr("SIS snapshot {date}", { date: CATALOG.snapshot });
let toastTimer;
function toast(text) {
  const el = $("#toast");
  el.textContent = text;
  el.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.remove("show"), 2400);
}
const emptyState = (ic, title, text, ...extra) => h("div", { class: "empty-state" }, h("div", { class: "empty-icon" }, icon(ic)), h("h2", {}, title), text ? h("p", { class: "muted" }, text) : null, ...extra);
const courseLink = (code) => h("a", { href: `#/course/${encodeURIComponent(code)}`, "data-peek": code }, code);

// ---------- subject colours: one hue per subject, used on every card, list and badge ----------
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

// ---------- prerequisites, edges ----------
// Official SIS rules for every course in the catalogue.
const pick = (key) => Object.fromEntries(CATALOG.courses.filter((c) => c[key].length).map((c) => [c.code, c[key]]));
const PREREQS = pick("prereq");
const RULES = { prereqs: PREREQS, coreqs: pick("coreq"), exclusions: pick("exclusion") };
function allEdges() {
  const edges = [];
  for (const [code, groups] of Object.entries(PREREQS))
    for (const alts of groups) for (const p of alts) if (C[p]) edges.push({ from: p, to: code, type: alts.length > 1 ? "prereq-alt" : "prereq" });
  for (const item of S.school_package.all)
    if (Array.isArray(item)) for (let i = 1; i < item.length; i++) edges.push({ from: item[0], to: item[i], type: "alternative" });
  for (const e of DATA.edges || []) if (C[e.from] && C[e.to]) edges.push(e);
  return edges;
}
const EDGES = allEdges();

// ---------- saved courses and compare ----------
const anyCourse = (code) => !!(C[code] && !C[code].slot) || !!CAT[code];
let saved = store.get("cx-saved", []).filter(anyCourse);
const isSaved = (code) => saved.includes(code);
function savedCount() { for (const el of [$("#saved-count"), ...$$(".saved-n")]) { el.textContent = saved.length; el.hidden = !saved.length; } }
function toggleSave(code) {
  const on = !isSaved(code);
  saved = on ? [code, ...saved] : saved.filter((x) => x !== code);
  store.set("cx-saved", saved);
  savedCount();
  toast(on ? tr("Saved {code}", { code }) : tr("Removed {code} from saved", { code }));
  if (current.view === "saved") renderSaved();
  if (current.view === "planner" && shelfMode === "saved") renderShelf();
}
savedCount();
function heartBtn(code, { withLabel = false } = {}) {
  const text = h("span", {});
  const b = h("button", { type: "button", class: withLabel ? "ghost heart" : "icon-btn heart", onclick: (e) => { e.stopPropagation(); toggleSave(code); sync(); } }, icon("heart"), withLabel ? text : null);
  function sync() {
    const on = isSaved(code);
    b.classList.toggle("on", on);
    b.setAttribute("aria-pressed", String(on));
    b.title = on ? tr("Remove from saved") : tr("Save");
    b.setAttribute("aria-label", b.title);
    text.textContent = on ? tr("Saved") : tr("Save");
  }
  sync();
  return b;
}

let compare = store.get("cx-compare", ["AIE3010", "DDA4220"]).filter(anyCourse);
function addToCompare(code) { if (!compare.includes(code)) compare = [...compare, code].slice(-4); store.set("cx-compare", compare); compareCount(); }
function compareCount() { for (const el of $$(".compare-n")) { el.textContent = compare.length; el.hidden = !compare.length; } }
compareCount();

// ---------- routing ----------
const ROUTES = { home: "home", courses: "catalogue", course: "course", plan: "planner", advisor: "advisor", saved: "saved", compare: "compare", about: "about", insights: "insights" };
const VIEW_ROUTE = Object.fromEntries(Object.entries(ROUTES).map(([r, v]) => [v, r]));
const current = { view: null, arg: "" };
let navDepth = 0;
function showView(name) { location.hash = `#/${VIEW_ROUTE[name] || name}`; }
function openCourse(code) { closeTermMenu(); location.hash = `#/course/${encodeURIComponent(code)}`; }
function goBack() { if (navDepth > 0) history.back(); else location.hash = "#/courses"; }
function route() {
  const m = /^#\/([^/]*)\/?(.*)$/.exec(location.hash) || [];
  const r = ROUTES[m[1]] ? m[1] : "home";
  activate(ROUTES[r], decodeURIComponent(m[2] || ""));
  if (r !== "course") store.set("cx-route", r);
}
function activate(view, arg) {
  closeTermMenu();
  const changed = current.view !== view || current.arg !== arg;
  current.view = view;
  current.arg = arg;
  $("#boot")?.remove();
  const navRoute = view === "course" ? "courses" : view === "compare" ? "saved" : VIEW_ROUTE[view];
  for (const a of $$(".nav[data-route]")) {
    if (a.dataset.route === navRoute) a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  }
  for (const v of $$(".view")) v.classList.toggle("active", v.id === `view-${view}`);
  if (changed) { $(`#view-${view}`).scrollTop = 0; if (innerWidth <= 760) window.scrollTo(0, 0); }
  rerender();
  const titles = { home: tr("Home"), catalogue: tr("Courses"), planner: tr("My plan"), advisor: tr("Advisor"), saved: tr("Saved"), compare: tr("Compare"), about: tr("About"), insights: tr("Insights") };
  document.title = `${view === "course" ? arg : titles[view]} · CUHK-SZ Course Explorer`;
}
function rerender() {
  const v = current.view;
  if (v === "home") renderHome();
  else if (v === "catalogue") renderCatalogue();
  else if (v === "course") renderCoursePage(current.arg);
  else if (v === "planner") renderPlanner();
  else if (v === "saved") renderSaved();
  else if (v === "compare") renderCompare();
  else if (v === "about") renderAbout();
  else if (v === "insights") INSIGHTS.render($("#insights"), current.arg);
}

// ---------- attribution and About ----------
// The competition's official attribution, word for word in both languages (rule 5). Never passed through tr().
const attribution = () => h("div", { class: "attribution", lang: "zh-CN" },
  h("p", {}, h("b", {}, "2026 AI Vibe Coding 大赛"), h("br"), "主办单位｜香港中文大学（深圳）人文社科学院跨文化交流学科部"),
  h("p", { lang: "en" }, h("b", {}, "2026 AI Vibe Coding Competition"), h("br"), "Presented by the Division of Intercultural Communication", h("br"),
    "School of Humanities and Social Science", h("br"), "The Chinese University of Hong Kong, Shenzhen"));
function renderAbout() {
  const root = $("#about");
  const part = (title, ...body) => h("section", { class: "panel about-part" }, h("h2", {}, title), ...body);
  root.replaceChildren(
    h("h1", {}, tr("About")),
    h("section", { class: "panel about-attrib" }, attribution()),
    part(tr("What this is"), h("p", {}, tr("A student project that helps CUHK-Shenzhen undergraduates plan their courses: search every course, check a 4-year plan against the study scheme, and get suggestions for next term."))),
    part(tr("Not an official service"), h("p", {}, tr("This site is not run by CUHK-Shenzhen or by the competition organiser. Course data comes from SIS and the registry and may be out of date: always check SIS before you enrol."))),
    part(tr("How it was built"), h("p", {}, tr("Built through natural-language conversations with Claude Code, an AI coding assistant by Anthropic. The advisor can use DeepSeek to review its picks and to chat. The site is hosted on Render, and login emails are sent with Brevo."))),
    part(tr("Your data"), h("p", {}, tr("Your plan, saved courses and settings stay in this browser. The server has no user database: your email is used only to sign you in and to limit AI requests per day."))),
    part(tr("Source code"), h("p", {}, h("a", { href: "https://github.com/rrr090/cuhksz-course-explorer", target: "_blank", rel: "noopener" }, "github.com/rrr090/cuhksz-course-explorer ↗"))));
}
window.addEventListener("hashchange", () => { navDepth++; route(); });

// ---------- datalist: every SIS course, plus the AI scheme's generic slots (CHI1000, FREE, GEA...) ----------
{
  const codes = new Set([...CATALOG.courses.map((c) => c.code), ...Object.keys(C).filter((c) => !C[c].slot || C[c].repeatable)]);
  $("#course-options").append(...[...codes].sort().map((c) => h("option", { value: `${c} — ${titleOf(c) ?? ""}` })));
}
const parseCode = (text) => (text || "").trim().split(/\s|—/)[0].toUpperCase();

// ---------- term picker (one shared popover) ----------
const termMenu = $("#term-menu");
function openTermMenu(anchor, code) {
  termMenu.innerHTML = "";
  termMenu.classList.remove("slot-pick");
  termMenu.append(h("div", { class: "pop-title" }, tr("Add {code} to", { code })));
  const n = plan.terms.length;
  for (let y = 0; y * 2 < n; y++) {
    termMenu.append(h("div", { class: "yr" }, tr("Year {n}", { n: y + 1 })));
    const keys = [y * 2, y * 2 + 1].filter((i) => i < n);
    if (plan.summer && y < plan.summers.length) keys.push(`s${y}`);
    for (const k of keys) {
      const o = colOrder(k);
      const when = o === plan.now ? ` · ${tr("next")}` : o < plan.now ? ` · ${tr("done")}` : "";
      termMenu.append(h("button", { type: "button", role: "menuitem", class: o === plan.now ? "next" : o < plan.now ? "past" : "", onclick: () => { closeTermMenu(); addToPlan(code, k); } },
        h("span", {}, (isSummerKey(k) ? tr("Summer") : tr("Term {n}", { n: (k % 2) + 1 })) + when), h("span", { class: "muted small" }, unitsLabel(colUnits(k)))));
    }
  }
  placeMenu(anchor);
  (termMenu.querySelector("button.next") || termMenu.querySelector("button"))?.focus({ preventScroll: true });
}
function placeMenu(anchor, alignLeft = false) {
  termMenu.hidden = false;
  const r = anchor.getBoundingClientRect();
  const mw = termMenu.offsetWidth, mh = termMenu.offsetHeight;
  let top = r.bottom + 6;
  if (top + mh > innerHeight - 8) top = Math.max(8, r.top - mh - 6);
  termMenu.style.left = `${Math.max(8, Math.min(alignLeft ? r.left : r.right - mw, innerWidth - mw - 8))}px`;
  termMenu.style.top = `${top}px`;
}
function closeTermMenu() { termMenu.hidden = true; }
const typingInMenu = () => termMenu.contains(document.activeElement) && document.activeElement.matches("input");
document.addEventListener("pointerdown", (e) => { if (!termMenu.hidden && !termMenu.contains(e.target)) closeTermMenu(); }, true);
document.addEventListener("scroll", (e) => { if (!termMenu.contains(e.target) && !typingInMenu()) closeTermMenu(); }, true);
window.addEventListener("resize", () => { if (!typingInMenu()) closeTermMenu(); });

// Course picker in the shared popover: the few best fits first, a search box for the rest. Used for
// elective slots, "+ Add course" in a term and Compare, instead of the browser's own dropdown,
// which listed every course at once.
const SLOT_SHOW = 6;
const needsText = (miss) => tr("Needs first: {x}", { x: miss.map((a) => a.join(` ${tr("or")} `)).join("; ") });
function openCoursePicker(anchor, { title, ranked = [], search, onPick, noteFor = () => null, caption = "", emptyHint = "", placeholder = tr("Search by code, title or topic") }) {
  const input = h("input", { type: "search", class: "slot-search", placeholder, "aria-label": placeholder });
  const list = h("div", { class: "slot-list", role: "listbox" });
  const item = (code) => {
    const note = noteFor(code);
    return h("button", { type: "button", role: "option", class: "slot-opt", onclick: () => { closeTermMenu(); onPick(code); } },
      h("span", { class: "slot-opt-code" }, code), h("span", { class: "slot-opt-title" }, titleOf(code) || ""),
      note ? h("span", { class: `slot-opt-note ${note.kind || "warn"}` }, note.text) : null);
  };
  function draw() {
    const words = searchWords(input.value);
    const hits = words.length ? search(words) : ranked;
    const shown = hits.slice(0, words.length ? 30 : SLOT_SHOW);
    list.replaceChildren(...(caption && !words.length && shown.length ? [h("p", { class: "slot-caption" }, caption)] : []), ...shown.map(item));
    if (!hits.length) list.append(h("p", { class: "muted small slot-more" }, words.length || !emptyHint ? tr("No courses found") : emptyHint));
    else if (hits.length > shown.length) list.append(h("p", { class: "muted small slot-more" }, tr("+{n} more: type to search", { n: hits.length - shown.length })));
  }
  input.addEventListener("input", draw);
  input.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); list.querySelector(".slot-opt")?.click(); } });
  termMenu.innerHTML = "";
  termMenu.classList.add("slot-pick");
  termMenu.append(h("div", { class: "pop-title" }, title), input, list);
  draw();
  placeMenu(anchor, true);
  if (matchMedia("(hover: hover)").matches) input.focus({ preventScroll: true }); // no keyboard pop-up on phones
}
// Every undergraduate course plus the AI scheme's own codes (FREE and the like), best match first.
const PICK_EXTRA = Object.keys(C).filter((c) => (!C[c].slot || C[c].repeatable) && !CAT[c]);
function searchAll(words) {
  const hits = CATALOG.courses.filter((c) => c.career === "Undergraduate").map((c) => [c.code, matchScore(c, words)]).filter(([, s]) => s);
  for (const code of PICK_EXTRA) { const s = `${code} ${titleOf(code) || ""}`.toLowerCase(); if (words.every((w) => s.includes(w))) hits.push([code, 5]); }
  return hits.sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0])).map(([c]) => c);
}
// Elective slot: a slot can accept 70+ courses. Order: prerequisites met by that term, then runs
// in this term, then not a catch-all course, then lower level.
function openSlotPicker(anchor, t, i, name, opts) {
  const before = codesBefore(t);
  const unmet = (c) => unmetPrereqs(c, before);
  const generic = (c) => /independent study|special topics|directed (study|reading)/i.test(titleOf(c) || "");
  const score = (c) => (unmet(c).length ? 4 : 0) + (runsIn(c, t) ? 0 : 2) + (generic(c) ? 1 : 0);
  const ranked = [...opts].sort((a, b) => score(a) - score(b) || (CAT[a]?.level || 0) - (CAT[b]?.level || 0) || a.localeCompare(b));
  openCoursePicker(anchor, { title: name, ranked, placeholder: tr("Search {n} courses", { n: opts.length }),
    search: (words) => ranked.filter((c) => { const s = `${c} ${titleOf(c) || ""}`.toLowerCase(); return words.every((w) => s.includes(w)); }),
    onPick: (code) => { colList(t)[i] = code; savePlan(); renderPlanner(); },
    noteFor: (c) => { const miss = unmet(c); return miss.length ? { text: needsText(miss) } : null; } });
}
// "+ Add course" in a term: courses of your major that fit this term first, then search everything.
function openAddPicker(anchor, k) {
  const before = codesBefore(k), have = planCodes(), summer = isSummerKey(k);
  const unmet = (c) => unmetPrereqs(c, before);
  // Few courses run in summer: there, suggest only those that have run in a summer session before.
  const fitsThen = (c) => (summer ? (courseOf(c)?.offerings?.usual_terms || []).includes(3) : runsIn(c, k));
  const fits = Object.keys(majorBlocks()).filter((c) => CAT[c] && !covered(c) && !unmet(c).length && fitsThen(c))
    .sort((a, b) => (CAT[a].level || 0) - (CAT[b].level || 0) || a.localeCompare(b));
  openCoursePicker(anchor, { title: tr("Add to {term}", { term: colLong(k) }), ranked: fits, search: searchAll,
    caption: summer ? tr("Have run in a summer session before") : tr("Fit this term: prerequisites met, usually offered then"), emptyHint: tr("Type a code, title or topic"),
    onPick: (code) => addToPlan(code, k),
    noteFor: (c) => {
      if (have.has(c)) return { kind: "muted", text: tr("Already in your plan") };
      const miss = unmet(c);
      if (miss.length) return { text: needsText(miss) };
      const usual = courseOf(c)?.offerings?.usual_terms || [];
      return usual.length && !runsIn(c, k) ? { text: tr("Usually runs in {x}", { x: offeredText(usual) }) } : null;
    } });
}
document.addEventListener("keydown", (e) => { if (e.key === "Escape") { closeTermMenu(); closeMenus(); } });
// "/" jumps to search: the shelf search in My plan, the course search everywhere else.
document.addEventListener("keydown", (e) => {
  if (e.key !== "/" || e.ctrlKey || e.metaKey || e.altKey || e.target.closest?.("input, textarea, select, [contenteditable]")) return;
  e.preventDefault();
  if (current.view === "planner") { if (!shelfOpen) $("#shelf-toggle").click(); $("#shelf-search").focus(); return; }
  if (current.view !== "catalogue") showView("catalogue");
  setTimeout(() => $("#cat-search").focus(), 30);
});

// ---------- search and eligibility ----------
const CAT_TEXT = Object.fromEntries(CATALOG.courses.map((c) => [c.code, `${c.code} ${c.title} ${c.subject_name} ${c.desc}`.toLowerCase()]));
// Every word must match somewhere; code hits beat title hits beat description hits.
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

// Smart search (server: DeepSeek rewrites the words into topic keywords, BM25 ranks). Off unless the server has a model.
const SMART = {};  // query -> {rank: Map(code -> score), note} once answered; a Promise while waiting
let smartTimer;
$("#cat-smart-wrap").hidden = !ME.advisor;
$("#cat-smart").checked = !!ME.advisor && store.get("cx-smart", false);
function smartScore(q) {
  const key = q.trim().toLowerCase().replace(/\s+/g, " ");
  const got = SMART[key];
  if (got && !(got instanceof Promise)) return got;
  if (!got) {
    clearTimeout(smartTimer);
    smartTimer = setTimeout(() => {
      SMART[key] = api(`/api/search?smart=1&limit=200&q=${encodeURIComponent(q)}`).then((r) => {
        const n = r.hits.length;
        SMART[key] = { rank: new Map(r.hits.map((x, i) => [x.code, 1000 + n - i])), smart: r.smart,
          note: r.smart ? tr("Also searched for: {x}", { x: [r.expansion?.en, r.expansion?.zh].filter(Boolean).join(" · ").slice(0, 180) + "…" }) : r.note || "" };
        if (current.view === "catalogue") renderCatalogue();
      }).catch(() => { SMART[key] = { rank: null, note: tr("Smart search did not answer; showing plain search.") }; if (current.view === "catalogue") renderCatalogue(); });
      if (current.view === "catalogue") renderCatalogue();
    }, 450);
  }
  return null;  // still waiting: plain search meanwhile
}
const planCodes = () => new Set([...(plan.done || []), ...exemptCodes(plan), ...plan.terms.flat(), ...activeSummers(plan).flat()]);
const INSIGHTS = initInsights({ h, tr, api, CATALOG, CAT, planCodes, store, refresh: () => rerender() });
const unmetPrereqs = (code, have) => (CAT[code]?.prereq || []).filter((g) => !g.some((x) => have.has(x)));
const meetsPrereqs = (code, have) => !unmetPrereqs(code, have).length;
const prereqText = (groups) => groups.map((g) => (g.length > 1 ? `(${g.join(` ${tr("or")} `)})` : g[0])).join(` ${tr("and")} `);
function statusOf(code, have) {
  if (have.has(code)) return { kind: "in", icon: "check", text: tr("In your plan") };
  if (!CAT[code]) return { kind: "", icon: "book", text: tr("Not in SIS yet") };
  if (!CAT[code].prereq.length) return { kind: "ok", icon: "check", text: tr("No prerequisites") };
  const miss = unmetPrereqs(code, have);
  if (!miss.length) return { kind: "ok", icon: "check", text: tr("You can take it") };
  return { kind: "lock", icon: "lock", text: tr("Needs {x}", { x: prereqText(miss) }) };
}
// Which block of the planner's (generic) major each course counts toward.
function majorBlocks() {
  const G = GS();
  const blockOf = {};
  if (G) for (const b of variantOf(G, plan.variant).blocks) for (const code of blockPool(b, [])) blockOf[code] ??= b.label;
  else if (plan.major === "ai") for (const [code, c] of Object.entries(C)) if (c.roles?.length && !c.slot) blockOf[code] = c.roles[0].label;
  return blockOf;
}

// ---------- course card ----------
function courseCard(code, have, blockOf = {}) {
  const c = CAT[code] || {}, a = C[code];
  const st = statusOf(code, have);
  const units = c.units ?? a?.units;
  const forMajor = blockOf[code];
  const short = st.kind === "ok" ? tr("Can take it") : st.text;
  const card = h("article", { class: "ccard sub", style: hueStyle(code), tabindex: "0", "data-peek": code,
    onclick: () => openCourse(code), onkeydown: (e) => { if (e.key === "Enter" && e.target === card) openCourse(code); } },
    h("div", { class: "ccard-top" }, h("span", { class: "ccard-code", title: c.subject_name || "" }, code), heartBtn(code)),
    h("h3", {}, titleOf(code) || code),
    h("p", { class: "ccard-desc" }, c.desc || a?.sis?.description || a?.profile?.summary || tr("No description in SIS.")),
    h("p", { class: "ccard-meta" }, units != null ? unitsLabel(units) : null, forMajor ? [" · ", h("b", { title: tr("Counts toward: {x}", { x: forMajor }) }, forMajor)] : null),
    h("div", { class: "ccard-foot" },
      h("span", { class: `status ${st.kind}`, title: st.text }, h("i", { class: "sdot" }), h("span", {}, short)),
      h("button", { class: "small soft", type: "button", onclick: (e) => { e.stopPropagation(); openTermMenu(e.currentTarget, code); } }, icon("plus"), tr("Plan"))));
  return card;
}

// ---------- catalogue (every SIS course) ----------
for (const s of CATALOG.schools) $("#cat-school").append(h("option", { value: s }, s));
function fillSubjects() {
  const school = $("#cat-school").value;
  const sel = $("#cat-subject");
  const cur = sel.value;
  sel.innerHTML = "";
  sel.append(h("option", { value: "" }, tr("All subjects")));
  const subs = [...new Set(CATALOG.courses.filter((c) => !school || c.school === school).map((c) => c.subject))].sort();
  for (const s of subs) sel.append(h("option", { value: s, selected: s === cur }, `${s} · ${CATALOG.subjects[s] || ""}`));
}
fillSubjects();

let catShown = 48;
function renderCatalogue() {
  const words = searchWords($("#cat-search").value);
  const school = $("#cat-school").value, subject = $("#cat-subject").value, career = $("#cat-career").value;
  const level = Number($("#cat-level").value) || 0;
  const eligible = $("#cat-eligible").checked, noPrereq = $("#cat-noprereq").checked, withOutline = $("#cat-outline").checked;
  const have = planCodes();
  const smartOn = $("#cat-smart").checked && words.length > 0;
  const smart = smartOn ? smartScore($("#cat-search").value) : null;
  const note = $("#cat-smart-note");
  note.hidden = !smartOn;
  note.textContent = !smartOn ? "" : smart ? smart.note : tr("Smart search is thinking…");
  const rows = [];
  for (const c of CATALOG.courses) {
    if ((school && c.school !== school) || (subject && c.subject !== subject) || (career && c.career !== career)) continue;
    if (level && Math.min(c.level || 0, 5000) !== level) continue;
    if ((noPrereq && c.prereq.length) || (withOutline && !c.outline)) continue;
    if (eligible && (have.has(c.code) || !meetsPrereqs(c.code, have))) continue;
    const plain = matchScore(c, words);
    const s = smart?.rank ? (smart.rank.get(c.code) || 0) + (plain ? 500 + plain : 0) : plain;  // exact word hits stay on top
    if (s) rows.push([c, s]);
  }
  const sort = $("#cat-sort").value;
  const blockOf = majorBlocks();
  rows.sort(sort === "units" ? (a, b) => b[0].units - a[0].units || a[0].code.localeCompare(b[0].code)
    : sort === "code" ? (a, b) => a[0].code.localeCompare(b[0].code)
    : !words.length ? (a, b) => (b[0].code in blockOf) - (a[0].code in blockOf) || (a[0].code in blockOf ? (a[0].level || 0) - (b[0].level || 0) : 0) || a[0].code.localeCompare(b[0].code)
    : (a, b) => b[1] - a[1] || a[0].code.localeCompare(b[0].code));
  $("#cat-count").textContent = rows.length === 1 ? tr("1 course") : tr("{n} courses", { n: rows.length });
  $("#cat-reset").hidden = !(words.length || school || subject || level || career !== "Undergraduate" || eligible || noPrereq || withOutline);
  const nFilters = [school, subject, level, career !== "Undergraduate", noPrereq, withOutline, sort !== "relevance"].filter(Boolean).length;
  $("#cat-filter-n").textContent = nFilters;
  $("#cat-filter-n").hidden = !nFilters;
  const list = $("#cat-list");
  list.innerHTML = "";
  for (const [c] of rows.slice(0, catShown)) list.append(courseCard(c.code, have, blockOf));
  if (!rows.length) list.append(emptyState("search", tr("No courses found"), tr("Try fewer words or clear the filters.")));
  $("#cat-more").hidden = rows.length <= catShown;
}
const catReset = () => { catShown = 48; renderCatalogue(); };
$("#cat-search").addEventListener("input", catReset);
$("#cat-school").addEventListener("change", () => { fillSubjects(); catReset(); });
for (const id of ["#cat-subject", "#cat-career", "#cat-sort", "#cat-eligible", "#cat-noprereq", "#cat-outline", "#cat-level"]) $(id).addEventListener("change", catReset);
$("#cat-smart").addEventListener("change", (e) => { store.set("cx-smart", e.target.checked); catReset(); });
$("#cat-reset").addEventListener("click", () => {
  $("#cat-search").value = ""; $("#cat-school").value = ""; fillSubjects(); $("#cat-subject").value = ""; $("#cat-level").value = "";
  $("#cat-career").value = "Undergraduate"; $("#cat-sort").value = "relevance";
  for (const id of ["#cat-eligible", "#cat-noprereq", "#cat-outline"]) $(id).checked = false;
  catReset();
});
$("#cat-more").addEventListener("click", () => { catShown += 48; renderCatalogue(); });

// ---------- course page ----------
function prereqChips(list, caption) {
  if (!list.length) return [];
  const groups = [];
  for (const x of list) { const last = groups[groups.length - 1]; if (x.note?.startsWith("one of") && last?.note === x.note) last.codes.push(x.code); else groups.push({ note: x.note, codes: [x.code], kind: x.kind }); }
  return [h("p", { class: "sub-label" }, caption), h("div", { class: "chips" }, groups.map((g) => h("span", { class: `chip ${g.kind === "official" ? "" : "inferred"}`, title: g.kind },
    ...g.codes.flatMap((k, i) => [i ? ` ${tr("or")} ` : "", courseLink(k)]))))];
}
const groupChips = (groups) => groups.flatMap((g) => g.map((code) => ({ code, kind: "official", note: g.length > 1 ? "one of " + g.join(" / ") : "" })));
const unlocksOf = (code) => Object.entries(PREREQS).filter(([, groups]) => groups.some((alts) => alts.includes(code))).map(([k]) => k);
const FULL = {};
const FULL_DONE = new Set();
async function fullCourse(code) {
  const r = await (FULL[code] ??= api(`/api/course/${encodeURIComponent(code)}`).catch(() => null));
  FULL_DONE.add(code);
  return r;
}
const ASSESS_COLORS = ["--accent", "--c-theory", "--c-core5", "--c-science", "--c-business", "--c-school", "--c-embodied", "--c-other"];
function assessmentBar(items) {
  const parts = items.map((a) => ({ name: a.name, w: Number(String(a.weight).replace(/[^\d.]/g, "")) || 0 })).filter((x) => x.w > 0);
  if (!parts.length) return h("p", {}, items.map((a) => `${a.name} ${a.weight}`).join(" · "));
  const total = parts.reduce((s, x) => s + x.w, 0);
  return [h("div", { class: "assess" }, parts.map((x, i) => h("i", { style: `width:${(x.w / total) * 100}%; background: var(${ASSESS_COLORS[i % ASSESS_COLORS.length]})`, title: `${x.name} ${x.w}%` }))),
    h("div", { class: "assess-legend" }, parts.map((x, i) => h("span", { style: `--dot: var(${ASSESS_COLORS[i % ASSESS_COLORS.length]})` }, `${x.name} `, h("b", {}, `${x.w}%`))))];
}

let courseToken = 0;
async function renderCoursePage(code) {
  const root = $("#course-page");
  const my = ++courseToken;
  const a = C[code] && !C[code].slot ? C[code] : null;
  const cat = CAT[code];
  const crumb = h("div", { class: "crumb" }, h("button", { type: "button", onclick: goBack }, icon("back"), tr("Back")));
  if (!a && !cat) { root.replaceChildren(crumb, emptyState("search", tr("Course not found"), tr("No course with the code {code}.", { code }))); return; }
  if (cat && !FULL_DONE.has(code))
    root.replaceChildren(crumb, h("div", { class: "course-hero sub", style: hueStyle(code) }, h("span", { class: "ccard-code" }, code), h("h1", {}, titleOf(code))),
      h("div", { class: "skeleton", style: "width:72%" }), h("div", { class: "skeleton", style: "width:55%" }), h("div", { class: "skeleton", style: "width:64%" }));
  const full = cat ? await fullCourse(code) : null;
  if (my !== courseToken) return;
  const sis = a?.sis || full; // the official SIS record
  const meta = full || cat || {};
  const p = a?.profile || {};
  const o = sis?.outline || {};
  const have = planCodes();
  const title = a?.title || meta.title || code;
  const units = a?.units ?? meta.units;
  const level = a?.level ?? meta.level;
  const section = (heading, ...kids) => { const real = kids.flat().filter(Boolean); return real.length ? h("section", {}, h("h2", {}, heading), ...real) : null; };
  const roleColor = (r) => css(CATS[r.stream || ({ school_package: "school", major_required: "major", core_elective: "core5", university_core: "uni" }[r.group] || "other")][1]);

  const hero = h("div", { class: "course-hero sub", style: hueStyle(code) },
    h("span", { class: "hero-mark", "aria-hidden": "true" }, code),
    h("span", { class: "ccard-code" }, code),
    h("h1", {}, title),
    a?.title_zh ? h("p", { class: "sub" }, a.title_zh) : null,
    h("p", { class: "hero-meta" }, [units != null ? unitsLabel(units) : null, level ? tr("{n}-level", { n: level }) : null, meta.subject_name,
      meta.career && meta.career !== "Undergraduate" ? meta.career : null].filter(Boolean).join(" · ")),
    a?.roles?.length ? h("div", { class: "chips", style: "margin-top:10px" }, a.roles.map((r) => h("span", { class: "chip", style: `border-color: ${roleColor(r)}` }, r.label))) : null,
    h("div", { class: "hero-actions" },
      h("button", { type: "button", onclick: (e) => openTermMenu(e.currentTarget, code) }, icon("plus"), tr("Add to plan")),
      heartBtn(code, { withLabel: true }),
      h("button", { class: "ghost", type: "button", onclick: () => { addToCompare(code); showView("compare"); } }, icon("compare"), tr("Compare"))));

  // Side: can I take it, plus the facts.
  const st = statusOf(code, have);
  const groups = sis?.prereq || [];
  const usual = a?.offerings?.usual_terms || [];
  const facts = [
    [tr("School"), meta.school],
    [tr("Grading"), meta.grading], [tr("Language"), meta.language], [tr("Components"), meta.components?.join(", ")],
    [tr("Usually offered"), a?.offerings ? (a.offerings.runs.length ? offeredText(usual) : tr("Not run yet")) : null],
    [tr("Last ran"), a?.offerings?.runs?.length ? a.offerings.runs.slice(-3).map((r) => r.label).join(", ") : null],
  ].filter(([, v]) => v != null && v !== "");
  const side = h("aside", { class: "course-side" },
    h("div", { class: `can-take ${st.kind}` },
      h("div", { class: `status ${st.kind}` }, icon(st.icon), h("span", {}, st.kind === "lock" ? tr("Not yet") : st.text)),
      h("p", {}, st.kind === "lock" ? tr("With the courses in your plan, you still need:") : st.kind === "in" ? tr("This course is already in your plan.")
        : !sis ? tr("SIS does not list this course yet, so there is no prerequisite data.") : groups.length ? tr("Your plan covers the prerequisites.") : tr("SIS lists no prerequisite.")),
      groups.length ? h("ul", { class: "req-list" }, groups.map((g) => {
        const met = g.some((x) => have.has(x));
        return h("li", {}, h("span", { class: met ? "met" : "unmet" }, icon(met ? "check" : "lock")), h("span", {}, ...g.flatMap((k, i) => [i ? ` ${tr("or")} ` : "", courseLink(k)])));
      })) : null),
    facts.length ? h("div", { class: "panel" }, h("dl", { class: "facts" }, facts.flatMap(([k, v]) => [h("dt", {}, k), h("dd", {}, String(v))]))) : null);

  const similar = a ? EDGES.filter((e) => e.type === "similar" && (e.from === code || e.to === code)).map((e) => [e.from === code ? e.to : e.from, e.weight]).sort((x, y) => y[1] - x[1]) : [];
  const unlocks = unlocksOf(code);
  const recommended = (p.prereqs || []).filter((x) => x.kind === "recommended");
  const assessment = o.assessment?.length ? o.assessment.map((x) => ({ name: x.component, weight: x.weight })) : (p.assessment || []).map((x) => ({ name: x.item, weight: x.weight }));
  const books = [
    ...(o.readings || []).map((b) => h("li", {}, b.title, b.author ? h("span", { class: "muted" }, ` — ${b.author}`) : null, b.type ? h("span", { class: "muted" }, ` (${b.type.toLowerCase()})`) : null)),
    ...(p.textbooks || []).map((b) => h("li", {}, typeof b === "string" ? b : b.title, h("span", { class: "muted" }, ` (${tr("syllabus")})`))),
    ...(a?.guide?.books || []).map((b) => h("li", {}, b.library_url ? h("a", { href: b.library_url, target: "_blank", rel: "noopener" }, b.title) : b.title, h("span", { class: "muted" }, ` (${tr("library")})`))),
  ];
  const main = h("div", { class: "course-main" },
    section(tr("About this course"),
      sis?.description ? h("p", {}, sis.description) : null,
      sis?.description_zh ? h("details", {}, h("summary", {}, "中文简介"), h("p", { style: "margin-top:8px" }, sis.description_zh)) : null,
      p.summary && !sis?.description ? h("p", {}, p.summary) : null,
      a?.guide?.title_mismatch ? h("p", { class: "note" }, tr("The library guide for this code has a different title (\"{x}\"), so treat it as a hint.", { x: a.guide.listed_title })) : null,
      !p.summary && !sis?.description ? h("p", { class: "muted" }, tr("No description in SIS.")) : null,
      a?.guide?.url ? h("p", { class: "small" }, h("a", { href: a.guide.url, target: "_blank", rel: "noopener" }, tr("Library course guide"), " ↗")) : null),
    section(tr("Topics"), p.topics?.length ? h("div", { class: "chips" }, p.topics.map((x) => h("span", { class: "chip" }, x))) : null),
    section(tr("Prerequisites"),
      ...prereqChips(groupChips(groups), tr("Needed first (official SIS rule, checked by the planner):")),
      sis && !groups.length ? h("p", { class: "muted" }, tr("SIS lists no prerequisite.")) : null,
      !sis ? h("p", { class: "muted" }, tr("SIS does not list this course yet, so there is no prerequisite data.")) : null,
      ...(sis?.coreq?.length ? prereqChips(groupChips(sis.coreq), tr("Corequisite (same term or earlier):")) : []),
      ...(sis?.exclusion?.length ? prereqChips(sis.exclusion.map((k) => ({ code: k, kind: "official", note: "" })), tr("Excluded (SIS allows only one of these with this course):")) : []),
      ...prereqChips(recommended, tr("Helpful background (not checked):")),
      sis?.requirement ? h("details", { style: "margin-top:10px" }, h("summary", {}, tr("SIS wording")), h("pre", { class: "small", style: "white-space:pre-wrap" }, sis.requirement),
        sis.check?.length ? h("p", { class: "note" }, tr("Parsed with doubts: {x}", { x: sis.check.join("; ") })) : null) : null,
      sis?.notes?.length ? h("p", { class: "muted small" }, sis.notes.join(" ")) : null,
      sis?.overridden?.length ? h("p", { class: "note" }, sis.overridden.join(". ")) : null),
    section(tr("Opens the way to"), unlocks.length ? h("div", { class: "chips" }, unlocks.slice(0, 40).map((k) => h("a", { class: "chip link", href: `#/course/${encodeURIComponent(k)}` }, k))) : null),
    section(tr("What it's like"),
      p.intensity ? [h("p", { class: "sub-label" }, tr("Intensity (1-5)")), ...Object.entries(p.intensity).map(([k, v]) => h("div", { class: "bar" }, k, h("div", {}, h("i", { style: `width:${(v / 5) * 100}%` })), v))] : null,
      assessment.length ? [h("p", { class: "sub-label" }, tr("Assessment")), assessmentBar(assessment)] : null,
      o.hours_per_week?.length ? [h("p", { class: "sub-label" }, tr("Workload")), h("p", { class: "small" }, o.hours_per_week.map((x) => tr("{a}: {n} h/week", { a: x.activity, n: x.hours })).join(" · "))] : null),
    sis ? section(tr("Across the catalogue"), INSIGHTS.courseExtras(code)) : null,
    section(tr("Weekly plan"), o.teaching_plan?.length ? h("details", {}, h("summary", {}, tr("Show {n} weeks", { n: o.teaching_plan.length })), h("ol", { class: "small" }, o.teaching_plan.map((w) => h("li", {}, w.topic || w.week)))) : null),
    section(tr("Learning outcomes"), o.learning_outcomes ? h("details", {}, h("summary", {}, tr("Show")), h("p", { class: "small", style: "white-space:pre-wrap; margin-top:8px" }, o.learning_outcomes)) : null),
    section(tr("How to prepare"), p.prep?.before?.length ? h("ul", {}, p.prep.before.map((x) => h("li", {}, x))) : null,
      p.prep?.resources?.length ? h("ul", {}, p.prep.resources.map((r) => h("li", {}, r.url ? h("a", { href: r.url, target: "_blank", rel: "noopener" }, r.title) : r.title, r.note ? h("span", { class: "muted" }, ` — ${r.note}`) : null))) : null),
    section(tr("Books"), books.length ? h("ul", { class: "books" }, books) : null),
    section(tr("Your materials"), a?.materials?.length ? h("ul", { class: "small" }, a.materials.map((m) => h("li", {}, m.source.startsWith("bb:") ? m.source.slice(3) : h("a", { href: `../${m.source}`, target: "_blank" }, m.source.replace(`materials/${code}/`, "")), h("span", { class: "muted" }, ` ${m.kind}${m.pages ? `, ${m.pages} p.` : ""}`)))) : null),
    section(tr("Similar courses"), similar.length ? h("div", { class: "chips" }, similar.slice(0, 8).map(([k, w]) => h("a", { class: "chip link", href: `#/course/${encodeURIComponent(k)}` }, `${k} · ${Math.round(w * 100)}%`))) : null),
    section(tr("Links"), p.links?.length ? h("ul", {}, p.links.map((l) => h("li", {}, h("a", { href: l.url, target: "_blank", rel: "noopener" }, l.title)))) : null),
    cat && !sis?.outline ? h("p", { class: "note" }, tr("No course outline in SIS.")) : null,
    p.confidence ? h("p", { class: "note" }, tr("Profile confidence: {x}.", { x: p.confidence }), " ", p.reviewed ? tr("Reviewed.") : tr("Not reviewed yet: check against the real syllabus.")) : null);

  root.replaceChildren(crumb, hero, h("div", { class: "course-layout" }, main, side));
}

// ---------- saved ----------
function renderSaved() {
  const head = $("#saved-head"), list = $("#saved-list");
  head.innerHTML = "";
  list.innerHTML = "";
  if (!saved.length) {
    list.append(emptyState("heart", tr("No saved courses yet"), tr("Press the heart on any course to keep it here."), h("button", { type: "button", onclick: () => showView("catalogue") }, icon("search"), tr("Find courses"))));
    return;
  }
  head.append(h("span", { class: "muted" }, saved.length === 1 ? tr("1 course") : tr("{n} courses", { n: saved.length })),
    h("button", { class: "ghost small", type: "button", onclick: () => { compare = saved.slice(0, 4); store.set("cx-compare", compare); compareCount(); showView("compare"); } }, icon("compare"), tr("Compare these")));
  const have = planCodes(), blockOf = majorBlocks();
  for (const code of saved) list.append(courseCard(code, have, blockOf));
}

// ---------- compare ----------
function renderCompare() {
  const pick = $("#compare-pickers");
  pick.innerHTML = "";
  const setCompare = (next) => { compare = [...new Set(next.filter(Boolean))]; store.set("cx-compare", compare); compareCount(); renderCompare(); };
  for (let i = 0; i < 4; i++) {
    const code = compare[i];
    const open = (e) => openCoursePicker(e.currentTarget, { title: code ? tr("Replace {code}", { code }) : tr("Add a course to compare"),
      ranked: saved.filter((c) => !compare.includes(c)), caption: tr("Saved courses"), search: searchAll, emptyHint: tr("Type a code, title or topic"),
      onPick: (c) => { const next = [...compare]; next[code ? i : compare.length] = c; setCompare(next); } });
    pick.append(h("div", { class: `compare-pick ${code ? "filled sub" : ""}`, style: code ? hueStyle(code) : null },
      h("button", { type: "button", class: "compare-pick-btn", "aria-haspopup": "listbox", onclick: open },
        code ? [h("b", {}, code), h("span", {}, titleOf(code) || "")] : [icon("plus"), h("span", {}, tr("Add a course"))]),
      code ? h("button", { type: "button", class: "icon-btn x", title: tr("Remove"), "aria-label": tr("Remove"), onclick: () => setCompare(compare.filter((c) => c !== code)) }, icon("x")) : null));
  }
  const quick = $("#compare-saved");
  quick.innerHTML = "";
  const fromSaved = saved.filter((c) => !compare.includes(c)).slice(0, 10);
  if (fromSaved.length) quick.append(h("span", { class: "muted" }, tr("From saved:")), ...fromSaved.map((c) => h("button", { class: "ghost small", type: "button", onclick: () => { addToCompare(c); renderCompare(); } }, icon("plus"), c)));
  if (compare.length) quick.append(h("button", { class: "link small", type: "button", style: "margin-left:auto", onclick: () => { compare = []; store.set("cx-compare", compare); compareCount(); renderCompare(); } }, tr("Clear all")));
  const tbl = $("#compare-table");
  tbl.innerHTML = "";
  $(".compare-table-wrap").hidden = !compare.length;
  if (!compare.length) return;
  const topicCount = {};
  for (const c of compare) for (const t of C[c]?.profile?.topics || []) topicCount[t] = (topicCount[t] || 0) + 1;
  const prof = (c) => C[c]?.profile || {};
  const cat = (c) => CAT[c] || {};
  const rows = [
    [tr("Course"), (c) => h("a", { href: `#/course/${encodeURIComponent(c)}` }, label(c))],
    [tr("Units · level"), (c) => `${C[c]?.units ?? cat(c).units} · ${C[c]?.level ?? cat(c).level ?? "?"}`],
    [tr("School"), (c) => cat(c).school || ""],
    [tr("Counts toward (AI)"), (c) => h("div", { class: "chips" }, (C[c]?.roles || []).map((r) => h("span", { class: "chip" }, r.label)))],
    [tr("Usually offered"), (c) => { const o = C[c]?.offerings; if (!C[c]) return h("span", { class: "muted" }, tr("unknown")); return !o?.runs.length ? h("span", { class: "muted" }, tr("Not run yet")) : `${offeredText(o.usual_terms)} (${tr("last")} ${o.latest})`; }],
    [tr("Topics"), (c) => h("div", { class: "chips" }, (prof(c).topics || []).map((t) => h("span", { class: `chip ${topicCount[t] > 1 ? "shared" : ""}` }, t)))],
    [tr("Intensity"), (c) => (prof(c).intensity ? Object.entries(prof(c).intensity).map(([k, v]) => h("div", { class: "bar" }, k, h("div", {}, h("i", { style: `width:${v * 20}%` })), v)) : "")],
    [tr("Prerequisites"), (c) => (PREREQS[c] || []).length
      ? h("span", {}, PREREQS[c].map((g, i) => [i ? "; " : null, g.map((x, j) => [j ? ` ${tr("or")} ` : null, courseLink(x)])]).flat(Infinity))
      : h("span", { class: "muted" }, tr("none"))],
    [tr("Helpful background"), (c) => (prof(c).prereqs || []).filter((x) => x.kind === "recommended").flatMap((x, i) => [i ? ", " : null, courseLink(x.code)]).filter(Boolean)],
    [tr("Assessment"), (c) => (prof(c).assessment || []).map((a) => `${a.item} ${a.weight}`).join(" · ")],
    [tr("Description"), (c) => C[c]?.sis?.description || prof(c).summary || cat(c).desc || h("span", { class: "muted" }, tr("none yet"))],
    [tr("Prepare by"), (c) => ((prof(c).prep?.before) || []).join("; ")],
    [tr("Books"), (c) => [...(prof(c).textbooks || []).map((b) => (typeof b === "string" ? b : b.title)), ...(C[c]?.guide?.books || []).map((b) => b.title)].slice(0, 4).join("; ")],
  ];
  const blank = (v) => v == null || v === "" || (Array.isArray(v) && !v.length);
  for (const [name, fn] of rows) {
    const cells = compare.map(fn);
    if (compare.length && cells.every(blank)) continue; // nothing to compare in this row
    const head = name === tr("Course");
    tbl.append(h("tr", {}, h("th", { scope: "row" }, name), cells.map((v, i) => h("td", head ? { class: "sub cmp-head", style: hueStyle(compare[i]) } : {}, v))));
  }
}

// ---------- planner state ----------
const DEFAULT_DEGREE_UNITS = 120; // usual CUHK-SZ minimum when a scheme gives no total
const peekNotes = new Map(); // planner warnings per course, shown in the preview
const AI_SLOTS = { "@core": tr("Core AIE elective"), "@stream": tr("Stream elective"), "@elective": tr("Major elective") };
const ENROLLED = (DATA.enrolled || []).map((e) => e.code);
const EMPTY = () => ({ major: ENROLLED.length ? "ai" : "", stream: "none", variant: null, now: 0, terms: Array.from({ length: 8 }, (_, i) => (i === 0 ? [...ENROLLED] : [])), done: [],
  summer: false, summers: [[], [], []], exempt: [] });
let plan = Object.assign(EMPTY(), store.get("cx-plan", {}));
// Summer sessions after year 1, 2, ... (none after the last year); all optional.
function ensureSummers() {
  plan.summers ||= [];
  plan.exempt = (plan.exempt || []).filter((c) => EXEMPTABLE.includes(c)); // older plans allowed more
  while (plan.summers.length < plan.terms.length / 2 - 1) plan.summers.push([]);
}
ensureSummers();
const TERMS = () => plan.terms.map((_, i) => termName(i));
if (isGeneric(plan.major)) await loadScheme(plan.major).catch(() => { plan.major = ""; });
const GS = () => (isGeneric(plan.major) ? SCHEME_CACHE[plan.major] : null);
const genericUnits = (code) => GS()?.units?.[code] ?? S.catalog_units[code] ?? C[code]?.units ?? (/^PED1[12]/.test(code) ? 1 : 3);
const uOf = (code) => (plan.major === "ai" ? unitsOf(S, code) : genericUnits(code));
const termUnitsOf = (i) => plan.terms[i].filter((c) => !c.startsWith("@")).reduce((s, c) => s + uOf(c), 0);
// A planner column is a term index (0, 1, ...) or a summer key ("s0" = the summer after year 1).
const isSummerKey = (k) => typeof k === "string";
const parseCol = (v) => (/^s\d+$/.test(v) ? v : Number(v));
const colList = (k) => (isSummerKey(k) ? plan.summers[Number(k.slice(1))] : plan.terms[k]);
const colOrder = (k) => (isSummerKey(k) ? summerOrder(Number(k.slice(1))) : k);
const colLong = (k) => (isSummerKey(k) ? summerLong(Number(k.slice(1))) : termLong(k));
const colUnits = (k) => colList(k).filter((c) => !c.startsWith("@")).reduce((s, c) => s + uOf(c), 0);
const allColumns = () => [...plan.terms.map((_, i) => i), ...activeSummers(plan).map((_, y) => `s${y}`)];
// Courses passed or exempted before column k starts.
const codesBefore = (k) => new Set([...(plan.done || []), ...exemptCodes(plan), ...allColumns().filter((c) => colOrder(c) < colOrder(k)).flatMap(colList)]);
// SIS offering terms are 1, 2 and 3 (summer).
const runsIn = (code, k) => { const u = courseOf(code)?.offerings?.usual_terms || []; return !u.length || u.includes(isSummerKey(k) ? 3 : termOfIndex(k)); };
const ALL_CODES = CATALOG.courses.filter((c) => c.career === "Undergraduate").map((c) => c.code);
// Terms a scheme needs: 8, or more for longer programmes (Clinical Medicine: 6 years).
function ensureTerms(scheme) {
  let years = 4;
  for (const v of scheme?.variants || []) for (const b of v.blocks) { const m = /year\s*(\d)/i.exec(b.id + " " + b.label); if (m) years = Math.max(years, Number(m[1])); }
  for (const terms of Object.values(scheme?.pattern || {})) for (const t of terms) years = Math.max(years, Number(t.term[1]) || 4);
  while (plan.terms.length < years * 2) plan.terms.push([]);
  ensureSummers();
}
delete plan.noChinese; // older saved plans
const savePlan = () => store.set("cx-plan", plan);
const known = (code) => !!(C[code] || CAT[code] || C[canonical(S, code)]);
const courseOf = (code) => C[code] || C[canonical(S, code)];
function addToPlan(code, t) {
  const list = colList(t);
  if (!list.includes(code) || courseOf(code)?.repeatable) { list.push(code); toast(tr("Added {code} to {term}", { code, term: colLong(t) })); }
  else toast(tr("{code} is already in {term}", { code, term: colLong(t) }));
  savePlan(); afterPlanChange();
}
function afterPlanChange() { if (current.view !== "planner") renderPlanner(); rerender(); }
// Does the plan already hold `code` or a course filling the same University Core slot?
function covered(code) {
  const inPlan = [...(plan.done || []), ...exemptCodes(plan), ...plan.terms.flat(), ...activeSummers(plan).flat()];
  if (inPlan.includes(code)) return true;
  if (code === "CHI1000" && inPlan.some((c) => /^CLC\d{4}$/.test(c))) return true;
  const slot = UNIVERSITY_CORE.flatMap((b) => b.slots).find((s) => new RegExp(s.re).test(code));
  return !!slot && inPlan.some((c) => new RegExp(slot.re).test(c));
}

function fillMajors(sel, { planner }) {
  sel.innerHTML = "";
  if (!planner) sel.append(h("option", { value: "" }, tr("Choose your programme…")));
  else sel.append(h("option", { value: "" }, tr("Choose your major…")), h("option", { value: "ai" }, "Artificial Intelligence"));
  const bySchool = {};
  for (const s of SCHEMES) if (!(planner && s.id === "ai")) (bySchool[s.school] ||= []).push(s);
  for (const school of Object.keys(SCHOOL_NAMES)) {
    if (!bySchool[school]) continue;
    sel.append(h("optgroup", { label: SCHOOL_NAMES[school] }, bySchool[school].map((s) => h("option", { value: s.id }, s.programme))));
  }
  if (planner) sel.append(h("option", { value: "other" }, tr("Other major (prerequisite checks only)")));
}
fillMajors($("#plan-major"), { planner: true });

async function setMajor(value) {
  plan.major = value;
  if (isGeneric(value)) {
    const g = await loadScheme(value);
    if (!g.variants.some((v) => v.id === plan.variant)) plan.variant = g.variants[0].id;
    ensureTerms(g);
  }
  savePlan(); afterPlanChange();
}
$("#plan-stream").addEventListener("change", (e) => { plan.stream = e.target.value; savePlan(); renderPlanner(); });
$("#plan-variant").addEventListener("change", (e) => { plan.variant = e.target.value; savePlan(); renderPlanner(); });
$("#plan-now").addEventListener("change", (e) => { plan.now = Number(e.target.value); savePlan(); renderPlanner(); });
$("#plan-major").addEventListener("change", (e) => setMajor(e.target.value));
$("#plan-summer").addEventListener("change", (e) => {
  plan.summer = e.target.checked;
  ensureSummers(); savePlan(); renderPlanner();
  toast(plan.summer ? tr("Summer sessions added: {n} units are free over the whole degree", { n: SUMMER_FREE_UNITS }) : tr("Summer sessions hidden"));
});
$("#plan-exempt").addEventListener("change", (e) => setExemption(e.target.value));
// Exempted from ENG1001 and/or ENG1002: they count as passed, so they leave the plan;
// their units have to be taken as free electives instead.
function setExemption(value) {
  const before = plan.exempt;
  plan.exempt = value.split(",").filter((c) => EXEMPTABLE.includes(c));
  const n = plan.exempt.length;
  const res = plan.exempt.map((c) => new RegExp(`^${c}[A-Z]?$`));
  const removed = [];
  for (const codes of [...plan.terms, ...plan.summers]) for (let i = codes.length - 1; i >= 0; i--) if (res.some((re) => re.test(codes[i]))) removed.push(...codes.splice(i, 1));
  // No longer exempted: put the course back in its usual term, if the plan has the English courses at all.
  const hasEnglish = [...plan.terms, ...plan.summers].flat().some((c) => /^ENG[12]00[12]/.test(c));
  const back = before.filter((c) => !plan.exempt.includes(c) && hasEnglish && !covered(c));
  for (const c of back) plan.terms[{ ENG1001: 0, ENG1002: 1 }[c]].push(c);
  savePlan(); renderPlanner();
  const parts = [removed.length ? tr("removed {x} from your plan", { x: removed.join(", ") }) : "", back.length ? tr("put {x} back in your plan", { x: back.join(", ") }) : ""].filter(Boolean);
  toast(parts.length ? `${n ? tr("Exemption saved") : tr("No English exemption")}: ${parts.join("; ")}` : n ? tr("Exemption saved") : tr("No English exemption"));
}
const exemptLabel = () => plan.exempt.join(" + ");

// Same shape as evaluate() for majors without a loaded study scheme.
function evaluateOther(p = plan) {
  const r = checkPlan(p, { ...RULES, units: S.catalog_units });
  return { ...r, requirements: [], hashOverflow: [], placeholders: [...p.terms, ...activeSummers(p)].flat().filter((c) => c.startsWith("@")),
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
    ...result.prereqIssues.map((i) => tr("{code} ({term}) needs {x} in an earlier term", { code: i.code, term: termName(i.term), x: or(i.unmet) })),
    ...result.coreqIssues.map((i) => tr("{code} ({term}) needs {x} in the same or an earlier term", { code: i.code, term: termName(i.term), x: or(i.unmet) })),
    ...result.exclusionIssues.map((i) => tr("{code} and {other} exclude each other in SIS: only one can count", { code: i.code, other: i.other })),
    ...result.duplicates.map((d) => tr("{code} is listed twice", { code: d })),
    ...result.hashOverflow.map((c) => tr("{code} does not count: # courses are capped at {n} units", { code: c, n: S.hash_cap_units })),
    ...result.overloadedTerms.map((t) => tr("{term} has {n} units (over {max})", { term: TERMS()[t], n: result.termUnits[t], max: S.max_units_per_term_warning })),
    ...(result.summerOver > 0 ? [tr("Summer sessions have {n} units: only {free} are free over the whole degree", { n: result.summerTotal, free: SUMMER_FREE_UNITS })] : []),
    ...result.unknown.map((c) => (ai ? (CAT[c] ? tr("{code} is not in the AI scheme; it counts as a free elective", { code: c }) : tr("{code} is not in the scheme or the SIS catalogue", { code: c })) : tr("{code} is not in the SIS catalogue", { code: c }))),
  ];
}

// Puts the scheme's recommended pattern into the terms from "next term" on; past terms stay as they are.
function fillPattern() {
  const g = GS();
  if (g) {
    const pat = schemePattern(g, plan.variant, plan.terms.length);
    if (!pat.some((t) => t.length)) return false;
    ensureTerms(g);
    const placed = new Set([...plan.terms.filter((codes, i) => i < plan.now).flat(), ...activeSummers(plan).flat(), ...exemptCodes(plan)]);
    plan.terms = plan.terms.map((codes, i) => {
      if (i < plan.now && codes.length) return codes; // your real history stays as it is
      const keep = codes.filter((c) => isCoreCode(c));
      const add = (pat[i] || []).filter((c) => c.startsWith("@") || (!placed.has(c) && !keep.includes(c)));
      return [...keep, ...add]; // repeated "@electives" placeholders are separate slots
    });
    return true;
  }
  if (plan.major !== "ai") return false;
  const p = patternToPlan(S, plan.stream);
  // Keep University Core / slot courses and this term's real enrolment; replace the major courses.
  const elsewhere = new Set([...activeSummers(plan).flat(), ...exemptCodes(plan)]);
  plan.terms = plan.terms.map((codes, i) => {
    const keep = codes.filter((c) => (courseOf(c)?.core || courseOf(c)?.slot || (i === 0 && ENROLLED.includes(c))) && !elsewhere.has(c));
    return [...new Set([...keep, ...(p.terms[i] || []).filter((c) => !elsewhere.has(c))])];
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
  if (!plan.major || plan.major === "other") { toast(tr("Choose your major first")); return; }
  const filled = fillPattern();
  addCore();
  savePlan(); afterPlanChange();
  toast(filled ? tr("Filled with the recommended courses and University Core") : tr("This scheme has no recommended pattern; added University Core"));
}
const closeMenus = () => $$("details.pop[open]").forEach((d) => d.removeAttribute("open"));
// A popup that would open past the right edge of the screen opens towards the left instead.
for (const d of $$("details.pop")) d.addEventListener("toggle", () => {
  const body = d.querySelector(".pop-body");
  if (!d.open || !body) return;
  body.style.left = body.style.right = "";
  if (body.getBoundingClientRect().right > innerWidth - 8) { body.style.left = "auto"; body.style.right = "0"; }
});
document.addEventListener("click", (e) => { for (const d of $$("details.pop[open]")) if (!d.contains(e.target)) d.removeAttribute("open"); });
$("#plan-pattern").addEventListener("click", () => {
  if (!plan.major || plan.major === "other") { toast(tr("Choose your major first")); planSetupOpen = true; syncPlanSetup(); $("#plan-major").focus(); return; }
  fillRecommended();
});
$("#plan-refill").addEventListener("click", () => { closeMenus(); $("#plan-pattern").click(); });
// Major, stream and "next term" sit behind one summary button; open by default until a major is chosen.
let planSetupOpen = false;
function syncPlanSetup() {
  const open = planSetupOpen || !plan.major;
  $("#plan-fields").hidden = !open;
  $("#plan-setup-toggle").setAttribute("aria-expanded", String(open));
  const opt = (sel) => (sel.hidden ? "" : sel.selectedOptions[0]?.textContent || "");
  const parts = [plan.major ? opt($("#plan-major")) : tr("Choose your major"),
    plan.major === "ai" ? opt($("#plan-stream")) : opt($("#plan-variant")),
    `${tr("Next")}: ${termLong(plan.now)}`,
    plan.summer ? tr("Summers on") : "",
    plan.exempt.length ? tr("Exempt: {x}", { x: exemptLabel() }) : ""].filter(Boolean);
  $("#plan-setup-text").textContent = parts.join(" · ");
}
$("#plan-setup-toggle").addEventListener("click", () => { planSetupOpen = !planSetupOpen; syncPlanSetup(); });
$("#plan-core").addEventListener("click", () => { closeMenus(); const n = addCore(); savePlan(); renderPlanner(); toast(n ? tr("Added {n} University Core slots", { n }) : tr("University Core is already in your plan")); });
$("#plan-clear").addEventListener("click", () => { closeMenus(); if (!confirm(tr("Clear your whole plan?"))) return; plan = EMPTY(); savePlan(); renderPlanner(); toast(tr("Plan cleared")); });
$("#plan-export").addEventListener("click", () => {
  closeMenus();
  const a = h("a", { href: URL.createObjectURL(new Blob([JSON.stringify(plan, null, 1)], { type: "application/json" })), download: "course-plan.json" });
  a.click();
});
$("#plan-import").addEventListener("change", async (e) => {
  closeMenus();
  try { plan = Object.assign(EMPTY(), JSON.parse(await e.target.files[0].text())); savePlan(); renderPlanner(); toast(tr("Plan imported")); } catch { toast(tr("Not a plan file.")); }
});

// ---------- drag and drop (mouse and touch) ----------
// Mouse: drag after moving 5px. Touch: press and hold, then drag. Drop targets carry data-drop-term.
let suppressClick = false;
function makeDraggable(el, payload) {
  el.addEventListener("pointerdown", (e) => {
    if (e.button !== 0 || e.target.closest("button, select, input, a")) return;
    const touch = e.pointerType !== "mouse";
    const sx = e.clientX, sy = e.clientY;
    let ghost = null, over = null, timer = null, last = e, raf = 0;
    const begin = () => {
      ghost = el.cloneNode(true);
      ghost.classList.add("drag-ghost");
      ghost.style.width = `${el.offsetWidth}px`;
      document.body.append(ghost);
      el.classList.add("dragging");
      document.body.classList.add("is-dragging");
      navigator.vibrate?.(15);
      place(last);
      raf = requestAnimationFrame(autoscroll);
    };
    const place = (ev) => {
      ghost.style.transform = `translate(${ev.clientX - 24}px, ${ev.clientY - 18}px)`;
      const target = document.elementFromPoint(ev.clientX, ev.clientY)?.closest("[data-drop-term]") || null;
      if (target !== over) { over?.classList.remove("drop"); over = target; over?.classList.add("drop"); }
    };
    const autoscroll = () => {
      if (!ghost) return;
      const y = last.clientY;
      const box = $("#terms");
      const scroller = box.scrollHeight > box.clientHeight + 4 ? box : $(".planner").scrollHeight > $(".planner").clientHeight + 4 ? $(".planner") : null;
      const r = scroller ? scroller.getBoundingClientRect() : { top: 0, bottom: innerHeight };
      const dy = y < r.top + 60 ? -14 : y > r.bottom - 60 ? 14 : 0;
      if (dy) { scroller ? scroller.scrollBy(0, dy) : window.scrollBy(0, dy); place(last); }
      raf = requestAnimationFrame(autoscroll);
    };
    const move = (ev) => {
      last = ev;
      if (!ghost) {
        const d = Math.hypot(ev.clientX - sx, ev.clientY - sy);
        if (touch) { if (d > 10) stop(); } else if (d > 5) begin();
        return;
      }
      ev.preventDefault();
      place(ev);
    };
    const blockTouch = (ev) => { if (ghost) ev.preventDefault(); };
    const stop = () => {
      clearTimeout(timer);
      cancelAnimationFrame(raf);
      window.removeEventListener("pointermove", move);
      window.removeEventListener("pointerup", up);
      window.removeEventListener("pointercancel", stop);
      window.removeEventListener("touchmove", blockTouch);
      document.body.classList.remove("is-dragging");
      el.classList.remove("dragging");
      over?.classList.remove("drop");
      ghost?.remove();
    };
    const up = () => {
      const target = over, dragged = !!ghost;
      stop();
      if (dragged) { suppressClick = true; setTimeout(() => (suppressClick = false), 0); }
      if (dragged && target) dropOnTerm(parseCol(target.dataset.dropTerm), payload);
    };
    if (touch) timer = setTimeout(begin, 280);
    window.addEventListener("pointermove", move, { passive: false });
    window.addEventListener("pointerup", up);
    window.addEventListener("pointercancel", stop);
    window.addEventListener("touchmove", blockTouch, { passive: false });
  });
  el.addEventListener("click", (e) => { if (suppressClick) { e.stopPropagation(); e.preventDefault(); } }, true);
  el.addEventListener("contextmenu", (e) => { if (e.pointerType !== "mouse") e.preventDefault(); });
}
function dropOnTerm(t, payload) {
  if (payload.from != null) {
    if (payload.from === t) return;
    const [code] = colList(payload.from).splice(payload.i, 1);
    colList(t).push(code);
    savePlan(); renderPlanner();
    if (!code.startsWith("@")) toast(tr("Moved {code} to {term}", { code, term: colLong(t) }));
  } else addToPlan(payload.code, t);
}

// ---------- planner: shelf of courses to add ----------
let shelfMode = "search";
let shelfOpen = store.get("cx-shelf", innerWidth > 1200);
function syncShelf() {
  $("#shelf").hidden = !shelfOpen;
  $("#shelf-toggle").setAttribute("aria-expanded", String(shelfOpen));
}
syncShelf();
$("#shelf-toggle").addEventListener("click", () => { shelfOpen = !shelfOpen; store.set("cx-shelf", shelfOpen); syncShelf(); if (shelfOpen) { renderShelf(); $("#shelf-search").focus(); } });
for (const b of $$("[data-shelf]")) b.addEventListener("click", () => { shelfMode = b.dataset.shelf; renderShelf(); });
$("#shelf-search").addEventListener("input", () => renderShelf());

function dragItem(code, have) {
  const c = CAT[code] || {};
  const li = h("li", { class: `drag-item sub ${have.has(code) ? "in-plan" : ""}`, style: hueStyle(code), "data-peek": code },
    icon("grip", "ic grip"),
    h("div", { class: "di", onclick: () => openCourse(code) }, h("b", {}, `${code} · ${c.units ?? C[code]?.units ?? "?"}u`), h("span", {}, titleOf(code) || "")),
    h("button", { class: "icon-btn", type: "button", title: tr("Add to plan"), "aria-label": tr("Add to plan"), onclick: (e) => openTermMenu(e.currentTarget, code) }, icon("plus")));
  makeDraggable(li, { code });
  return li;
}
function renderShelf() {
  if (!shelfOpen) return;
  for (const b of $$("[data-shelf]")) b.setAttribute("aria-selected", String(b.dataset.shelf === shelfMode));
  $("#shelf-search").parentElement.hidden = shelfMode !== "search";
  const list = $("#shelf-list");
  list.innerHTML = "";
  const have = planCodes();
  const hint = $("#shelf-hint");
  hint.textContent = tr("Drag a course into a term, or press +.");
  if (shelfMode === "saved") {
    if (!saved.length) hint.textContent = tr("No saved courses yet. Press the heart on a course to save it.");
    for (const code of saved) list.append(dragItem(code, have));
    return;
  }
  const words = searchWords($("#shelf-search").value);
  if (words.length) {
    const hits = CATALOG.courses.filter((c) => c.career === "Undergraduate").map((c) => [c, matchScore(c, words)]).filter(([, s]) => s)
      .sort((a, b) => b[1] - a[1] || a[0].code.localeCompare(b[0].code)).slice(0, 40);
    if (!hits.length) hint.textContent = tr("No courses found");
    for (const [c] of hits) list.append(dragItem(c.code, have));
    return;
  }
  const pool = Object.keys(majorBlocks()).filter((c) => CAT[c] && !have.has(c) && meetsPrereqs(c, have)).sort((a, b) => (CAT[a].level || 0) - (CAT[b].level || 0) || a.localeCompare(b));
  if (!pool.length) { hint.textContent = tr("Type a code or topic to find courses."); return; }
  list.append(h("li", { class: "shelf-group" }, tr("Your major: you can take these now")));
  for (const code of pool.slice(0, 50)) list.append(dragItem(code, have));
}

// ---------- planner ----------
function termColumn(t, ctx) {
  const { result, prereqBad, coreqBad, exclBad, G } = ctx;
  const codes = colList(t);
  const summer = isSummerKey(t), o = colOrder(t);
  const units = summer ? result.summerUnits?.[Number(t.slice(1))] ?? colUnits(t) : result.termUnits[t];
  const over = !summer && units > S.max_units_per_term_warning;
  const col = h("div", { class: `term ${summer ? "summer" : ""} ${o < plan.now ? "past" : o === plan.now ? "now" : ""}`, "data-drop-term": t },
    h("header", {}, summer ? tr("Summer session") : tr("Term {n}", { n: (t % 2) + 1 }),
      o === plan.now ? h("span", { class: "badge" }, tr("Next")) : o < plan.now ? h("span", { class: "badge done" }, tr("Done")) : summer ? h("span", { class: "badge opt" }, tr("Optional")) : null,
      h("span", { class: `u ${over ? "over" : ""}`, title: over ? tr("Over {max} units", { max: S.max_units_per_term_warning }) : "" }, unitsLabel(units))));
  const load = INSIGHTS.termLoad(codes);  // contact hours + finals (insights.js)
  if (load) col.append(load);
  const removeBtn = (i) => h("button", { class: "icon-btn x", type: "button", title: tr("Remove"), "aria-label": tr("Remove"), onclick: () => { colList(t).splice(i, 1); savePlan(); renderPlanner(); } }, icon("x"));
  const slotCard = (i, name, opts) => {
    const card = h("div", { class: "card placeholder" }, h("div", { class: "t" },
      h("b", {}, name),
      opts.length
        ? h("button", { type: "button", class: "ghost slot-choose", "aria-haspopup": "listbox", onclick: (e) => openSlotPicker(e.currentTarget, t, i, name, opts) },
          h("span", {}, tr("Choose a course")), h("span", { class: "muted" }, String(opts.length)), icon("chevron"))
        : h("span", { class: "muted small" }, tr("No courses left for this slot"))),
      removeBtn(i));
    makeDraggable(card, { from: t, i });
    return card;
  };
  codes.forEach((code, i) => {
    if (code.startsWith("@") && G) {
      const block = variantOf(G, plan.variant).blocks.find((b) => b.id === code.slice(1));
      const inPlan = planCodes();
      col.append(slotCard(i, block?.label || code, block ? blockPool(block, ALL_CODES).filter((o) => !inPlan.has(o)).sort() : []));
      return;
    }
    if (code.startsWith("@")) {
      const inPlan = planCodes();
      col.append(slotCard(i, AI_SLOTS[code] || code, placeholderOptions(S, plan.stream === "none" && code === "@stream" ? "theory" : plan.stream, code).filter((o) => !inPlan.has(o))));
      return;
    }
    const c = courseOf(code);
    const usual = c?.offerings?.usual_terms || [];
    const warnings = [];
    if (prereqBad.has(code)) warnings.push(tr("Needs first: {x}", { x: prereqBad.get(code).unmet.map((a) => a.join(` ${tr("or")} `)).join("; ") }));
    if (coreqBad.has(code)) warnings.push(tr("Needs (same term or earlier): {x}", { x: coreqBad.get(code).unmet.map((a) => a.join(` ${tr("or")} `)).join("; ") }));
    if (exclBad.has(code)) warnings.push(tr("Excludes {x}: SIS allows only one", { x: exclBad.get(code) }));
    if (usual.length && !runsIn(code, t)) {
      const when = offeredText(usual);
      warnings.push(c.offerings.runs.length >= 3 ? tr("Usually runs in {x}", { x: when }) : tr("Has only run in {x} so far", { x: when }));
    }
    if (result.duplicates.includes(code)) warnings.push(tr("Listed twice"));
    const canOpen = (c && !c.slot) || CAT[code];
    peekNotes.set(code, warnings);
    const card = h("div", { class: `card sub ${warnings.length ? "warn" : ""}`, style: hueStyle(code), "data-peek": canOpen ? code : null },
      h("div", { class: "t", onclick: () => canOpen && openCourse(code) },
        h("b", {}, code, h("em", {}, `${uOf(code)}u`)),
        h("span", {}, (DATA.enrolled || []).find((e) => e.code === code)?.title || (titleOf(code) ?? tr("not in the SIS catalogue"))),
        warnings.length ? h("span", { class: "w" }, warnings[0]) : null),
      removeBtn(i));
    makeDraggable(card, { from: t, i });
    col.append(card);
  });
  col.append(h("button", { type: "button", class: "add", "aria-haspopup": "listbox", "aria-label": tr("Add a course to {term}", { term: colLong(t) }),
    onclick: (e) => openAddPicker(e.currentTarget, t) }, tr("+ Add course")));
  return col;
}

function renderPlanner() {
  const G = GS();
  const ai = plan.major === "ai";
  $("#plan-major").value = plan.major || "";
  $("#plan-stream").value = plan.stream;
  $("#plan-summer").checked = !!plan.summer;
  $("#plan-exempt").value = plan.exempt.join(",");
  for (const el of $$(".ai-only")) el.hidden = !ai;
  const variants = G?.variants || [];
  $("#plan-variant").hidden = variants.length < 2;
  if (variants.length > 1) {
    const sel = $("#plan-variant");
    sel.title = G.variant_label || tr("Stream");
    sel.innerHTML = "";
    sel.append(...variants.map((v) => h("option", { value: v.id, selected: v.id === plan.variant }, v.label)));
  }
  const nowSel = $("#plan-now");
  nowSel.innerHTML = "";
  nowSel.append(...TERMS().map((name, i) => h("option", { value: i, selected: i === plan.now }, termLong(i))));
  syncPlanSetup();
  // The big "Fill recommended plan" button is for an empty plan; afterwards it lives in the menu.
  const ownCourses = plan.terms.flat().filter((c) => !ENROLLED.includes(c)).length;
  $("#plan-pattern").hidden = ownCourses >= 6;
  $("#plan-refill").hidden = ownCourses < 6;
  const result = evaluatePlan();
  const ctx = {
    result, G,
    prereqBad: new Map(result.prereqIssues.map((i) => [i.code, i])),
    coreqBad: new Map(result.coreqIssues.map((i) => [i.code, i])),
    exclBad: new Map(result.exclusionIssues.flatMap((i) => [[i.code, i.other], [i.other, i.code]])),
  };
  const termsEl = $("#terms");
  termsEl.innerHTML = "";
  peekNotes.clear();
  for (let y = 0; y * 2 < plan.terms.length; y++) {
    const row = h("div", { class: "year-terms" });
    for (const t of [y * 2, y * 2 + 1]) if (t < plan.terms.length) row.append(termColumn(t, ctx));
    const summer = plan.summer && y < plan.summers.length ? h("div", { class: "summer-row" }, termColumn(`s${y}`, ctx)) : null;
    termsEl.append(h("section", { class: "year" }, h("h3", {}, tr("Year {n}", { n: y + 1 })), row, summer));
  }
  renderShelf();
  renderChecks(result, G, ai);
}

// Summary strip above the terms: one line of progress; details open below it.
let stripOpen = store.get("cx-strip", false);
function renderChecks(result, G, ai) {
  const strip = $("#plan-strip");
  strip.innerHTML = "";
  const issues = planIssues(result);
  const need = ai ? S.total_units : DEFAULT_DEGREE_UNITS;
  const majorNeed = ai ? S.major_units : result.majorNeeded;
  const reqs = result.requirements.filter((r) => r.group !== "free" || r.needed);
  const metCount = reqs.filter((r) => r.met && !r.manual).length;
  const body = h("div", { class: "strip-body", id: "strip-body", hidden: !stripOpen });
  const more = h("span", {}, stripOpen ? tr("Hide details") : tr("Details"));
  const head = h("button", { type: "button", class: "strip-head", "aria-expanded": String(stripOpen), "aria-controls": "strip-body",
    onclick: () => {
      stripOpen = !stripOpen;
      store.set("cx-strip", stripOpen);
      body.hidden = !stripOpen;
      head.setAttribute("aria-expanded", String(stripOpen));
      more.textContent = stripOpen ? tr("Hide details") : tr("Details");
    } },
    h("span", { class: "strip-prog" }, h("span", { class: "strip-bar" }, h("i", { style: `width:${Math.min(100, (result.totalUnits / need) * 100)}%` })),
      h("b", {}, `${result.totalUnits} / ${need}`), h("span", { class: "muted" }, tr("units"))),
    issues.length ? h("span", { class: "strip-chip warn" }, icon("alert"), issues.length === 1 ? tr("1 thing to fix") : tr("{n} things to fix", { n: issues.length }))
      : result.placeholders.length ? h("span", { class: "strip-chip" }, tr("{n} slots to choose", { n: result.placeholders.length }))
      : h("span", { class: "strip-chip ok" }, icon("check"), tr("No problems")),
    h("span", { class: "strip-more" }, more, icon("chevron")));

  // Column 1: what to fix
  const fixCol = h("div", { class: "strip-col" }, h("h3", {}, tr("To fix")));
  const manual = result.manual || [];
  const slotName = (p) => (G ? variantOf(G, plan.variant).blocks.find((b) => b.id === p.slice(1))?.label : AI_SLOTS[p]) || p;
  fixCol.append(issues.length
    ? h("div", { class: "issues-box" }, h("b", {}, icon("alert"), issues.length === 1 ? tr("1 thing to fix") : tr("{n} things to fix", { n: issues.length })), h("ul", {}, issues.map((x) => h("li", {}, x))))
    : h("p", { class: "all-good" }, icon("check"), tr("No problems with order or units")));
  if (result.placeholders.length) fixCol.append(h("p", { class: "slots small" }, tr("{n} slots still to choose (dashed cards):", { n: result.placeholders.length }), " ",
    [...new Set(result.placeholders.map(slotName))].join(", ")));
  if (manual.length) fixCol.append(h("details", { class: "fold" }, h("summary", {}, h("span", {}, tr("Check by hand ({n})", { n: manual.length }))), h("ul", { class: "small" }, manual.map((m) => h("li", {}, m)))));
  if (!Object.keys(PREREQS).length) fixCol.append(h("p", { class: "note small" }, tr("Prerequisites are not loaded yet, so ordering is not checked.")));

  // Column 2: requirements
  const reqCol = h("div", { class: "strip-col" }, h("h3", {}, tr("Requirements")));
  if (ai || G) reqCol.append(h("p", { class: "small muted", style: "margin:0 0 8px" }, tr("Major"), " ", h("b", {}, `${result.majorUnits}/${majorNeed}`), " · ",
    tr("{a}/{b} requirements", { a: metCount, b: reqs.length })));
  if (!ai && !G) reqCol.append(h("p", { class: "note small" }, plan.major === "other" || !plan.major
    ? tr("Choose your major at the top to check your degree requirements. Prerequisites and units per term are checked anyway.")
    : tr("No study scheme is loaded for your major yet, so degree requirements are not checked.")));
  const fold = (title, list, line) => {
    if (!list.length) return null;
    const done = list.filter((r) => r.met && !r.manual).length;
    return h("details", { class: "fold", open: done < list.length },
      h("summary", {}, h("span", {}, title), h("span", { class: done === list.length ? "okc" : "muted" }, done === list.length ? `✓ ${tr("done")}` : tr("{a}/{b} done", { a: done, b: list.length }))),
      list.map(line));
  };

  // Column 3: options and notes
  const optCol = h("div", { class: "strip-col" }, h("h3", {}, tr("Options and notes")));
  if (G) {
    const major = result.requirements.filter((r) => r.group === "major");
    for (const g of [...new Set(major.map((r) => r.block.group || "Major"))])
      reqCol.append(fold(g === "Major" ? tr("Major") : g.replace(/^./, (x) => x.toUpperCase()), major.filter((x) => (x.block.group || "Major") === g), reqLine));
    reqCol.append(fold(tr("University Core"), result.requirements.filter((r) => r.group === "core"), reqLine));
    const free = result.requirements.find((r) => r.group === "free");
    if (free?.courses.length) reqCol.append(h("p", { class: "small muted" }, tr("Free electives: {x} ({n} units).", { x: free.courses.join(", "), n: free.units })));
    if (result.specializations.length)
      optCol.append(h("details", { class: "fold" }, h("summary", {}, h("span", {}, tr("Optional specializations"))), result.specializations.map((sp) =>
        h("div", { class: "fit", title: sp.note || "" }, h("label", {}, sp.label, h("meter", { min: 0, max: sp.need, value: Math.min(sp.got, sp.need) })), h("span", { class: "muted" }, `${sp.got}/${sp.need} ${sp.by === "courses" ? "c" : "u"}`)))));
    window.__lastGeneric = result;
    renderGenericFit(optCol, G);
  } else if (ai) {
    for (const [g, title] of Object.entries({ major: tr("Major"), core: tr("University Core"), free: tr("Free electives") }))
      reqCol.append(fold(title, result.requirements.filter((x) => x.group === g), (r) =>
        h("div", { class: "req" }, h("span", { class: r.met ? "ok" : "no" }, r.met ? "✓" : "✗"), r.label, h("span", { class: "muted" }, `${r.units}/${r.needed}`),
          r.missing.length ? h("small", {}, tr("Missing: {x}", { x: r.missing.map((m) => (Array.isArray(m) ? m.join(` ${tr("or")} `) : m)).join(", ") })) : null)));
    const fit = h("details", { class: "fold", open: true }, h("summary", {}, h("span", {}, tr("Which stream fits me?"))), h("p", { class: "muted small" }, tr("How far your courses go towards each option (stream courses only).")));
    for (const key of Object.keys(STREAMS)) {
      const r = evaluate(S, plan, { stream: key, ...RULES });
      const ids = key === "none" ? ["core_electives", "other_electives"] : ["stream_required", "stream_electives"];
      const parts = r.requirements.filter((x) => ids.includes(x.id));
      const got = parts.reduce((sum, x) => sum + Math.min(x.units, x.needed), 0), needed = parts.reduce((sum, x) => sum + x.needed, 0);
      fit.append(h("div", { class: "fit" }, h("label", {}, STREAMS[key], h("meter", { min: 0, max: needed, value: got })), h("span", { class: "muted" }, `${got}/${needed}`)));
    }
    optCol.append(fit);
    if (ENROLLED.length) optCol.append(h("p", { class: "muted small" }, tr("Y1 T1 starts from your Blackboard enrolment: {x}.", { x: ENROLLED.join(", ") })));
  }
  if (plan.summer) optCol.append(h("p", { class: `small summer-note ${result.summerOver ? "over" : ""}` },
    tr("Summer sessions: {n} units planned; {free} units are free over the whole degree", { n: result.summerTotal ?? 0, free: SUMMER_FREE_UNITS })));
  const moved = result.requirements.find((r) => r.group === "free")?.exemptUnits || 0;
  if (result.exempt?.length) optCol.append(h("p", { class: "note small" },
    tr("Exempted: {x}. They count as passed but give no units: take {n} more units of free electives instead.", { x: result.exempt.join(" + "), n: moved || result.exempt.length * 3 })));
  const cols = [...plan.terms.map((_, i) => i), ...(plan.summer ? plan.summers.map((_, y) => `s${y}`) : [])].filter((k) => colOrder(k) >= plan.now);
  const heavy = INSIGHTS.heavyTerms(cols.map((k) => [colLong(k), colList(k)]));
  if (heavy.length) optCol.append(h("p", { class: "note small" },
    tr("Heavy terms (22+ contact hours a week or 5+ final exams): {x}. Moving one course to a lighter term helps.", { x: heavy.join(", ") })));
  body.append(fixCol, reqCol, optCol.childElementCount > 1 ? optCol : null);
  strip.append(head, body);
}

function reqLine(r) {
  const mark = r.manual ? ["?", "muted"] : r.met ? ["✓", "ok"] : ["✗", "no"];
  const extra = [];
  if (r.missing?.length) extra.push(h("small", {}, tr("Missing: {x}", { x: r.missing.map((m) => (Array.isArray(m) ? entryLabel(m) : m)).join(", ") })));
  if (r.rule === "choose" && !r.met) extra.push(h("small", {}, tr("{n} more of: {x}", { n: r.remainingCount, x: r.options.map(entryLabel).join(", ") })));
  for (const l of r.limits || []) {
    const want = [l.min_units != null && `≥${l.min_units} u`, l.max_units != null && `≤${l.max_units} u`, l.min_count != null && `≥${l.min_count} c`, l.max_count != null && `≤${l.max_count} c`].filter(Boolean).join(", ");
    extra.push(h("small", { class: `lim ${l.met ? "" : "issue"}` }, `${l.label}: ${l.units} u / ${l.count} c (${want})`));
  }
  if (r.over?.length) extra.push(h("small", { class: "issue" }, r.over.map((o) => tr("{code} not counted ({x} limit)", { code: o.code, x: o.limit })).join("; ")));
  if (r.manual) extra.push(h("small", {}, r.note || tr("Check against the study scheme.")));
  return h("div", { class: "req", title: r.note || "" }, h("span", { class: mark[1] }, mark[0]), r.label, h("span", { class: "muted" }, r.needed ? `${r.units}/${r.needed}` : `${r.units}`), ...extra);
}

function renderGenericFit(checks, G) {
  if (G.variants.length > 1) {
    const fit = h("details", { class: "fold" }, h("summary", {}, h("span", {}, tr("Which {x} fits me?", { x: (G.variant_label || "stream").toLowerCase() }))), h("p", { class: "muted small" }, tr("Major units your plan already covers under each option.")));
    for (const v of G.variants) {
      const r = evaluateScheme(G, v.id, plan, { units: S.catalog_units, unitsFn: genericUnits, ...RULES });
      fit.append(h("div", { class: "fit" }, h("label", {}, v.label, h("meter", { min: 0, max: v.total_units, value: Math.min(r.majorUnits, v.total_units) })), h("span", { class: "muted" }, `${r.majorUnits}/${v.total_units}`)));
    }
    checks.append(fit);
  }
  checks.append(h("details", { class: "fold" }, h("summary", {}, h("span", {}, tr("About this study scheme"))), h("div", { class: "scheme-notes" },
    h("p", { class: "small" }, `${G.programme}, ${G.cohort}. `, h("a", { href: G.source, target: "_blank", rel: "noopener" }, tr("Official PDF")), G.updated ? h("span", { class: "muted" }, ` (${tr("updated {x}", { x: G.updated })})`) : null),
    h("p", { class: "note small" }, tr("Converted from the registry PDF by this site. The registry's PDF and your school's advice are what count.")),
    G.notes?.length ? h("details", {}, h("summary", { class: "small" }, tr("Notes ({n})", { n: G.notes.length })), h("ul", {}, G.notes.map((n) => h("li", {}, n)))) : null,
    G.review?.length ? h("details", {}, h("summary", { class: "small muted" }, tr("Conversion caveats ({n})", { n: G.review.length })), h("ul", { class: "muted" }, G.review.map((n) => h("li", {}, n)))) : null)));
}

// ---------- home dashboard ----------
function ring(doneF, planF, big, small) {
  const R = 62, len = 2 * Math.PI * R;
  const arc = (cls, f) => (f > 0.005 ? `<circle class="${cls}" cx="75" cy="75" r="${R}" stroke-dasharray="${(len * Math.min(1, f)).toFixed(1)} ${len.toFixed(1)}"/>` : "");
  const el = h("div", { class: "ring", role: "img", "aria-label": `${big} ${small}` });
  el.innerHTML = `<svg viewBox="0 0 150 150"><defs><linearGradient id="ring-grad" x1="0" y1="0" x2="1" y2="1"><stop offset="0" style="stop-color:var(--ring-a)"/><stop offset="1" style="stop-color:var(--ring-b)"/></linearGradient></defs>`
    + `<circle class="track" cx="75" cy="75" r="${R}"/>${arc("planned", planF)}${arc("done", doneF)}</svg>`;
  el.append(h("div", { class: "ring-label" }, h("b", {}, big), h("span", {}, small)));
  return el;
}
function groupBar(name, done, planned, need, hue) {
  const pct = (x) => `${Math.min(100, (x / need) * 100)}%`;
  return h("div", { class: "sub", style: `--h:${hue}` },
    h("div", { class: "gbar-head" }, h("b", {}, name), h("span", { class: "muted" }, `${planned} / ${need}`)),
    h("div", { class: "gbar" }, h("i", { class: "p", style: `width:${pct(planned)}` }), h("i", { class: "d", style: `width:${pct(done)}` })));
}
function groupUnits(result, group) {
  const list = result.requirements.filter((r) => r.group === group && r.needed);
  return { got: list.reduce((s, r) => s + Math.min(r.units, r.needed), 0), need: list.reduce((s, r) => s + r.needed, 0) };
}
function majorName() {
  const G = GS();
  if (plan.major === "ai") return "Artificial Intelligence" + (plan.stream !== "none" ? ` · ${STREAMS[plan.stream]}` : "");
  if (G) return G.programme + (G.variants.length > 1 ? ` · ${variantOf(G, plan.variant).label}` : "");
  return null;
}
function greeting() {
  const hr = new Date().getHours();
  return tr(hr >= 5 && hr < 12 ? "Good morning" : hr >= 12 && hr < 18 ? "Good afternoon" : "Good evening");
}
function renderHome() {
  const root = $("#home");
  root.innerHTML = "";
  const G = GS(), ai = plan.major === "ai", hasMajor = ai || !!G;
  const result = evaluatePlan();
  const doneRes = evaluatePlan({ ...plan, terms: plan.terms.map((c, i) => (i < plan.now ? c : [])), summers: plan.summers.map((c, y) => (summerOrder(y) < plan.now ? c : [])) });
  const planned = plan.terms.flat().filter((c) => !c.startsWith("@")).length;
  const name = majorName();
  root.append(h("div", { class: "home-hero" }, h("div", {},
    h("h1", {}, planned ? greeting() : tr("Welcome!")),
    h("p", {}, name ? `${name} · ${tr("next term")}: ${termLong(plan.now)}` : tr("Find courses, build your 4-year plan, and get suggestions for next term.")))));
  const grid = h("div", { class: "home-grid" });

  // First steps
  if (!hasMajor || !planned) {
    const sel = h("select", { "aria-label": tr("Major") });
    fillMajors(sel, { planner: true });
    sel.value = plan.major || "";
    sel.addEventListener("change", () => setMajor(sel.value));
    grid.append(h("div", { class: "panel onboard span-12" },
      h("div", { class: "empty-icon" }, icon("sparkle")),
      h("div", { class: "ob-text" }, h("h2", {}, hasMajor ? tr("Your plan is empty") : tr("Start with your major")),
        h("p", {}, hasMajor ? tr("Fill it with the official recommended courses, then change anything you like.") : tr("Choose your major, then fill your plan with the official recommended courses."))),
      h("div", { class: "ob-form" }, hasMajor ? null : sel, h("button", { type: "button", onclick: () => { fillRecommended(); if (plan.major && plan.major !== "other") showView("planner"); } }, icon("sparkle"), tr("Fill recommended plan")))));
  }

  // Progress
  const target = ai ? S.total_units : DEFAULT_DEGREE_UNITS;
  const prog = h("div", { class: "panel span-8" }, h("div", { class: "panel-head" }, h("h2", {}, tr("Progress to graduation")), h("a", { href: "#/plan" }, tr("Open plan"))));
  const bars = h("div", { class: "progress-side" },
    h("p", { class: "muted small", style: "margin:0" }, tr("{a} of {b} units planned", { a: result.totalUnits, b: target }),
      doneRes.totalUnits ? ` · ${tr("{n} done", { n: doneRes.totalUnits })}` : ""));
  if (hasMajor) {
    const majorNeed = ai ? S.major_units : result.majorNeeded;
    bars.append(groupBar(tr("Major"), Math.min(doneRes.majorUnits, majorNeed), Math.min(result.majorUnits, majorNeed), majorNeed, 252));
    const core = groupUnits(result, "core"), coreDone = groupUnits(doneRes, "core");
    if (core.need) bars.append(groupBar(tr("University Core"), coreDone.got, core.got, core.need, 32));
    const free = groupUnits(result, "free"), freeDone = groupUnits(doneRes, "free");
    if (free.need) bars.append(groupBar(tr("Free electives"), freeDone.got, free.got, free.need, 168));
    const reqs = result.requirements.filter((r) => r.group !== "free" || r.needed);
    if (!ai) bars.append(h("p", { class: "muted small", style: "margin:0" }, tr("Most CUHK-SZ degrees need at least 120 units; check your study scheme.")));
  } else bars.append(h("p", { class: "muted", style: "margin:0" }, tr("Choose your major to track each requirement.")));
  prog.append(h("div", { class: "progress-panel" }, ring(doneRes.totalUnits / target, result.totalUnits / target, `${Math.round(Math.min(1, result.totalUnits / target) * 100)}%`, tr("planned")), bars));
  grid.append(prog);

  // Next term
  const next = plan.terms[plan.now] || [];
  const nt = h("div", { class: "panel span-4" }, h("div", { class: "panel-head" }, h("h2", {}, tr("Next term")), h("span", { class: "tag accent" }, termName(plan.now))));
  if (next.length) {
    nt.append(h("ul", { class: "mini-list" }, next.map((code) => code.startsWith("@")
      ? h("li", { onclick: () => showView("planner") }, h("span", { class: "dot", style: "background: transparent; border: 1.5px dashed var(--muted)" }), h("span", { class: "mt muted" }, tr("Slot to choose")))
      : h("li", { class: "sub", style: hueStyle(code), "data-peek": CAT[code] || (C[code] && !C[code].slot) ? code : null, onclick: () => (CAT[code] || (C[code] && !C[code].slot)) && openCourse(code) }, h("span", { class: "dot" }), h("span", { class: "mc" }, code), h("span", { class: "mt" }, titleOf(code) || ""), h("span", { class: "mu" }, `${uOf(code)}u`)))),
      h("div", { class: "mini-foot" }, h("b", {}, unitsLabel(result.termUnits[plan.now])), h("a", { href: "#/plan" }, tr("Edit"))));
  } else {
    nt.append(h("p", { class: "muted" }, tr("Nothing planned for next term yet.")),
      h("div", { class: "actions" }, h("button", { class: "soft", type: "button", onclick: () => showView("advisor") }, icon("chat"), tr("Ask the advisor"))));
  }
  grid.append(nt);

  // Next step: one card, one action
  const issues = planIssues(result);
  if (planned) {
    const step = h("div", { class: "panel span-6 next-step" }, h("div", { class: "panel-head" }, h("h2", {}, tr("Next step"))));
    const go = (label, ic, view) => h("div", { class: "actions" }, h("button", { type: "button", onclick: () => showView(view) }, icon(ic), label));
    if (issues.length) step.append(h("div", { class: "bad-head" }, icon("alert"), issues.length === 1 ? tr("1 thing to fix") : tr("{n} things to fix", { n: issues.length })),
      h("ul", { class: "fix-list" }, issues.slice(0, 3).map((x) => h("li", {}, x))), go(tr("Fix in my plan"), "plan", "planner"));
    else if (result.placeholders.length) step.append(h("p", {}, tr("{n} open slots in your plan. Pick a course for each.", { n: result.placeholders.length })), go(tr("Choose courses"), "plan", "planner"));
    else step.append(h("div", { class: "good" }, icon("check"), tr("No problems with order or units")), h("p", { class: "muted" }, tr("Get picks for next term")), go(tr("Ask the advisor"), "chat", "advisor"));
    grid.append(step);
  }

  // Saved
  const sv = h("div", { class: `panel ${planned ? "span-6" : "span-12"}` }, h("div", { class: "panel-head" }, h("h2", {}, tr("Saved courses")), saved.length ? h("a", { href: "#/saved" }, tr("See all")) : null));
  if (saved.length) sv.append(h("ul", { class: "mini-list" }, saved.slice(0, 5).map((code) => h("li", { class: "sub", style: hueStyle(code), "data-peek": code, onclick: () => openCourse(code) },
    h("span", { class: "dot" }), h("span", { class: "mc" }, code), h("span", { class: "mt" }, titleOf(code) || ""), h("span", { class: "mu" }, `${CAT[code]?.units ?? C[code]?.units ?? ""}u`)))));
  else sv.append(h("p", { class: "muted" }, tr("Press the heart on any course to keep it here.")), h("a", { href: "#/courses" }, tr("Find courses")));
  grid.append(sv);

  root.append(grid);
  root.append(h("footer", { class: "home-attrib" }, attribution(), h("a", { href: "#/about" }, tr("About this project"))));

  // Phone only: language and sign-out live here (the bottom bar has no room).
  root.append(h("div", { class: "settings-row" },
    h("button", { class: "ghost", type: "button", onclick: () => setLang(LANG === "zh" ? "en" : "zh") }, icon("globe"), LANG === "zh" ? "English" : "中文"),
    h("button", { class: "ghost", type: "button", onclick: startTour }, icon("help"), tr("Quick tour")),
    ME.auth ? h("button", { class: "ghost", type: "button", onclick: logout }, icon("logout"), tr("Sign out")) : null));
}

// ---------- course preview: hover with a mouse; long-press on a phone opens it as a bottom sheet ----------
const peek = $("#peek"), peekBackdrop = $("#peek-backdrop");
let peekTimer = 0, hideTimer = 0, peekAnchor = null;
const isSheet = () => matchMedia("(max-width: 760px), (hover: none)").matches;
const previewable = (code) => !!code && (!!CAT[code] || !!(C[code] && !C[code].slot));

function peekBody(code, anchor) {
  const c = CAT[code] || {}, a = C[code] && !C[code].slot ? C[code] : null;
  const have = planCodes();
  const st = statusOf(code, have);
  const units = c.units ?? a?.units;
  const usual = a?.offerings?.usual_terms || [];
  const where = plan.terms.findIndex((t) => t.includes(code));
  const meta = [units != null ? unitsLabel(units) : null,
    a?.offerings ? (a.offerings.runs.length ? tr("Usually {x}", { x: offeredText(usual) }) : tr("Not run yet")) : null,
    c.level ? tr("{n}-level", { n: Math.min(c.level, 5000) }) : null].filter(Boolean).join(" · ");
  const status = where >= 0
    ? h("div", { class: "status in" }, h("i", { class: "sdot" }), h("span", {}, tr("In your plan: {x}", { x: termLong(where) })))
    : h("div", { class: `status ${st.kind}` }, h("i", { class: "sdot" }), h("span", {}, st.kind === "ok" ? tr("You can take it") : st.kind === "lock" ? tr("Not yet") : st.text));
  const notes = anchor?.closest(".card") ? peekNotes.get(code) || [] : [];
  const desc = c.desc || a?.sis?.description || a?.profile?.summary || "";
  const reqList = (groups) => h("ul", { class: "peek-req" }, groups.map((g) => {
    const met = g.some((x) => have.has(x));
    return h("li", { class: met ? "met" : "unmet" }, icon(met ? "check" : "lock"), h("span", {}, ...g.flatMap((k, i) => [i ? ` ${tr("or")} ` : "", courseLink(k)])));
  }));
  const codes = (list, max = 8) => h("div", { class: "peek-codes" }, ...list.slice(0, max).flatMap((k, i) => [i ? ", " : "", courseLink(k)]),
    list.length > max ? ` ${tr("+{n} more", { n: list.length - max })}` : "");
  const sec = (label, body) => h("div", { class: "peek-sec" }, h("span", { class: "sub-label" }, label), body);
  const unlocks = unlocksOf(code);
  const forMajor = majorBlocks()[code];
  return [
    h("div", { class: "peek-top" }, h("span", { class: "ccard-code" }, code), c.subject_name ? h("span", { class: "peek-subj" }, c.subject_name) : null,
      h("button", { class: "icon-btn peek-close", type: "button", "aria-label": tr("Close"), onclick: hidePeek }, icon("x"))),
    h("h3", {}, titleOf(code) || code),
    meta ? h("p", { class: "peek-meta" }, meta) : null,
    status,
    notes.length ? h("ul", { class: "peek-warn" }, notes.map((n) => h("li", {}, icon("alert"), h("span", {}, n)))) : null,
    desc ? h("p", { class: "peek-desc" }, desc) : null,
    c.prereq?.length ? sec(tr("Needs first"), reqList(c.prereq)) : CAT[code] ? h("p", { class: "peek-meta" }, tr("No prerequisites")) : null,
    c.coreq?.length ? sec(tr("Take with (same term or earlier)"), reqList(c.coreq)) : null,
    c.exclusion?.length ? sec(tr("Can't combine with"), codes(c.exclusion)) : null,
    unlocks.length ? sec(tr("Opens the way to"), codes(unlocks)) : null,
    forMajor ? h("p", { class: "peek-for" }, tr("Counts toward: {x}", { x: forMajor })) : null,
    h("div", { class: "peek-actions" },
      h("button", { class: "small", type: "button", onclick: (e) => { openTermMenu(e.currentTarget, code); hidePeek(); } }, icon("plus"), tr("Plan")),
      heartBtn(code),
      h("button", { class: "icon-btn", type: "button", title: tr("Compare"), "aria-label": tr("Compare"),
        onclick: () => { addToCompare(code); toast(tr("{code} added to Compare", { code })); } }, icon("compare")),
      h("a", { class: "peek-open", href: `#/course/${encodeURIComponent(code)}` }, tr("Open full page"), icon("arrow"))),
  ];
}
function placePeek(anchor) {
  const sheet = isSheet();
  peek.classList.toggle("sheet", sheet);
  peekBackdrop.hidden = !sheet;
  if (sheet) return;
  const r = anchor.getBoundingClientRect(), gap = 10, m = 12;
  const pw = peek.offsetWidth, ph = peek.offsetHeight;
  let left = r.right + gap, top = r.top;
  if (left + pw > innerWidth - m) left = r.left - gap - pw; // no room on the right: open on the left
  if (left < m) { // no room on either side: open below (or above)
    left = Math.min(Math.max(m, r.left), innerWidth - pw - m);
    top = r.bottom + gap;
    if (top + ph > innerHeight - m) top = r.top - gap - ph;
  }
  peek.style.left = `${left}px`;
  peek.style.top = `${Math.max(m, Math.min(top, innerHeight - ph - m))}px`;
}
function showPeek(anchor) {
  clearTimeout(hideTimer);
  const code = anchor.dataset.peek;
  if (!previewable(code) || !anchor.isConnected || document.body.classList.contains("is-dragging") || !$("#tour").hidden) return;
  peekAnchor = anchor;
  peek.setAttribute("style", hueStyle(code));
  peek.replaceChildren(...peekBody(code, anchor).filter(Boolean));
  peek.hidden = false;
  peek.scrollTop = 0;
  placePeek(anchor);
}
function hidePeek() {
  clearTimeout(peekTimer);
  clearTimeout(hideTimer);
  peek.hidden = true;
  peekBackdrop.hidden = true;
  peekAnchor = null;
}
document.addEventListener("pointerover", (e) => {
  if (e.pointerType !== "mouse") return;
  if (peek.contains(e.target)) { clearTimeout(hideTimer); return; }
  const anchor = e.target.closest("[data-peek]");
  if (!anchor) return;
  clearTimeout(hideTimer);
  if (anchor === peekAnchor && !peek.hidden) return;
  clearTimeout(peekTimer);
  peekTimer = setTimeout(() => showPeek(anchor), peek.hidden ? 450 : 160);
});
document.addEventListener("pointerout", (e) => {
  if (e.pointerType !== "mouse") return;
  const from = peek.contains(e.target) ? peek : e.target.closest("[data-peek]");
  if (!from) return;
  const to = e.relatedTarget;
  if (to && (from.contains(to) || peek.contains(to) || peekAnchor?.contains(to))) return;
  clearTimeout(peekTimer);
  if (!peek.hidden && !peek.classList.contains("sheet")) hideTimer = setTimeout(hidePeek, 240);
});
// Touch: long-press a course card (planner cards and shelf items already use long-press to drag).
let pressTimer = 0, pressFired = false;
document.addEventListener("pointerdown", (e) => {
  if (!peek.hidden && !peek.contains(e.target)) hidePeek();
  if (e.pointerType === "mouse") return;
  const anchor = e.target.closest("[data-peek]");
  if (!anchor || anchor.closest(".card, .drag-item") || e.target.closest("button, a, input, select")) return;
  const sx = e.clientX, sy = e.clientY;
  pressTimer = setTimeout(() => { pressTimer = 0; pressFired = true; showPeek(anchor); }, 450);
  const stop = (ev) => {
    if (ev.type === "pointermove" && Math.hypot(ev.clientX - sx, ev.clientY - sy) < 8) return;
    clearTimeout(pressTimer);
    if (pressFired) setTimeout(() => { pressFired = false; }, 400);
    removeEventListener("pointermove", stop);
    removeEventListener("pointerup", stop);
    removeEventListener("pointercancel", stop);
  };
  addEventListener("pointermove", stop);
  addEventListener("pointerup", stop);
  addEventListener("pointercancel", stop);
});
document.addEventListener("click", (e) => { if (pressFired && !peek.contains(e.target)) { e.preventDefault(); e.stopPropagation(); } }, true);
document.addEventListener("contextmenu", (e) => { if (pressFired || pressTimer) e.preventDefault(); });
document.addEventListener("scroll", (e) => { if (!peek.hidden && !peek.contains(e.target)) hidePeek(); }, true);
document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !peek.hidden) hidePeek(); });
addEventListener("hashchange", hidePeek);
addEventListener("resize", hidePeek);

// ---------- first-visit tour ----------
const TOUR = [
  { title: "Welcome!", text: "A 30-second tour of where everything is. You can replay it any time with \"Quick tour\"." },
  { sel: '.nav[data-route="home"]', title: "Home", text: "Your progress to graduation, next term's courses, and anything in your plan that needs fixing." },
  { sel: '.nav[data-route="courses"]', title: "Courses", text: "Search every course in SIS. Each card says if you can take it now. The heart saves it, + Plan puts it in a term." },
  { sel: '.nav[data-route="plan"]', title: "My plan", text: "Your 4-year plan. Press \"Fill recommended plan\" to start, then drag courses between terms. Problems show in the strip at the top." },
  { sel: '.nav[data-route="advisor"]', title: "Advisor", text: "Not sure what to take? Get next term's courses picked for your major, all meeting the prerequisites." },
  { sel: '.nav[data-route="saved"]', title: "Saved and Compare", text: "Courses you saved with the heart. Switch to Compare to see up to 4 side by side." },
  { sel: "#lang-toggle", title: "中文 / English", text: "Switch the interface language here." },
];
let tourStep = -1;
const isShown = (el) => !!el && el.getClientRects().length > 0 && getComputedStyle(el).visibility !== "hidden";
const tourSteps = () => TOUR.filter((st) => !st.sel || isShown($(st.sel)));
function startTour() { closeTermMenu(); tourStep = 0; $("#tour").hidden = false; showTourStep(); }
function endTour() { $("#tour").hidden = true; tourStep = -1; store.set("cx-toured", true); }
function showTourStep() {
  if (tourStep < 0) return;
  const steps = tourSteps();
  const st = steps[tourStep];
  if (!st) return endTour();
  const layer = $("#tour"), spot = $("#tour-spot"), tip = $("#tour-tip");
  const last = tourStep === steps.length - 1;
  tip.replaceChildren(
    h("div", { class: "tour-count" }, `${tourStep + 1} / ${steps.length}`),
    h("h2", { id: "tour-title" }, tr(st.title)),
    h("p", {}, tr(st.text)),
    h("div", { class: "tour-actions" },
      last ? h("span", {}) : h("button", { class: "link", type: "button", onclick: endTour }, tr("Skip tour")),
      h("span", { class: "grow" }),
      tourStep > 0 ? h("button", { class: "ghost small", type: "button", onclick: () => { tourStep--; showTourStep(); } }, tr("Previous")) : null,
      h("button", { class: "small", type: "button", "data-primary": "", onclick: () => { tourStep++; showTourStep(); } }, last ? tr("Finish") : tr("Next step"))));
  const el = st.sel ? $(st.sel) : null;
  layer.classList.toggle("no-spot", !el);
  spot.hidden = !el;
  if (!el) { tip.classList.add("center"); tip.style.left = tip.style.top = ""; }
  else {
    tip.classList.remove("center");
    const r = el.getBoundingClientRect(), pad = 6;
    Object.assign(spot.style, { left: `${r.left - pad}px`, top: `${r.top - pad}px`, width: `${r.width + pad * 2}px`, height: `${r.height + pad * 2}px` });
    const tw = tip.offsetWidth, th = tip.offsetHeight;
    const phone = innerWidth <= 760;
    const left = phone ? Math.max(12, Math.min(r.left + r.width / 2 - tw / 2, innerWidth - tw - 12)) : Math.min(r.right + 20, innerWidth - tw - 12);
    const top = phone ? Math.max(12, r.top - th - 20) : Math.max(12, Math.min(r.top + r.height / 2 - th / 2, innerHeight - th - 12));
    tip.style.left = `${left}px`;
    tip.style.top = `${top}px`;
  }
  tip.querySelector("[data-primary]").focus({ preventScroll: true });
}
$("#tour-start").addEventListener("click", startTour);
window.addEventListener("resize", showTourStep);
document.addEventListener("keydown", (e) => {
  if (tourStep < 0) return;
  if (e.key === "Escape") endTour();
  else if (e.key === "ArrowRight") { tourStep++; showTourStep(); }
  else if (e.key === "ArrowLeft" && tourStep > 0) { tourStep--; showTourStep(); }
});

initAdvisor({ h, $, $$, api, store, CAT, CATALOG, C, ME, SCHEMES, SCHOOL_NAMES, loadScheme, fillMajors, openCourse, showView,
  getPlan: () => plan, setPlan: (p) => { plan = p; savePlan(); }, renderPlanner, ensureTerms, termName, label, hueStyle, icon });

if (!/^#\//.test(location.hash)) history.replaceState(null, "", `#/${store.get("cx-route", "home")}`);
route();
if (!store.get("cx-toured", false)) setTimeout(startTour, 500);

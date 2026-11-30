// Study-scheme rules engine. Pure functions, no DOM: used live by the planner
// and tested with `node --test app/`.
//
// A plan is { terms: [[code, ...], ...], done: [code, ...] }. `done` holds
// courses already passed before term 0. A requirement item is a course code or
// an array of alternative codes (take one).
//
// Optional parts of a plan:
//   summer: true, summers: [[code, ...], ...]  summer session after year 1, 2, ...
//     (summer y sits between Y(y+1) T2 and the next year's T1: order 2y + 1.5)
//   exempt: ["ENG1001", "ENG1002"]  English courses the student is exempted from (one or
//     both). They count as passed for prerequisites and University Core but give no units:
//     the same number of units must be taken as free electives instead.

const isAlt = (item) => Array.isArray(item);
const flat = (items) => items.flatMap((i) => (isAlt(i) ? i : [i]));

// Free summer-session units over the whole degree.
export const SUMMER_FREE_UNITS = 6;
export const summerOrder = (y) => 2 * y + 1.5;
export const activeSummers = (plan) => (plan.summer ? plan.summers || [] : []);

// English courses a student can be exempted from.
export const EXEMPTABLE = ["ENG1001", "ENG1002"];
export const exemptCodes = (plan) => (plan.exempt || []).filter((c) => EXEMPTABLE.includes(c));

// Real course codes that fill a generic slot, e.g. PED1123 (Yoga) -> PED11XX.
export function canonical(scheme, code) {
  for (const [slot, pattern] of Object.entries(scheme.slot_patterns || {})) if (new RegExp(pattern).test(code)) return slot;
  return code;
}

// Units from the scheme, else from the SIS catalogue (scheme.catalog_units), else 3.
export function unitsOf(scheme, code) {
  const c = scheme.courses[code] ?? scheme.courses[canonical(scheme, code)];
  return c ? c.units : scheme.catalog_units?.[code] ?? 3;
}

// Checks that need no study scheme: ordering, corequisites, exclusions, units.
// Used for majors whose scheme is not loaded yet.
export function checkPlan(plan, { prereqs = {}, coreqs = {}, exclusions = {}, units = {} } = {}) {
  const bare = { courses: {}, slot_patterns: {}, catalog_units: units };
  const { term: termOf, duplicates, exempt } = indexPlan(bare, plan);
  const u = (c) => (exempt.has(c) ? 0 : unitsOf(bare, c));
  const preIssues = prereqIssues(plan, prereqs, termOf);
  const coIssues = coreqIssues(coreqs, termOf);
  const exIssues = exclusionIssues(exclusions, termOf);
  return {
    prereqIssues: preIssues,
    coreqIssues: coIssues,
    exclusionIssues: exIssues,
    duplicates,
    ...termTotals(plan, u),
    totalUnits: [...termOf.keys()].reduce((s, c) => s + u(c), 0),
    unknown: [...termOf.keys()].filter((c) => !(c in units) && !exempt.has(c)),
    exempt: [...exempt],
  };
}

// Units per term and per summer, and whether the summers go past the free units.
function termTotals(plan, u) {
  const sum = (codes) => codes.filter((c) => !c.startsWith("@")).reduce((s, c) => s + u(c), 0);
  const summerUnits = activeSummers(plan).map(sum);
  const summerTotal = summerUnits.reduce((s, x) => s + x, 0);
  return { termUnits: plan.terms.map(sum), summerUnits, summerTotal, summerOver: Math.max(0, summerTotal - SUMMER_FREE_UNITS) };
}

// Map code -> earliest term (-1 for done or exempt; summers have .5 orders). Duplicates are
// reported, except repeatable slots such as FREE, which are expanded to FREE#1, FREE#2...
function indexPlan(scheme, plan) {
  const term = new Map();
  const duplicates = [];
  const repeat = {};
  (plan.done || []).forEach((code) => term.set(canonical(scheme, code), -1));
  const exempt = new Set(exemptCodes(plan).filter((c) => !term.has(c)));
  exempt.forEach((code) => term.set(code, -1));
  const columns = plan.terms.map((codes, t) => [t, codes]);
  activeSummers(plan).forEach((codes, y) => columns.push([summerOrder(y), codes]));
  columns.sort((a, b) => a[0] - b[0]);
  columns.forEach(([t, codes]) => {
    for (const raw of codes) {
      if (raw.startsWith("@")) continue; // unfilled placeholder
      let code = canonical(scheme, raw);
      if (scheme.courses[code]?.repeatable) {
        repeat[code] = (repeat[code] || 0) + 1;
        code = `${code}#${repeat[code]}`;
      }
      if (term.has(code)) duplicates.push(code);
      else term.set(code, t);
    }
  });
  return { term, duplicates, exempt };
}

const baseCode = (code) => code.split("#")[0];

// Allocate a fixed list of items (codes / alternatives) from the taken set.
function allocateAll(scheme, items, taken, used) {
  const courses = [];
  const missing = [];
  for (const item of items) {
    const options = isAlt(item) ? item : [item];
    const hit = options.find((c) => taken.has(c) && !used.has(c));
    if (hit) {
      used.add(hit);
      courses.push(hit);
    } else {
      missing.push(item);
    }
  }
  const units = courses.reduce((s, c) => s + unitsOf(scheme, c), 0);
  return { courses, missing, units };
}

// Greedily allocate units from `pool` until `needed` is reached, honouring the
// shared cap on #-courses. Non-# courses go first so the cap bites last.
function allocateUnits(scheme, pool, needed, taken, used, hashState) {
  const hash = new Set(scheme.hash_courses);
  const candidates = [...new Set(pool)].filter((c) => taken.has(c) && !used.has(c));
  candidates.sort((a, b) => Number(hash.has(a)) - Number(hash.has(b)));
  const courses = [];
  let units = 0;
  for (const c of candidates) {
    if (units >= needed) break;
    const u = unitsOf(scheme, c);
    if (hash.has(c)) {
      if (hashState.used + u > scheme.hash_cap_units) {
        hashState.overflow.push(c);
        continue;
      }
      hashState.used += u;
    }
    used.add(c);
    courses.push(c);
    units += u;
  }
  return { courses, units };
}

function requirement(id, label, needed, alloc, extra = {}) {
  const missing = alloc.missing || [];
  return {
    id,
    label,
    needed,
    units: alloc.units,
    courses: alloc.courses,
    missing,
    met: alloc.units >= needed && missing.length === 0,
    ...extra,
  };
}

export function prereqIssues(plan, prereqs, termOf) {
  const issues = [];
  for (const [code, t] of termOf) {
    const groups = prereqs[baseCode(code)];
    if (!groups || t < 0) continue;
    const unmet = groups.filter((alts) => !alts.some((p) => termOf.has(p) && termOf.get(p) < t));
    if (unmet.length) issues.push({ code, term: t, unmet });
  }
  return issues;
}

// Corequisites may sit in the same term as the course (or earlier).
export function coreqIssues(prereqs, termOf) {
  const issues = [];
  for (const [code, t] of termOf) {
    const groups = prereqs[baseCode(code)];
    if (!groups || t < 0) continue;
    const unmet = groups.filter((alts) => !alts.some((p) => termOf.has(p) && termOf.get(p) <= t));
    if (unmet.length) issues.push({ code, term: t, unmet });
  }
  return issues;
}

// Pairs of planned courses where SIS says having one blocks the other.
export function exclusionIssues(exclusions, termOf) {
  const seen = new Set();
  const issues = [];
  for (const code of termOf.keys()) {
    for (const other of exclusions[baseCode(code)] || []) {
      const key = [baseCode(code), other].sort().join("+");
      if (termOf.has(other) && !seen.has(key)) {
        seen.add(key);
        issues.push({ code: baseCode(code), other });
      }
    }
  }
  return issues;
}

export function evaluate(scheme, plan, { stream = "none", prereqs = {}, coreqs = {}, exclusions = {} } = {}) {
  const { term: termOf, duplicates, exempt } = indexPlan(scheme, plan);
  // Exempted courses fill their requirement but give no units, so the block needs that much less.
  const original = scheme;
  const exemptUnits = (items) => flat(items).filter((c) => exempt.has(c)).reduce((s, c) => s + unitsOf(original, c), 0);
  if (exempt.size) scheme = { ...scheme, courses: { ...scheme.courses, ...Object.fromEntries([...exempt].filter((c) => scheme.courses[c]).map((c) => [c, { ...scheme.courses[c], units: 0 }])) } };
  const taken = new Set(termOf.keys());
  const used = new Set();
  const hashState = { used: 0, overflow: [] };
  const reqs = [];

  const sp = allocateAll(scheme, scheme.school_package.all, taken, used);
  reqs.push(requirement("school_package", scheme.school_package.label, scheme.school_package.units, sp, { group: "major" }));

  const mr = allocateAll(scheme, scheme.major_required.all, taken, used);
  reqs.push(requirement("major_required", scheme.major_required.label, scheme.major_required.units, mr, { group: "major" }));

  if (stream === "none") {
    const ns = scheme.no_stream;
    const core = allocateUnits(scheme, ns.core_electives, ns.core_elective_min_units, taken, used, hashState);
    reqs.push(requirement("core_electives", `Core AIE electives (≥${ns.core_elective_min_units} units)`, ns.core_elective_min_units, core, { group: "major", options: ns.core_electives }));
    const pool = [
      ...ns.core_electives,
      ...scheme.hash_courses,
      "AIE4100",
      ...Object.values(scheme.streams).flatMap((s) => [...flat(s.required), ...s.electives]),
    ];
    const rest = allocateUnits(scheme, pool, ns.electives_units - core.units, taken, used, hashState);
    reqs.push(requirement("other_electives", "Other major electives", ns.electives_units - ns.core_elective_min_units, { courses: rest.courses, units: rest.units + Math.max(0, core.units - ns.core_elective_min_units) }, { group: "major" }));
  } else {
    const s = scheme.streams[stream];
    if (!s) throw new Error(`Unknown stream: ${stream}`);
    const req = allocateAll(scheme, s.required, taken, used);
    reqs.push(requirement("stream_required", `${s.label}: required`, s.required_units, req, { group: "major" }));
    const el = allocateUnits(scheme, s.electives, s.electives_units, taken, used, hashState);
    reqs.push(requirement("stream_electives", `${s.label}: electives`, s.electives_units, el, { group: "major", options: s.electives }));
  }

  let movedUnits = 0; // units of exempted courses, to be taken as free electives instead
  for (const block of scheme.university_core) {
    const alloc = allocateAll(scheme, block.all, taken, used);
    const off = exemptUnits(block.all);
    movedUnits += off;
    reqs.push(requirement(`core_${block.id}`, block.label, block.units - off, alloc, { group: "core", ...(off ? { exemptUnits: off } : {}) }));
  }

  // Everything not used above is a free elective (FREE#n slots included).
  const freeCourses = [...taken].filter((c) => !used.has(c) && !exempt.has(c));
  const freeUnits = freeCourses.reduce((s, c) => s + unitsOf(scheme, baseCode(c)), 0);
  reqs.push(requirement("free", "Free electives", scheme.free_elective_units + movedUnits, { courses: freeCourses, units: freeUnits }, { group: "free", ...(movedUnits ? { exemptUnits: movedUnits } : {}) }));

  const totals = termTotals(plan, (c) => unitsOf(scheme, c));
  const termUnits = totals.termUnits;
  const totalUnits = [...taken].reduce((s, c) => s + unitsOf(scheme, baseCode(c)), 0);
  const majorUnits = reqs.filter((r) => r.group === "major").reduce((s, r) => s + r.units, 0);
  const unknown = [...taken].map(baseCode).filter((c) => !scheme.courses[c]);
  const placeholders = [...plan.terms, ...activeSummers(plan)].flat().filter((c) => c.startsWith("@"));
  const issues = prereqIssues(plan, prereqs, termOf);
  const coIssues = coreqIssues(coreqs, termOf);
  const exIssues = exclusionIssues(exclusions, termOf);
  const majorMet = reqs.filter((r) => r.group === "major").every((r) => r.met) && majorUnits >= scheme.major_units;

  return {
    stream,
    requirements: reqs,
    prereqIssues: issues,
    coreqIssues: coIssues,
    exclusionIssues: exIssues,
    duplicates,
    hashOverflow: hashState.overflow,
    unknown,
    placeholders,
    ...totals,
    overloadedTerms: termUnits.map((u, i) => (u > scheme.max_units_per_term_warning ? i : -1)).filter((i) => i >= 0),
    majorUnits,
    totalUnits,
    exempt: [...exempt],
    majorComplete: majorMet,
    complete: majorMet && reqs.every((r) => r.met) && totalUnits >= scheme.total_units && issues.length + coIssues.length + exIssues.length === 0,
  };
}

// Turn a recommended pattern into a plan: 'A|B' becomes A, '@slot' tokens stay
// as placeholders for the user to fill.
export function patternToPlan(scheme, stream) {
  const pattern = scheme.recommended_patterns[stream];
  if (!pattern) throw new Error(`No recommended pattern for ${stream}`);
  return { terms: pattern.map((codes) => codes.map((c) => c.split("|")[0])), done: [] };
}

// Which pool a placeholder may be filled from.
export function placeholderOptions(scheme, stream, token) {
  if (token === "@core") return scheme.no_stream.core_electives;
  if (token === "@stream") return scheme.streams[stream].electives;
  if (token === "@elective") {
    const all = Object.values(scheme.streams).flatMap((s) => [...flat(s.required), ...s.electives]);
    return [...new Set([...scheme.no_stream.core_electives, "AIE4100", ...all, ...scheme.hash_courses])];
  }
  return [];
}

// ---------------------------------------------------------------------------
// Generic study schemes (docs/scheme-format.md): every major except the
// hand-built AI scheme above. An entry is a list of options; an option is a
// code or a list of codes that must all be taken.

// University Core is the same for every programme. Each slot takes one course
// matching `re` (real codes, or the planner's placeholder codes like GEB).
export const UNIVERSITY_CORE = [
  { id: "chinese", label: "Chinese", units: 3, slots: [{ label: "CHI1000 (or a CLC course for international students)", re: "^(CHI1000|CLC\\d{4})$", suggest: "CHI1000" }] },
  { id: "english", label: "English", units: 12, slots: [
    { label: "ENG1001", re: "^ENG1001[A-Z]?$", suggest: "ENG1001" }, { label: "ENG1002", re: "^ENG1002[A-Z]?$", suggest: "ENG1002" },
    { label: "ENG2001", re: "^ENG2001[A-Z]?$", suggest: "ENG2001" }, { label: "ENG2002 (B/H/S)", re: "^ENG2002[A-Z]?$", suggest: "ENG2002S" }] },
  { id: "dai", label: "Digital and AI Literacy", units: 1, slots: [{ label: "DAI1000", re: "^DAI1000$", suggest: "DAI1000" }] },
  { id: "pe", label: "PE and Health", units: 2, slots: [
    { label: "Physical Education (PED11xx)", re: "^PED11(\\d\\d[A-Z]?|XX)$", suggest: "PED11XX" }, { label: "Fitness and Health (PED12xx)", re: "^PED12(\\d\\d[A-Z]?|XX)$", suggest: "PED12XX" }] },
  { id: "ge", label: "General Education", units: 18, slots: [
    { label: "GFH1000", re: "^GFH1000$", suggest: "GFH1000" }, { label: "GFN1000", re: "^GFN1000$", suggest: "GFN1000" },
    { label: "GE Area A", re: "^GEA(\\d{4})?$", suggest: "GEA" }, { label: "GE Area B", re: "^GEB(\\d{4})?$", suggest: "GEB" },
    { label: "GE Area C", re: "^GEC(\\d{4})?$", suggest: "GEC" }, { label: "GE Area D", re: "^GED(\\d{4})?$", suggest: "GED" }] },
];
export const isCoreCode = (code) => UNIVERSITY_CORE.some((b) => b.slots.some((s) => new RegExp(s.re).test(code)));

const optionsOf = (entry) => entry.map((o) => (Array.isArray(o) ? o : [o]));
export const entryCodes = (entries) => entries.flatMap((e) => optionsOf(e).flat());
export const entryLabel = (entry) => optionsOf(entry).map((o) => o.join(" + ")).join(" or ");

export function variantOf(scheme, variantId) {
  return scheme.variants.find((v) => v.id === variantId) || scheme.variants[0];
}

// Does `code` belong to a units block's pool (listed codes or a regex pattern)?
function poolTest(block) {
  const listed = new Set(entryCodes(block.courses || []));
  const res = (block.patterns || []).map((p) => new RegExp(p));
  return (code) => listed.has(code) || res.some((r) => r.test(code));
}
function limitTest(limit) {
  const listed = new Set(limit.courses || []);
  const res = (limit.patterns || []).map((p) => new RegExp(p));
  return (code) => listed.has(code) || res.some((r) => r.test(code));
}

// All courses a block can be filled from; `allCodes` resolves patterns.
export function blockPool(block, allCodes = []) {
  if (block.rule === "units") { const t = poolTest(block); return [...new Set([...entryCodes(block.courses || []), ...allCodes.filter(t)])]; }
  return [...new Set(entryCodes(block.courses || []))];
}

function takeEntry(entry, taken, used) {
  const hit = optionsOf(entry).find((o) => o.every((c) => taken.has(c) && !used.has(c)));
  if (hit) hit.forEach((c) => used.add(c));
  return hit;
}

function evalBlock(block, taken, used, units) {
  const base = { id: block.id, label: block.label, needed: block.units, group: "major", rule: block.rule, block, note: block.note };
  if (block.rule === "all" || block.rule === "choose") {
    const courses = [], missing = [];
    let done = 0;
    const need = block.rule === "all" ? block.courses.length : block.count;
    for (const entry of block.courses) {
      const hit = block.rule === "choose" && done >= need ? null : takeEntry(entry, taken, used);
      if (hit) { courses.push(...hit); done++; } else missing.push(entry);
    }
    const u = courses.reduce((s, c) => s + units(c), 0);
    return { ...base, courses, units: u, missing: block.rule === "all" ? missing : [], remainingCount: Math.max(0, need - done),
      options: block.rule === "choose" ? missing : undefined, met: done >= need };
  }
  if (block.rule === "units") {
    const inPool = poolTest(block);
    const limits = (block.limits || []).map((l) => ({ ...l, test: limitTest(l), units: 0, count: 0 }));
    const prio = (c) => limits.filter((l) => (l.min_units || l.min_count) && l.test(c)).length;
    const cands = [...taken].filter((c) => !used.has(c) && inPool(c)).sort((a, b) => prio(b) - prio(a) || a.localeCompare(b));
    const minsMet = () => limits.every((l) => (l.min_units == null || l.units >= l.min_units) && (l.min_count == null || l.count >= l.min_count));
    const courses = [], over = [];
    let got = 0;
    for (const c of cands) {
      if (got >= block.units && minsMet()) break;
      const u = units(c);
      const blocked = limits.find((l) => l.test(c) && ((l.max_units != null && l.units + u > l.max_units) || (l.max_count != null && l.count + 1 > l.max_count)));
      if (blocked) { over.push({ code: c, limit: blocked.label }); continue; }
      used.add(c); courses.push(c); got += u;
      for (const l of limits) if (l.test(c)) { l.units += u; l.count += 1; }
    }
    const limitStatus = limits.map((l) => ({ label: l.label, units: l.units, count: l.count, min_units: l.min_units, max_units: l.max_units, min_count: l.min_count, max_count: l.max_count,
      met: (l.min_units == null || l.units >= l.min_units) && (l.min_count == null || l.count >= l.min_count) }));
    return { ...base, courses, units: got, missing: [], over, limits: limitStatus, remainingUnits: Math.max(0, block.units - got), met: got >= block.units && minsMet() };
  }
  return { ...base, courses: [], units: 0, missing: [], manual: true, met: false };
}

// `waived(code)`: units a slot's course would have had when the student is exempted from it.
export function evaluateCore(taken, used, units, waived = () => 0) {
  return UNIVERSITY_CORE.map((b) => {
    const courses = [], missing = [];
    for (const slot of b.slots) {
      const re = new RegExp(slot.re);
      const hit = [...taken].sort().find((c) => re.test(c) && !used.has(c));
      if (hit) { used.add(hit); courses.push(hit); } else missing.push(slot);
    }
    const u = courses.reduce((s, c) => s + units(c), 0);
    const off = courses.reduce((s, c) => s + waived(c), 0);
    return { id: `core_${b.id}`, label: b.label, needed: b.units - off, units: u, ...(off ? { exemptUnits: off } : {}), courses, missing: missing.map((s) => s.label), missingSlots: missing, group: "core", met: missing.length === 0 };
  });
}

// Same result shape as evaluate(), for a generic scheme.
export function evaluateScheme(scheme, variantId, plan, { units = {}, unitsFn, prereqs = {}, coreqs = {}, exclusions = {}, maxTermUnits = 18 } = {}) {
  const variant = variantOf(scheme, variantId);
  const bare = { courses: {}, slot_patterns: {} };
  const { term: termOf, duplicates, exempt } = indexPlan(bare, plan);
  const taken = new Set(termOf.keys());
  const used = new Set();
  const u0 = unitsFn || ((c) => scheme.units?.[c] ?? units[c] ?? 3);
  const u = (c) => (exempt.has(c) ? 0 : u0(c));
  const requirements = variant.blocks.map((b) => evalBlock(b, taken, used, u));
  const core = evaluateCore(taken, used, u, (c) => (exempt.has(c) ? u0(c) : 0));
  requirements.push(...core);
  const moved = core.reduce((s, r) => s + (r.exemptUnits || 0), 0);
  const freeCourses = [...taken].filter((c) => !used.has(c) && !exempt.has(c));
  const freeUnits = freeCourses.reduce((s, c) => s + u(c), 0);
  requirements.push({ id: "free", label: "Other courses (free electives)", needed: moved, units: freeUnits, courses: freeCourses, missing: [], group: "free", met: freeUnits >= moved, ...(moved ? { exemptUnits: moved } : {}) });
  const specializations = (scheme.specializations || []).map((sp) => {
    const codes = new Set(entryCodes(sp.courses));
    const hit = [...taken].filter((c) => codes.has(c));
    const got = sp.min_count != null ? hit.length : hit.reduce((s, c) => s + u(c), 0);
    const need = sp.min_count ?? sp.min_units;
    return { id: sp.id, label: sp.label, got, need, by: sp.min_count != null ? "courses" : "units", met: got >= need, note: sp.note };
  });
  const totals = termTotals(plan, u);
  const termUnits = totals.termUnits;
  const major = requirements.filter((r) => r.group === "major");
  const majorUnits = major.reduce((s, r) => s + r.units, 0);
  const pre = prereqIssues(plan, prereqs, termOf), co = coreqIssues(coreqs, termOf), ex = exclusionIssues(exclusions, termOf);
  const majorComplete = major.every((r) => r.met || r.manual) && majorUnits >= variant.total_units;
  return {
    scheme: scheme.id, variant: variant.id, requirements, specializations,
    prereqIssues: pre, coreqIssues: co, exclusionIssues: ex, duplicates, hashOverflow: [],
    unknown: [...taken].filter((c) => !(c in units) && !(c in (scheme.units || {})) && !isCoreCode(c)),
    placeholders: [...plan.terms, ...activeSummers(plan)].flat().filter((c) => c.startsWith("@")),
    ...totals, exempt: [...exempt], overloadedTerms: termUnits.map((x, i) => (x > maxTermUnits ? i : -1)).filter((i) => i >= 0),
    majorUnits, majorNeeded: variant.total_units, totalUnits: [...taken].reduce((s, c) => s + u(c), 0),
    majorComplete, manual: major.filter((r) => r.manual).map((r) => r.label),
    complete: majorComplete && requirements.every((r) => r.met || r.manual) && pre.length + co.length + ex.length === 0,
  };
}

export const termIndex = (label) => {
  const m = /^Y(\d) (T([12])|Summer)$/.exec(label);
  if (!m) return -1;
  return (Number(m[1]) - 1) * 2 + (m[3] ? Number(m[3]) - 1 : 1);
};
export const termName = (i) => (Number.isInteger(i) ? `Y${Math.floor(i / 2) + 1} T${(i % 2) + 1}` : `Y${Math.floor(i / 2) + 1} Summer`);

// Recommended pattern -> plan terms. Concrete entries take their first option;
// "any N electives" become "@<block>" placeholders. Summer items go to T2.
export function schemePattern(scheme, variantId, nTerms = 8) {
  const variant = variantOf(scheme, variantId);
  const pattern = scheme.pattern?.[variant.id] || [];
  const terms = Array.from({ length: Math.max(nTerms, ...pattern.map((p) => termIndex(p.term) + 1)) }, () => []);
  for (const p of pattern) {
    const t = termIndex(p.term);
    if (t < 0) continue;
    for (const it of p.items) {
      // "select one of A/B/C" repeated over several terms: take a different option each time
      if (it.courses) for (const e of it.courses) { const placed = new Set(terms.flat()); terms[t].push(...(optionsOf(e).find((o) => !o.some((c) => placed.has(c))) || optionsOf(e)[0])); }
      else for (let i = 0; i < (it.count || Math.max(1, Math.round((it.units || 3) / 3))); i++) terms[t].push(`@${it.block}`);
    }
  }
  return terms;
}

// The term(s) a scheme's pattern recommends for a code, e.g. ["Y2 T1"].
export function patternTerms(scheme, variantId, code) {
  const variant = variantOf(scheme, variantId);
  return (scheme.pattern?.[variant.id] || []).filter((p) => p.items.some((it) => it.courses && entryCodes(it.courses).includes(code))).map((p) => p.term);
}

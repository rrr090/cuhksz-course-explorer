// Next-term advisor, rule-based part. Pure functions, no DOM (tested with node).
//
// Given a study scheme, what the student has done and the term they are
// planning, it lists every course they may take (SIS prerequisites met, no
// exclusion hit), scores each by what it does for the degree, and fills the
// term greedily up to the unit cap. The AI advisor (server) only re-ranks
// these candidates; it cannot add courses that fail the checks here.

import { UNIVERSITY_CORE, blockPool, entryCodes, entryLabel, evaluateScheme, patternTerms, termIndex, termName, variantOf } from "./rules.js";

const levelOf = (code) => { const m = /\d/.exec(code); return m ? Number(code[m.index]) : 0; };

// What is still open in the scheme, given courses already done.
export function openRequirements(scheme, variantId, have, opts) {
  const r = evaluateScheme(scheme, variantId, { terms: [[...have]], done: [] }, opts);
  return r.requirements.filter((x) => !x.met && !x.manual && x.group !== "free").map((x) => {
    if (x.group === "core") return `${x.label}: ${x.missing.join(", ")}`;
    if (x.rule === "all") return `${x.label}: ${x.missing.map(entryLabel).join(", ")}`;
    if (x.rule === "choose") return `${x.label}: ${x.remainingCount} more of ${x.options.map(entryLabel).join(", ")}`;
    const lim = (x.limits || []).filter((l) => !l.met).map((l) => `${l.label} needs ${l.min_units != null ? `${l.min_units - l.units} more units` : `${l.min_count - l.count} more courses`}`);
    return `${x.label}: ${x.remainingUnits} more units${lim.length ? ` (${lim.join("; ")})` : ""}`;
  }).concat(r.requirements.filter((x) => x.manual).map((x) => `${x.label}: check by hand (${x.note || "see study scheme"})`));
}

// role of each code in the open requirements: { code -> [{kind, block, label, key, weight}] }
function roles(scheme, variantId, have, opts, allCodes, { international = false } = {}) {
  const r = evaluateScheme(scheme, variantId, { terms: [[...have]], done: [] }, opts);
  const out = new Map();
  const add = (code, role) => { if (!out.has(code)) out.set(code, []); out.get(code).push(role); };
  for (const req of r.requirements) {
    if (req.met || req.manual || req.group === "free") continue;
    if (req.group === "core") {
      // English is a sequence: only the next course. PE and GE areas are slots.
      const slots = req.id === "core_english" ? req.missingSlots.slice(0, 1) : req.missingSlots;
      for (const slot of slots) {
        const key = `core:${req.id}:${slot.label}`;
        const role = { kind: "core", label: `University Core: ${req.label}`, key };
        if (req.id === "core_chinese") add(international ? "CLC1101" : "CHI1000", role);
        else if (req.id === "core_english") add(slot.suggest === "ENG2002S" ? `ENG2002${{ SME: "B", HSS: "H", MUS: "H" }[scheme.school] || "S"}` : slot.suggest, role);
        else if (req.id === "core_ge") {
          const re = new RegExp(slot.re);
          for (const c of allCodes) if (re.test(c)) add(c, { kind: "ge", label: `General Education (${slot.label})`, key });
        } else add(slot.suggest, role);
      }
      continue;
    }
    if (req.rule === "all") req.missing.forEach((e, i) => entryCodes([e]).forEach((c) => add(c, { kind: "required", label: req.label, block: req.id, key: `${req.id}:${i}` })));
    else if (req.rule === "choose") req.options.forEach((e, i) => entryCodes([e]).forEach((c) => add(c, { kind: "choose", label: req.label, block: req.id, key: `${req.id}:c${i}`, quota: req.remainingCount })));
    else if (req.rule === "units") {
      const needMin = (req.limits || []).filter((l) => !l.met);
      const block = req.block;
      for (const c of blockPool(block, allCodes)) {
        const inMin = needMin.some((l) => (l.courses || []).includes(c) || (l.patterns || []).some((p) => new RegExp(p).test(c)));
        add(c, { kind: "elective", label: req.label, block: req.id, key: `${req.id}`, remaining: req.remainingUnits || 3, minLimit: inMin });
      }
    }
  }
  return { roles: out, status: r };
}

// Courses that list `code` as a prerequisite and matter for this scheme.
function unlocks(code, prereqs, schemeCodes, have) {
  const out = [];
  for (const [k, groups] of Object.entries(prereqs)) if (!have.has(k) && schemeCodes.has(k) && groups.some((g) => g.includes(code))) out.push(k);
  return out;
}

/**
 * @param o.scheme, o.variant   generic scheme + variant id
 * @param o.have                Set of codes passed / in progress before the target term
 * @param o.term                target term index (0 = Y1 T1)
 * @param o.catalog             { code -> {title, units, prereq, coreq, exclusion, career, desc} }
 * @param o.maxUnits            unit cap for the term
 * @param o.interest            { code -> 0..1 } from /api/search
 * @param o.avoid               Set of codes not to suggest
 * @param o.offered             code -> [1,2,...] usual terms, or null when unknown
 */
export function recommend(o) {
  const { scheme, variant, have, term, maxUnits = 18, interest = {}, avoid = new Set(), offered = () => null, international = false } = o;
  const slot = (title, units) => ({ title, units, career: "Undergraduate", prereq: [], coreq: [], exclusion: [], desc: "Pick any sport in SIS course registration." });
  const catalog = { ...o.catalog, PED11XX: slot("Physical Education (any PED11xx sport)", 1), PED12XX: slot("Fitness and Health (any PED12xx course)", 1) };
  const units = Object.fromEntries(Object.entries(catalog).map(([k, c]) => [k, typeof c.units === "number" ? c.units : 3]));
  const unitsFn = (c) => scheme.units?.[c] ?? units[c] ?? (/^PED1[12]/.test(c) ? 1 : 3);
  const opts = { units, unitsFn };
  const allCodes = Object.keys(catalog).filter((c) => catalog[c].career === "Undergraduate");
  const prereqs = Object.fromEntries(Object.entries(catalog).filter(([, c]) => c.prereq?.length).map(([k, c]) => [k, c.prereq]));
  const { roles: R, status } = roles(scheme, variant, have, opts, allCodes, { international });
  const v = variantOf(scheme, variant);
  const schemeCodes = new Set(v.blocks.flatMap((b) => entryCodes(b.courses || [])));
  const year = Math.floor(term / 2) + 1, half = (term % 2) + 1;

  const eligible = (code) => {
    const c = catalog[code];
    if (!c || have.has(code) || avoid.has(code)) return false;
    if ((c.prereq || []).some((g) => !g.some((p) => have.has(p)))) return false;
    if ((c.exclusion || []).some((x) => have.has(x))) return false;
    return true;
  };

  const cands = [];
  const seen = new Set([...R.keys(), ...Object.keys(interest)]);
  for (const code of seen) {
    if (!eligible(code)) continue;
    const c = catalog[code];
    const rs = R.get(code) || [];
    const reasons = [], warnings = [];
    let score = 0, kind = "free", label = "";
    const best = rs.find((x) => x.kind === "required") || rs.find((x) => x.kind === "choose") || rs.find((x) => x.kind === "core") || rs.find((x) => x.kind === "elective") || rs.find((x) => x.kind === "ge");
    if (best) {
      kind = best.kind; label = best.label;
      score += { required: 100, choose: 70, core: 55, elective: 40, ge: 25 }[kind];
      if (kind === "core" && year <= 2) score += year === 1 ? 30 : 20;
      if (/\d{4}H$/.test(code)) score -= 4; // honours version: the regular one first
      if (best.minLimit) score += 15;
      reasons.push({ required: `Required: ${label}`, choose: `Counts toward ${label}`, core: label, elective: `Elective: ${label}`, ge: label }[kind]);
    }
    const pt = patternTerms(scheme, variant, code).map(termIndex).filter((t) => t >= 0);
    if (pt.length) {
      const nearest = pt.reduce((a, b) => (Math.abs(b - term) < Math.abs(a - term) ? b : a));
      if (nearest === term) { score += 50; reasons.push(`The study scheme recommends it in ${termName(term)}`); }
      else if (nearest < term) { score += 40; reasons.push(`Behind schedule: recommended in ${termName(nearest)}`); }
      else { score -= nearest - term > 1 ? 15 * (nearest - term) : 8; reasons.push(`Recommended later, in ${termName(nearest)}`); }
      if (!pt.some((t) => (t % 2) + 1 === half)) { score -= 25; warnings.push(`Scheme places it in Term ${(pt[0] % 2) + 1}; check it runs in Term ${half}`); }
    }
    const runs = offered(code);
    if (runs?.length && !runs.includes(half)) { score -= 35; warnings.push(`Usually runs in ${runs.map((t) => (t === 3 ? "Summer" : `Term ${t}`)).join("/")}`); }
    const opens = unlocks(code, prereqs, schemeCodes, have);
    if (opens.length && kind !== "free") { score += Math.min(36, opens.length * 6); reasons.push(`Opens ${opens.length} later course${opens.length > 1 ? "s" : ""} in your major: ${opens.slice(0, 4).join(", ")}${opens.length > 4 ? "…" : ""}`); }
    const lvl = levelOf(code);
    if (lvl > year + 1) score -= 15 * (lvl - year - 1);
    const fit = interest[code] || 0;
    if (fit > 0) { score += Math.round(45 * fit); if (fit > 0.25) reasons.push("Matches your interests"); }
    if (kind === "free" && fit < 0.25) continue; // unrelated free electives are noise
    if (kind === "free") reasons.push("Free elective (does not count toward your major)");
    const coreq = (c.coreq || []).filter((g) => !g.some((p) => have.has(p)));
    cands.push({ code, title: c.title, units: unitsFn(code), kind, block: label, roleKey: best?.key, role: best, score, reasons, warnings, coreq, desc: c.desc || "", opens: opens.length, exclusion: c.exclusion || [] });
  }
  cands.sort((a, b) => b.score - a.score || a.code.localeCompare(b.code));

  // Greedy fill: one course per requirement entry/slot, electives up to what is open.
  const picks = [], usedKeys = new Map(), blockUnits = new Map();
  let total = 0;
  const pickedCodes = () => new Set(picks.map((p) => p.code));
  const fits = (cand, extra = 0) => total + cand.units + extra <= maxUnits + 1e-9;
  const clashes = (cand) => picks.some((p) => cand.exclusion.includes(p.code) || p.exclusion.includes(cand.code));
  const roleFree = (cand) => {
    if (!cand.role) return true;
    if (cand.kind === "elective") return (blockUnits.get(cand.roleKey) || 0) < (cand.role.remaining || 0);
    const used = usedKeys.get(cand.roleKey) || 0;
    return used < (cand.kind === "choose" ? cand.role.quota || 1 : 1) && !(cand.kind === "choose" && picks.some((p) => p.roleKey === cand.roleKey && p.code === cand.code));
  };
  const take = (cand) => {
    picks.push(cand); total += cand.units;
    if (cand.kind === "elective") blockUnits.set(cand.roleKey, (blockUnits.get(cand.roleKey) || 0) + cand.units);
    else if (cand.roleKey) usedKeys.set(cand.roleKey, (usedKeys.get(cand.roleKey) || 0) + 1);
  };
  const sameEntry = (cand) => cand.kind !== "elective" && cand.kind !== "choose" && picks.some((p) => p.roleKey && p.roleKey === cand.roleKey);
  for (const cand of cands) {
    if (picks.length >= 8 || total >= maxUnits) break;
    if (cand.score < 30 && total >= 12) continue; // do not pad a full term with weak fits
    if (pickedCodes().has(cand.code) || !fits(cand) || clashes(cand) || sameEntry(cand) || !roleFree(cand)) continue;
    if (cand.coreq.length) { // bring an eligible corequisite along, or skip
      const partner = cand.coreq.map((g) => cands.find((x) => g.includes(x.code) && !pickedCodes().has(x.code))).filter(Boolean);
      if (partner.length < cand.coreq.length || !fits(cand, partner.reduce((s, p) => s + p.units, 0))) continue;
      take(cand);
      partner.forEach((p) => { if (!pickedCodes().has(p.code)) { p.reasons = [...p.reasons, `Corequisite of ${cand.code}`]; take(p); } });
      continue;
    }
    take(cand);
  }
  const chosen = pickedCodes();
  return {
    picks, total, maxUnits, term, termLabel: termName(term),
    alternatives: cands.filter((c) => !chosen.has(c.code)).slice(0, 8),
    candidates: cands.slice(0, 45),
    open: openRequirements(scheme, variant, have, opts),
    majorUnits: status.majorUnits, majorNeeded: status.majorNeeded,
  };
}

// ---------------------------------------------------------------- free-text helpers (guided chat, form)

export const CODE_RE = /\b([A-Z]{2,5}) ?(\d{4}[A-Z]{0,2})\b/g;
export function codesIn(text) {
  return [...new Set([...(text || "").toUpperCase().matchAll(CODE_RE)].map((m) => m[1] + m[2]))];
}

// "Y2 T1", "year 2 term 1", "2nd year, second term", "大二上" -> term index, or -1.
export function parseTerm(text) {
  const t = (text || "").toLowerCase();
  let m = /y(?:ear)?\s*(\d)\s*,?\s*(?:t(?:erm)?|s(?:em(?:ester)?)?)\s*(\d)/.exec(t);
  if (m) return (Number(m[1]) - 1) * 2 + Number(m[2]) - 1;
  const ord = { first: 1, "1st": 1, second: 2, "2nd": 2, third: 3, "3rd": 3, fourth: 4, "4th": 4, fifth: 5, "5th": 5 };
  m = /(first|1st|second|2nd|third|3rd|fourth|4th|fifth|5th)\s+year.*?(first|1st|second|2nd)\s+(?:term|semester)/.exec(t);
  if (m) return (ord[m[1]] - 1) * 2 + ord[m[2]] - 1;
  m = /(first|1st|second|2nd)\s+(?:term|semester).*?(first|1st|second|2nd|third|3rd|fourth|4th|fifth|5th)\s+year/.exec(t);
  if (m) return (ord[m[2]] - 1) * 2 + ord[m[1]] - 1;
  const zh = { 一: 1, 二: 2, 三: 3, 四: 4, 五: 5 };
  m = /大([一二三四五])([上下])/.exec(text || "");
  if (m) return (zh[m[1]] - 1) * 2 + (m[2] === "上" ? 0 : 1);
  return -1;
}

const norm = (s) => (s || "").toLowerCase().replace(/&/g, " and ").replace(/[^a-z0-9一-鿿 ]+/g, " ").replace(/\s+/g, " ").trim();
const ALIASES = { cs: "cse", "computer science": "cse", ai: "ai", "artificial intelligence": "ai", ds: "dsbdt", "data science": "dsbdt", stats: "stat",
  statistics: "stat", econ: "eco", economics: "eco", finance: "fin", accounting: "acct", marketing: "mkt", math: "math", maths: "math", physics: "phy",
  chemistry: "chem", ece: "ece", eie: "ece", psychology: "apsy", psy: "apsy", fe: "fe", "financial engineering": "fe", bio: "bio", biology: "bio",
  "new energy": "ener", music: "mus-perf", bme: "bme", pharmacy: "phm", medicine: "cmed", gbs: "gbs", "urban management": "um" };

// Best scheme for a free-text programme name, or null.
export function matchScheme(text, schemes) {
  const q = norm(text);
  if (!q) return null;
  const byId = Object.fromEntries(schemes.map((s) => [s.id, s]));
  if (byId[q]) return byId[q];
  if (ALIASES[q] && byId[ALIASES[q]]) return byId[ALIASES[q]];
  let best = null, bestScore = 0;
  const qw = new Set(q.split(" "));
  for (const s of schemes) {
    const p = norm(s.programme);
    if (p === q) return s;
    const pw = p.split(" ").filter((w) => w.length > 2 && w !== "and");
    const hit = pw.filter((w) => qw.has(w)).length;
    const score = hit / Math.max(pw.length, 1) + (p.includes(q) ? 0.5 : 0);
    if (score > bestScore) { bestScore = score; best = s; }
  }
  return bestScore >= 0.5 ? best : null;
}

export function matchVariant(text, scheme) {
  const q = norm(text);
  if (!q || scheme.variants.length < 2) return scheme.variants[0];
  const n = Number(q);
  if (Number.isInteger(n) && n >= 1 && n <= scheme.variants.length) return scheme.variants[n - 1];
  let best = null, bestScore = 0;
  for (const v of scheme.variants) {
    const words = norm(v.label).split(" ").filter((w) => w.length > 2 && !["and", "stream", "concentration", "track"].includes(w));
    const score = words.filter((w) => q.includes(w)).length / Math.max(words.length, 1) + (norm(v.id) === q ? 1 : 0);
    if (score > bestScore) { bestScore = score; best = v; }
  }
  return bestScore > 0 ? best : null;
}

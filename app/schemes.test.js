import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync, existsSync } from "node:fs";
import { blockPool, evaluateScheme, schemePattern, entryCodes, termIndex, termName, patternTerms, UNIVERSITY_CORE } from "./rules.js";

const root = new URL("../", import.meta.url);
const dir = new URL("data/schemes/", root);
const SCHEMES = Object.fromEntries(readdirSync(dir).filter((f) => f.endsWith(".json")).map((f) => {
  const s = JSON.parse(readFileSync(new URL(f, dir), "utf8"));
  return [s.id, s];
}));

// SIS units, when a snapshot is present (it is git-ignored).
function sisUnits() {
  const sis = new URL("data/sis/", root);
  if (!existsSync(sis)) return null;
  const snap = readdirSync(sis).filter((d) => /^\d{4}-\d\d-\d\d$/.test(d) && existsSync(new URL(`${d}/catalog.json`, sis))).sort().pop();
  if (!snap) return null;
  const cat = JSON.parse(readFileSync(new URL(`${snap}/catalog.json`, sis), "utf8"));
  const out = {};
  for (const c of Object.values(cat.courses)) out[c.key] = parseFloat(c.units) || 0;
  return out;
}
const UNITS = sisUnits() || {};
const ALL = Object.keys(UNITS);
const CORE = UNIVERSITY_CORE.flatMap((b) => b.slots.map((s) => s.suggest));
const opts = (scheme) => ({ units: UNITS, unitsFn: (c) => scheme.units?.[c] ?? UNITS[c] ?? (/^PED1[12]/.test(c) ? 1 : 3) });

// Fill a pattern's placeholders from the block's pool, skipping courses already used.
function filled(scheme, variant) {
  const terms = schemePattern(scheme, variant);
  const used = new Set(terms.flat());
  const v = scheme.variants.find((x) => x.id === variant);
  return terms.map((codes) => codes.map((c) => {
    if (!c.startsWith("@")) return c;
    const block = v.blocks.find((b) => b.id === c.slice(1));
    const pick = blockPool(block, ALL).find((o) => !used.has(o) && UNITS[o] >= 3);
    used.add(pick);
    return pick;
  }).filter(Boolean));
}

test("term labels round-trip", () => {
  assert.equal(termIndex("Y1 T1"), 0);
  assert.equal(termIndex("Y3 T2"), 5);
  assert.equal(termIndex("Y2 Summer"), 3);
  assert.equal(termName(5), "Y3 T2");
});

test("CSE: the recommended pattern plus University Core completes the degree", { skip: !ALL.length && "no SIS snapshot" }, () => {
  const cse = SCHEMES.cse;
  const terms = filled(cse, "default");
  terms[0].push(...CORE.slice(0, 7));
  terms[1].push(...CORE.slice(7));
  const r = evaluateScheme(cse, "default", { terms, done: [] }, opts(cse));
  assert.equal(r.majorUnits >= 70, true, `major ${r.majorUnits}`);
  for (const req of r.requirements) assert.ok(req.met, `${req.label}: ${req.units}/${req.needed} missing ${JSON.stringify(req.missing)}`);
  assert.deepEqual(r.manual, []);
  assert.deepEqual(patternTerms(cse, "default", "CSC3150"), ["Y3 T1"]);
});

test("CSE: (a)-group minimum is enforced", () => {
  const cse = SCHEMES.cse;
  const b = ["BIM3001", "DDA3003", "DDA3005", "DDA4002", "DDA4240", "DDA4260", "DDA4310", "ECE3060", "ECE3200"];
  const r = evaluateScheme(cse, "default", { terms: [b], done: [] }, opts(cse));
  const el = r.requirements.find((x) => x.id === "electives");
  assert.equal(el.units, 27);
  assert.equal(el.met, false, "27 units but none from (a)");
  assert.equal(el.limits[0].met, false);
});

test("alternatives and choose blocks", () => {
  const s = { id: "t", units: {}, variants: [{ id: "default", total_units: 9, blocks: [
    { id: "a", label: "A", units: 3, rule: "all", courses: [["MAT1001", "MAT1011"]] },
    { id: "b", label: "B", units: 6, rule: "choose", count: 2, courses: [["HSS1006"], ["HSS1008"], [["PHY1001", "PHY1002"]]] }] }] };
  const r = evaluateScheme(s, "default", { terms: [["MAT1011", "PHY1001", "PHY1002", "HSS1006"]], done: [] }, { unitsFn: () => 3 });
  const [a, b] = r.requirements;
  assert.ok(a.met && a.courses[0] === "MAT1011");
  assert.ok(b.met, "HSS1006 + (PHY1001 and PHY1002) are two entries");
  const r2 = evaluateScheme(s, "default", { terms: [["PHY1001", "HSS1006"]], done: [] }, { unitsFn: () => 3 });
  assert.equal(r2.requirements[1].met, false, "PHY1001 alone does not satisfy the PHY pair");
});

// Every converted scheme: shape is sane, and (report-only) whether its pattern fills the major.
for (const [id, s] of Object.entries(SCHEMES)) {
  test(`scheme ${id}: structure`, () => {
    assert.ok(s.variants.length > 0);
    for (const v of s.variants) {
      for (const b of v.blocks) {
        assert.ok(["all", "choose", "units", "text"].includes(b.rule), `${v.id}/${b.id} rule`);
        if (b.rule !== "text") assert.ok(entryCodes(b.courses || []).length || b.patterns?.length, `${v.id}/${b.id} has no courses`);
      }
      const r = evaluateScheme(s, v.id, { terms: [[]], done: [] }, opts(s));
      assert.equal(r.majorComplete, false, "an empty plan cannot complete a major");
    }
  });
}

import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync, existsSync } from "node:fs";
import { evaluate, patternToPlan, placeholderOptions } from "./rules.js";

const scheme = JSON.parse(readFileSync(new URL("../data/scheme.json", import.meta.url), "utf8"));
const STREAMS = ["none", "theory", "embodied", "science", "business"];
const CORE = ["CHI1000", "ENG1001", "ENG1002", "ENG2001", "ENG2002S", "DAI1000", "PED11XX", "PED12XX", "GFH1000", "GFN1000", "GEA", "GEB", "GEC", "GED"];

// Fill each placeholder with the first unused non-# option, like a student would.
function filledPattern(stream) {
  const plan = patternToPlan(scheme, stream);
  const used = new Set(plan.terms.flat());
  plan.terms = plan.terms.map((codes) =>
    codes.map((c) => {
      if (!c.startsWith("@")) return c;
      const pick = placeholderOptions(scheme, stream, c).find((o) => !used.has(o) && !scheme.hash_courses.includes(o));
      used.add(pick);
      return pick;
    }),
  );
  return plan;
}

const req = (result, id) => result.requirements.find((r) => r.id === id);
const without = (plan, code) => ({ ...plan, terms: plan.terms.map((t) => t.filter((c) => c !== code)) });

test("every course in the scheme lists units", () => {
  for (const [code, c] of Object.entries(scheme.courses)) assert.ok(c.units > 0, code);
});

test("every code referenced by a requirement or pattern exists", () => {
  const refs = [
    ...scheme.school_package.all.flat(),
    ...scheme.major_required.all,
    ...scheme.no_stream.core_electives,
    ...Object.values(scheme.streams).flatMap((s) => [...s.required.flat(), ...s.electives]),
    ...Object.values(scheme.recommended_patterns).flat(2).flatMap((c) => (c.startsWith("@") ? [] : c.split("|"))),
  ];
  for (const code of refs) assert.ok(scheme.courses[code], `missing course ${code}`);
});

test("fixed requirement unit totals match the PDF", () => {
  assert.equal(scheme.major_required.all.reduce((s, c) => s + scheme.courses[c].units, 0), 29);
  const sp = scheme.school_package.all.reduce((s, i) => s + scheme.courses[Array.isArray(i) ? i[0] : i].units, 0);
  assert.equal(sp, 22);
  for (const s of Object.values(scheme.streams)) {
    const u = s.required.reduce((t, i) => t + scheme.courses[Array.isArray(i) ? i[0] : i].units, 0);
    assert.equal(u, s.required_units, s.label);
    assert.equal(22 + 29 + s.required_units + s.electives_units, 72, s.label);
  }
});

for (const stream of STREAMS) {
  test(`recommended pattern (${stream}) completes the major with 72 units`, () => {
    const result = evaluate(scheme, filledPattern(stream), { stream });
    const unmet = result.requirements.filter((r) => r.group === "major" && !r.met);
    assert.deepEqual(unmet, []);
    assert.equal(result.majorUnits, 72);
    assert.equal(result.majorComplete, true);
  });
}

test("adding University Core and 4 free electives completes the 120-unit degree", () => {
  const plan = filledPattern("none");
  plan.terms[0].push("CHI1000", "ENG1001", "DAI1000", "PED11XX");
  plan.terms[1].push("ENG1002", "GFH1000", "PED12XX");
  plan.terms[2].push("ENG2001", "GFN1000");
  plan.terms[3].push("ENG2002S", "GEA");
  plan.terms[4].push("GEB");
  plan.terms[5].push("GEC", "FREE");
  plan.terms[6].push("GED", "FREE");
  plan.terms[7].push("FREE", "FREE");
  const result = evaluate(scheme, plan, { stream: "none" });
  assert.equal(result.totalUnits, 120);
  assert.equal(result.complete, true, JSON.stringify(result.requirements.filter((r) => !r.met)));
});

test("missing linear algebra is reported as the whole OR-group", () => {
  const result = evaluate(scheme, without(filledPattern("none"), "MAT2040"), { stream: "none" });
  assert.deepEqual(req(result, "school_package").missing, [["MAT2040", "MAT2041", "MAT2042"]]);
  assert.equal(result.majorComplete, false);
});

test("honours alternative satisfies the same slot", () => {
  const plan = filledPattern("none");
  plan.terms[0] = plan.terms[0].map((c) => (c === "MAT1001" ? "MAT1011" : c));
  assert.equal(req(evaluate(scheme, plan), "school_package").met, true);
});

test("#-courses count for at most 6 elective units", () => {
  const plan = filledPattern("none");
  // Replace the 3 non-core electives (9 units) with all four #-courses (9 units).
  const others = req(evaluate(scheme, plan), "other_electives").courses;
  plan.terms = plan.terms.map((t) => t.filter((c) => !others.includes(c)));
  plan.terms[5].push("AIE2081", "AIE2082");
  plan.terms[6].push("AIE2083", "AIE3905");
  const result = evaluate(scheme, plan, { stream: "none" });
  assert.equal(req(result, "other_electives").met, false);
  assert.ok(result.hashOverflow.length > 0);
});

test("no-stream needs 12 units from the five core AIE electives", () => {
  // The filled pattern holds all five core electives; keep only three.
  const plan = filledPattern("none");
  const swapped = without(without(plan, "AIE3010"), "AIE3012");
  swapped.terms[7].push("CSC4120", "CSC4001");
  const result = evaluate(scheme, swapped, { stream: "none" });
  assert.equal(req(result, "core_electives").met, false);
  assert.equal(req(result, "core_electives").units, 9);
});

test("prerequisites taken in the same or a later term are flagged", () => {
  const prereqs = { AIE3007: [["MAT2040", "MAT2041", "MAT2042"]] };
  const plan = filledPattern("none");
  assert.deepEqual(evaluate(scheme, plan, { prereqs }).prereqIssues, []);
  const early = without(plan, "AIE3007");
  early.terms[1].push("AIE3007"); // same term as MAT2040
  const issues = evaluate(scheme, early, { prereqs }).prereqIssues;
  assert.equal(issues.length, 1);
  assert.equal(issues[0].code, "AIE3007");
});

test("courses in `done` satisfy prerequisites", () => {
  const prereqs = { MAT1002: [["MAT1001", "MAT1011"]] };
  const plan = { terms: [["MAT1002"]], done: ["MAT1001"] };
  assert.deepEqual(evaluate(scheme, plan, { prereqs }).prereqIssues, []);
});

test("CLC1101 fills the Chinese requirement and real PE codes fill PE slots", () => {
  const plan = { terms: [["CLC1101", "ENG1001", "PED1123"], ["ENG1002", "PED1205"], ["ENG2001"], ["ENG2002S"]] };
  const result = evaluate(scheme, plan);
  assert.equal(req(result, "core_language").met, true);
  assert.equal(req(result, "core_pe").met, true);
  assert.deepEqual(result.termUnits.slice(0, 2), [7, 4]);
  assert.deepEqual(result.unknown, []);
});

test("duplicates are reported; FREE slots are repeatable", () => {
  const result = evaluate(scheme, { terms: [["AIE1001", "FREE"], ["AIE1001", "FREE"]] });
  assert.deepEqual(result.duplicates, ["AIE1001"]);
  assert.equal(req(result, "free").units, 6);
});

test("taking both alternatives of a science OR-group puts the extra one in free electives", () => {
  const plan = filledPattern("science");
  plan.terms[5].push("MSE2001");
  const result = evaluate(scheme, plan, { stream: "science" });
  assert.equal(result.majorComplete, true);
  assert.ok(req(result, "free").courses.includes("MSE2001"));
});

test("corequisites may share the term; exclusions flag both courses", () => {
  const plan = { terms: [["MAT2040", "STA2001H"], ["MAT2041"]], done: [] };
  const r = evaluate(scheme, plan, { coreqs: { STA2001H: [["MAT2040", "MAT2041"]] }, exclusions: { MAT2040: ["MAT2041"], MAT2041: ["MAT2040"] } });
  assert.deepEqual(r.coreqIssues, []);
  assert.deepEqual(r.exclusionIssues, [{ code: "MAT2040", other: "MAT2041" }]);
  const late = evaluate(scheme, { terms: [["STA2001H"], ["MAT2040"]], done: [] }, { coreqs: { STA2001H: [["MAT2040"]] } });
  assert.equal(late.coreqIssues.length, 1);
});

// Official SIS rules (app/data.json built from data/sis/<date>/, git-ignored, so optional).
// SIS's own wording conflicts with some recommended patterns. Each conflict below was
// checked by hand against the SIS text on 2026-11-27; a new one means SIS or the parser changed.
const KNOWN_SIS_CONFLICTS = {
  none: ["DDA4220"], // needs DDA3020/CSC4020/DDA2020/FTE4560, none of them in the AI scheme
  theory: ["STA2002H", "DDA4230", "DDA4220"], // STA2002H/DDA4230 accept STA2001H, not AIE2040
  embodied: [],
  science: ["CHM2210"], // filler picks CHM2210 without CHM1001 (placeholder choice, not the pattern)
  business: ["BMA3001", "MKT3310", "ECO3080"], // STA2001H not AIE2040; MKT2010 and ECO3121 are outside the scheme
};
const dataFile = new URL("./data.json", import.meta.url);
const DATA = existsSync(dataFile) ? JSON.parse(readFileSync(dataFile, "utf8")) : null;
for (const stream of STREAMS) {
  test(`recommended pattern (${stream}) under official SIS prerequisites: only the known conflicts`, { skip: !DATA?.sis_snapshot && "no SIS snapshot built" }, () => {
    const r = evaluate(scheme, filledPattern(stream), { stream, prereqs: DATA.prereqs, coreqs: DATA.coreqs, exclusions: DATA.exclusions });
    assert.deepEqual(r.prereqIssues.map((i) => i.code).sort(), [...KNOWN_SIS_CONFLICTS[stream]].sort());
    assert.deepEqual(r.coreqIssues, []);
    assert.deepEqual(r.exclusionIssues, []);
  });
}

test("checkPlan works without a study scheme and uses catalogue units", async () => {
  const { checkPlan } = await import("./rules.js");
  const plan = { terms: [["CSC3100", "FIN2010"], ["DDA4220"]], done: ["MAT2040"] };
  const r = checkPlan(plan, { prereqs: { DDA4220: [["MAT2040"], ["CSC3100", "CSC3200"]], CSC3100: [["CSC1001"]] }, units: { CSC3100: 3, FIN2010: 3, DDA4220: 3, MAT2040: 3 } });
  assert.deepEqual(r.prereqIssues.map((i) => i.code), ["CSC3100"]);
  assert.deepEqual(r.termUnits, [6, 3]);
  assert.equal(r.totalUnits, 12);
  assert.deepEqual(r.unknown, []);
});

// ---------------------------------------------------------------- summer sessions and English exemption

const ENG_PREREQS = { ENG1002: [["ENG1001"]], ENG2001: [["ENG1002"]], ENG2002S: [["ENG2001"]] };

test("summer courses sit between T2 and the next T1 for prerequisites", async () => {
  const { checkPlan, termName, summerOrder } = await import("./rules.js");
  const prereqs = { CSC3100: [["CSC1001"]], CSC3001: [["CSC3100"]] };
  const units = { CSC1001: 3, CSC3100: 3, CSC3001: 3 };
  // CSC1001 in summer after year 1 opens CSC3100 in Y2 T1
  const ok = checkPlan({ terms: [[], [], ["CSC3100"], []], summer: true, summers: [["CSC1001"]] }, { prereqs, units });
  assert.deepEqual(ok.prereqIssues, []);
  // CSC3100 in summer after year 1 is too early for CSC1001 in Y2 T1
  const bad = checkPlan({ terms: [[], [], ["CSC1001"], []], summer: true, summers: [["CSC3100"]] }, { prereqs, units });
  assert.deepEqual(bad.prereqIssues.map((i) => [i.code, termName(i.term)]), [["CSC3100", "Y1 Summer"]]);
  assert.equal(summerOrder(0), 1.5);
});

test("summer units count, and more than 6 over the degree is reported", async () => {
  const { checkPlan } = await import("./rules.js");
  const units = { A1001: 3, A1002: 3, A1003: 3 };
  const two = checkPlan({ terms: [["A1001"]], summer: true, summers: [["A1002"], ["A1003"]] }, { units });
  assert.deepEqual(two.summerUnits, [3, 3]);
  assert.equal(two.totalUnits, 9);
  assert.equal(two.summerOver, 0);
  const three = checkPlan({ terms: [[]], summer: true, summers: [["A1001", "A1002"], ["A1003"]] }, { units });
  assert.equal(three.summerTotal, 9);
  assert.equal(three.summerOver, 3);
  // switched off: summer courses are kept but ignored
  const off = checkPlan({ terms: [[]], summer: false, summers: [["A1001"]] }, { units });
  assert.equal(off.totalUnits, 0);
  assert.deepEqual(off.summerUnits, []);
});

test("English exemption: ENG1002 needs nothing more, the core is met, but no units are given", () => {
  const plan = filledPattern("none");
  plan.terms[0].push("CHI1000", "DAI1000", "PED11XX");
  plan.terms[1].push("ENG1002", "GFH1000", "PED12XX");
  plan.terms[2].push("ENG2001", "GFN1000");
  plan.terms[3].push("ENG2002S", "GEA");
  const before = evaluate(scheme, plan, { stream: "none", prereqs: ENG_PREREQS });
  assert.deepEqual(before.prereqIssues.map((i) => i.code), ["ENG1002"]);
  const after = evaluate(scheme, { ...plan, exempt: ["ENG1001"] }, { stream: "none", prereqs: ENG_PREREQS });
  assert.deepEqual(after.prereqIssues, []);
  const lang = req(after, "core_language");
  assert.ok(lang.courses.includes("ENG1001"));
  assert.equal(lang.met, true, JSON.stringify(lang));
  assert.equal(after.totalUnits, before.totalUnits); // the exemption adds no units
  assert.ok(!req(after, "free").courses.includes("ENG1001"));
  assert.deepEqual(after.exempt, ["ENG1001"]);
  // the 3 exempted units move to free electives: 12 -> 15
  assert.equal(req(before, "free").needed, 12);
  assert.equal(req(after, "free").needed, 15);
  assert.equal(req(after, "free").exemptUnits, 3);
});

test("English exemption: ENG1002 alone or both; anything else is ignored", () => {
  const plan = filledPattern("none");
  plan.terms[0].push("CHI1000", "ENG1001", "DAI1000", "PED11XX");
  plan.terms[2].push("ENG2001", "GFN1000");
  plan.terms[3].push("ENG2002S");
  const one = evaluate(scheme, { ...plan, exempt: ["ENG1002"] }, { stream: "none", prereqs: ENG_PREREQS });
  assert.deepEqual(one.prereqIssues, []); // ENG2001 needs ENG1002: the exemption counts
  assert.equal(req(one, "core_language").met, true);
  const noEng = { ...plan, terms: plan.terms.map((t) => t.filter((c) => c !== "ENG1001")) };
  const both = evaluate(scheme, { ...noEng, exempt: ["ENG1001", "ENG1002"] }, { stream: "none", prereqs: ENG_PREREQS });
  assert.equal(req(both, "core_language").needed, 9);
  assert.equal(req(both, "core_language").met, true);
  assert.equal(req(both, "free").needed, 18);
  const odd = evaluate(scheme, { ...plan, exempt: ["ENG2001", "ENG1002"] }, { stream: "none" });
  assert.deepEqual(odd.exempt, ["ENG1002"]);
});

test("English exemption in a generic scheme fills the University Core slots", async () => {
  const { evaluateScheme } = await import("./rules.js");
  const tiny = { id: "x", variants: [{ id: "default", label: "x", total_units: 3, blocks: [{ id: "req", label: "Req", type: "all", courses: [["X1001"]], units: 3 }] }], units: { X1001: 3 } };
  const plan = { terms: [["X1001", "ENG2001"], ["ENG2002S"]], done: [], exempt: ["ENG1001", "ENG1002"] };
  const r = evaluateScheme(tiny, "default", plan, { units: { X1001: 3, ENG1001: 3, ENG1002: 3, ENG2001: 3, ENG2002S: 3 }, prereqs: ENG_PREREQS });
  const eng = r.requirements.find((x) => x.id === "core_english");
  assert.equal(eng.met, true);
  assert.equal(eng.needed, 6);
  assert.equal(eng.units, 6);
  assert.deepEqual(r.prereqIssues, []);
  assert.equal(r.totalUnits, 9);
  const free = r.requirements.find((x) => x.id === "free");
  assert.equal(free.needed, 6); // the 6 exempted units, as free electives
  assert.equal(free.met, false);
});

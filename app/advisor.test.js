import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync, existsSync } from "node:fs";
import { recommend, codesIn, parseTerm, matchScheme, matchVariant, openRequirements } from "./advisor.js";

const root = new URL("../", import.meta.url);
const scheme = (id) => JSON.parse(readFileSync(new URL(`data/schemes/${id}.json`, root), "utf8"));

// Compact catalogue like /api/catalog, built from the SIS snapshot (git-ignored; tests skip without it).
function catalog() {
  const sis = new URL("data/sis/", root);
  if (!existsSync(sis)) return null;
  const snap = readdirSync(sis).filter((d) => existsSync(new URL(`${d}/requirements.json`, sis))).sort().pop();
  if (!snap) return null;
  const cat = JSON.parse(readFileSync(new URL(`${snap}/catalog.json`, sis), "utf8")).courses;
  const req = JSON.parse(readFileSync(new URL(`${snap}/requirements.json`, sis), "utf8"));
  const out = {};
  for (const c of Object.values(cat)) {
    const r = req[c.key] || {};
    out[c.key] = { code: c.key, title: c.title, units: parseFloat(c.units) || 0, career: c.career, desc: (c.description || "").slice(0, 200),
      prereq: r.prereq || [], coreq: r.coreq || [], exclusion: r.exclusion || [] };
  }
  return out;
}
const CAT = catalog();
const skip = !CAT && "no SIS snapshot";
const Y1 = ["CSC1003", "DDA1000", "MAT1001", "CSC1004", "DDA2001", "MAT1002", "MAT2041", "ENG1001", "ENG1002", "CHI1000", "DAI1000", "PED1101", "PED1201", "GFH1000"];

test("CSE Y2 T1 after a standard first year: the scheme's Y2 T1 courses come first", { skip }, () => {
  const r = recommend({ scheme: scheme("cse"), variant: "default", have: new Set(Y1), term: 2, catalog: CAT, maxUnits: 18 });
  const codes = r.picks.map((p) => p.code);
  for (const c of ["PHY1001", "CSC3001", "CSC3200"]) assert.ok(codes.includes(c), `${c} in ${codes}`);
  assert.ok(r.total <= 18);
  for (const p of r.picks) {
    assert.ok(!Y1.includes(p.code), "never re-suggests a course already taken");
    for (const g of CAT[p.code].prereq) assert.ok(g.some((x) => Y1.includes(x)), `${p.code} prerequisites met`);
  }
  assert.ok(r.picks.find((p) => p.code === "CSC3001").reasons.some((x) => x.includes("recommends it in Y2 T1")));
});

test("prerequisites gate suggestions; behind-schedule courses get priority", { skip }, () => {
  const have = new Set(Y1.filter((c) => c !== "CSC1004"));
  const r = recommend({ scheme: scheme("cse"), variant: "default", have, term: 2, catalog: CAT, maxUnits: 18 });
  const csc1004 = r.picks.find((p) => p.code === "CSC1004");
  assert.ok(csc1004, "the missed Y1 T2 course is suggested");
  assert.ok(csc1004.reasons.some((x) => x.startsWith("Behind schedule")));
  for (const p of r.picks) for (const g of CAT[p.code].prereq) assert.ok(g.some((x) => have.has(x)), `${p.code}: ${JSON.stringify(g)}`);
});

test("unit cap, avoid list and interests", { skip }, () => {
  const base = { scheme: scheme("cse"), variant: "default", have: new Set(Y1), term: 2, catalog: CAT };
  const small = recommend({ ...base, maxUnits: 9 });
  assert.ok(small.total <= 9 && small.picks.length >= 2);
  const avoid = recommend({ ...base, avoid: new Set(["PHY1001"]) });
  assert.ok(!avoid.picks.some((p) => p.code === "PHY1001"));
  const fun = recommend({ ...base, term: 4, have: new Set([...Y1, "PHY1001", "CSC3001", "CSC3200", "STA2001", "CSC3060"]), interest: { CSC3160: 1, CSC4100: 1 } });
  const cand = fun.candidates.find((c) => c.code === "CSC3160");
  assert.ok(cand && cand.reasons.includes("Matches your interests"));
});

test("open requirements read like a checklist", { skip }, () => {
  const open = openRequirements(scheme("cse"), "default", new Set(Y1), { units: Object.fromEntries(Object.entries(CAT).map(([k, c]) => [k, c.units])) });
  assert.ok(open.some((x) => x.startsWith("School Package:") && x.includes("PHY1001")));
  assert.ok(open.some((x) => x.startsWith("Elective Courses: 27 more units")));
});

test("free text: codes, terms, programmes, streams", () => {
  assert.deepEqual(codesIn("I took csc1001, MAT 1001 and DDA2001."), ["CSC1001", "MAT1001", "DDA2001"]);
  assert.equal(parseTerm("Y2 T1"), 2);
  assert.equal(parseTerm("year 3 term 2"), 5);
  assert.equal(parseTerm("second year, first term"), 2);
  assert.equal(parseTerm("first semester of third year"), 4);
  assert.equal(parseTerm("大二下"), 3);
  assert.equal(parseTerm("soon"), -1);
  const list = [{ id: "cse", programme: "Computer Science and Engineering" }, { id: "fin", programme: "Finance" },
    { id: "fe", programme: "Financial Engineering" }, { id: "dsbdt", programme: "Data Science and Big Data Technology" }];
  assert.equal(matchScheme("computer science", list).id, "cse");
  assert.equal(matchScheme("Financial Engineering", list).id, "fe");
  assert.equal(matchScheme("data science", list).id, "dsbdt");
  assert.equal(matchScheme("cooking", list), null);
  const math = { variants: [{ id: "pure", label: "Pure Mathematics Stream" }, { id: "applied", label: "Applied Mathematics Stream" }] };
  assert.equal(matchVariant("applied", math).id, "applied");
  assert.equal(matchVariant("2", math).id, "applied");
});

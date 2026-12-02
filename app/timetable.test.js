import { test } from "node:test";
import assert from "node:assert/strict";
import { arrange, clashCount, componentsOf, fmtTime } from "./timetable.js";

const sec = (nbr, name, ...m) => ({ nbr, sec: name, comp: name.split("-")[1], m });
// MAT: lectures Tu/Th 10:30 or Mo/We 8:30; tutorials Tu 18:00 (two rooms, same time) or We 19:30
const MAT = { title: "Calculus", sections: [
  sec("1", "L01-LEC", [1, 630, 740, "A"], [3, 630, 740, "A"]),
  sec("2", "L02-LEC", [0, 510, 620, "B"], [2, 510, 620, "B"]),
  sec("3", "T01-TUT", [1, 1080, 1160, "C"]),
  sec("4", "T02-TUT", [1, 1080, 1160, "D"]),
  sec("5", "T03-TUT", [2, 1170, 1250, "C"]),
] };
const PHY = { title: "Physics", sections: [sec("9", "L01-LEC", [1, 660, 770, "E"])] };

test("components group sections that meet at the same times", () => {
  const [lec, tut] = componentsOf(MAT);
  assert.equal(lec.comp, "LEC");
  assert.equal(lec.options.length, 2);
  assert.deepEqual(tut.options.map((o) => o.map((s) => s.nbr)), [["3", "4"], ["5"]]);
});

test("clashes are counted per overlapping meeting; touching end and start is fine", () => {
  assert.equal(clashCount(MAT.sections[0], PHY.sections[0]), 1);
  assert.equal(clashCount(MAT.sections[1], PHY.sections[0]), 0);
  assert.equal(clashCount(sec("x", "A-LEC", [1, 600, 660]), PHY.sections[0]), 0);
});

test("arrange finds the clash-free choice and keeps fixed picks", () => {
  const vars = [
    { key: "PHY|LEC", opts: [PHY.sections[0]] },
    { key: "MAT|LEC", opts: [MAT.sections[0], MAT.sections[1]] },
    { key: "MAT|TUT", opts: [MAT.sections[2], MAT.sections[4]] },
  ];
  const { pick, cost } = arrange(vars);
  assert.equal(cost, 0);
  assert.equal(pick["MAT|LEC"].nbr, "2");
  assert.equal(pick["PHY|LEC"].nbr, "9");
  assert.equal(pick["MAT|TUT"].nbr, "3"); // first option kept when it does not clash
});

test("arrange reports the fewest clashes when none is clash-free", () => {
  const a = sec("a", "L01-LEC", [0, 600, 700]);
  const b = sec("b", "L01-LEC", [0, 650, 750]);
  const { pick, cost } = arrange([{ key: "A", opts: [a] }, { key: "B", opts: [b] }]);
  assert.equal(cost, 1);
  assert.equal(pick.A.nbr, "a");
});

test("times print as 24-hour clock", () => {
  assert.equal(fmtTime(510), "08:30");
  assert.equal(fmtTime(1250), "20:50");
});

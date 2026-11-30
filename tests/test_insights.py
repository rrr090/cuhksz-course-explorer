"""Catalogue insights (prerequisite graph, assessment mix, topic overlap) and smart search."""
import json
import re

import pytest
from fastapi.testclient import TestClient

from cuhksz_courses import insights as I
from cuhksz_courses.web import advisor as adv
from cuhksz_courses.web.server import create_app
from cuhksz_courses.web.settings import Settings


def rec(code, title="T", prereq=(), exclusion=(), weeks=(), assessment=(), hours=(), career="Undergraduate", school="SDS"):
    outline = None
    if weeks or assessment or hours:
        outline = {"teaching_plan": [{"week": str(i + 1), "topic": t} for i, t in enumerate(weeks)],
                   "assessment": [{"component": c, "weight": w} for c, w in assessment],
                   "hours_per_week": [{"activity": a, "hours": h} for a, h in hours], "language": "English"}
    return {"code": code, "title": title, "career": career, "school": school, "prereq": [list(g) for g in prereq],
            "exclusion": list(exclusion), "outline": outline}


@pytest.mark.parametrize("name,group", [
    ("Final Exam", "final"), ("final examination", "final"), ("Final Project", "project"), ("Final Report", "project"),
    ("Mid-term Exam", "midterm"), ("Midterm", "midterm"), ("Quizzes", "tests"), ("Written test", "tests"),
    ("Assignments", "homework"), ("Lab Report", "project"), ("Homework", "homework"), ("Group Presentation", "presentation"),
    ("Class participation", "participation"), ("Attendance", "participation"), ("期末考试", "final"), ("Composition submitted", "homework"),
])
def test_assessment_groups(name, group):
    assert I.assessment_group(name) == group


def test_workload_normalises_and_counts_contact_hours_only():
    w = I.workload(rec("X1001", assessment=[("Final Exam", 60), ("Assignments", 40), ("Bonus", 0)],
                       hours=[("Lecture", 3.0), ("Tutorial", 1.0), ("Readings & Assignments", 6.0)]))
    assert w["mix"] == {"final": 60.0, "homework": 40.0}
    assert w["exams"] == 60.0 and w["final"] == 60.0 and w["contact"] == 4.0
    w = I.workload(rec("X1002", assessment=[("Project", 1), ("Quiz", 1)]))  # weights that do not add to 100
    assert w["mix"] == {"project": 50.0, "tests": 50.0} and w["unnormalised"] and w["final"] == 0
    assert I.workload(rec("X1003")) is None


@pytest.mark.parametrize("hours,units,want", [
    (3.0, 3, (3.0, False)),        # a normal weekly figure
    (12.0, 1, (12 / 14, True)),    # PE "Practice 12": a term total
    (160.0, 3, (160 / 14, True)),  # 80 + 80 h over the term
    (480.0, 3, (None, False)),     # clinical rotation: not a weekly number either way
    (0, 3, (None, False)),
])
def test_weekly_hours_reads_term_totals(hours, units, want):
    assert I.weekly_hours(hours, units) == want


def test_prereq_graph():
    records = {c["code"]: c for c in [
        rec("A1"), rec("A2", prereq=[["A1"]]), rec("B1"),
        rec("C3", prereq=[["A2", "B1"]]),  # shortest way is through B1
        rec("D4", prereq=[["C3"], ["A2"]]), rec("E1", prereq=[["GONE9"]]),
    ]}
    g = I.prereq_graph(records)
    assert g["unlocks"]["A1"] == 1 and g["reach"]["A1"] == 3  # A2, C3, D4
    assert g["depth"]["A2"] == 1 and g["depth"]["C3"] == 1 and g["depth"]["D4"] == 2
    assert g["missing"] == [{"code": "GONE9", "needed_by": ["E1"]}]


def test_a_code_sis_does_not_list_is_no_shortcut():
    # AIE3007 in SIS: (STA2001 or STA2003), but STA2003 has no catalogue entry, so the real way is via STA2001.
    records = {c["code"]: c for c in [rec("MAT1001"), rec("STA2001", prereq=[["MAT1001"]]),
                                      rec("AIE3007", prereq=[["STA2001", "STA2003"]]), rec("X1", prereq=[["GONE1", "GONE2"]])]}
    g = I.prereq_graph(records)
    assert g["depth"]["AIE3007"] == 2
    assert "X1" not in g["depth"]  # only unknown codes: depth 0, left out


def test_prereq_graph_survives_a_cycle():
    records = {"X": rec("X", prereq=[["Y"]]), "Y": rec("Y", prereq=[["X"]])}
    g = I.prereq_graph(records)
    assert set(g["unlocks"]) == {"X", "Y"}


WEEKS_A = ["Vectors and matrices", "Gaussian elimination", "Determinants", "Eigenvalues and eigenvectors",
           "Singular value decomposition", "Orthogonal projections", "Least squares"]
WEEKS_B = ["Vectors and matrices", "Gaussian elimination", "Determinants", "Eigenvalues and eigenvectors",
           "Singular value decomposition", "Spectral theorem", "Least squares fitting"]
WEEKS_C = ["Supply and demand", "Elasticity", "Consumer choice", "Production costs", "Perfect competition", "Monopoly", "Oligopoly"]


def test_overlaps_find_shared_weeks_and_label_the_relation():
    filler = [rec(f"Z{i}", weeks=[f"Filler topic {i} alpha{i}", f"beta{i} gamma{i}", f"delta{i}", f"eps{i}", f"zeta{i}"])
              for i in range(30)]  # give the vocabulary realistic document frequencies
    records = {c["code"]: c for c in [rec("MAT2040", "Linear Algebra", weeks=WEEKS_A),
                                      rec("ENB3001", "Matrix Methods", weeks=WEEKS_B),
                                      rec("MAT2041", "Linear Algebra II", weeks=WEEKS_A, exclusion=["MAT2040"]),
                                      rec("ECO1001", "Micro", weeks=WEEKS_C), *filler]}
    pairs = {(p["a"], p["b"]): p for p in I.overlaps(records)}
    p = pairs[("ENB3001", "MAT2040")]
    assert p["relation"] == "none" and not p["series"] and p["share"] >= 0.7
    assert ["Vectors and matrices", "Vectors and matrices"] in p["shared"]
    q = pairs[("MAT2040", "MAT2041")]
    assert q["relation"] == "exclusion" and q["series"] and q["identical"]
    assert not any("ECO1001" in k for k in pairs)


def test_build_is_json_and_has_everything():
    records = {c["code"]: c for c in [rec("A1", assessment=[("Final Exam", 100)]), rec("A2", prereq=[["A1"]])]}
    out = I.build(records)
    json.dumps(out)
    assert out["courses"]["A1"]["final"] == 100 and out["courses"]["A1"]["unlocks"] == 1
    assert out["gateways"][0]["code"] == "A1"


# ---------------------------------------------------------------- server


class FakeLLM:
    def __init__(self, *replies):
        self.replies, self.sent = list(replies), []

    def chat(self, messages, **kw):
        self.sent.append(messages)
        r = self.replies.pop(0)
        if isinstance(r, Exception):
            raise r
        return r


def course(subject, nbr, title, req="", desc=""):
    return {"key": subject + nbr, "code": subject + nbr, "subject": subject, "nbr": nbr, "title": title,
            "career": "Undergraduate", "units": 3.0, "grading": "Graded", "components": [],
            "academic_group": "Sch of Science and Engineering", "academic_org": "x", "enrollment_requirement": req,
            "attributes": "", "description": desc or f"About {title}.", "subject_name": subject, "outline": None}


@pytest.fixture()
def root(tmp_path):
    snap = tmp_path / "data" / "sis" / "2026-11-26"
    snap.mkdir(parents=True)
    cs = [course("MAT", "2040", "Linear Algebra"), course("DDA", "4220", "Deep Learning", "Prerequisite: MAT2040"),
          course("PHY", "3005", "Atomic Structure", desc="Schrodinger equation, wave functions and the hydrogen atom.")]
    (snap / "catalog.json").write_text(json.dumps({"courses": {c["key"]: c for c in cs}}), encoding="utf-8")
    (tmp_path / "app").mkdir()
    (tmp_path / "app" / "index.html").write_text("app", encoding="utf-8")
    return tmp_path


def client(root, llm=None):
    logs = []
    s = Settings(root=root, secret="test-secret", cookie_secure=False)
    c = TestClient(create_app(s, log=logs.append, llm=llm))
    c.post("/api/auth/start", json={"email": "student@link.cuhk.edu.cn"})
    c.post("/api/auth/verify", json={"code": re.search(r"(\d{6})", logs[-1]).group(1)})
    return c, logs


def test_insights_endpoint_needs_login_and_supports_etag(root):
    anon = TestClient(create_app(Settings(root=root, secret="s", cookie_secure=False), log=lambda *_: None))
    assert anon.get("/api/insights").status_code == 401
    c, _ = client(root)
    r = c.get("/api/insights")
    assert r.status_code == 200
    assert r.json()["gateways"][0]["code"] == "MAT2040"
    assert c.get("/api/insights", headers={"if-none-match": r.headers["etag"]}).status_code == 304


def test_smart_search_expands_once_and_caches(root):
    llm = FakeLLM({"content": json.dumps({"en": "quantum mechanics schrodinger equation wave functions", "zh": "量子力学", "note": "quantum"})})
    c, _ = client(root, llm)
    plain = c.get("/api/search", params={"q": "I love quantum physics"}).json()
    assert [h["code"] for h in plain["hits"]] == []  # no word of the query is in the catalogue
    r = c.get("/api/search", params={"q": "I love quantum physics", "smart": 1}).json()
    assert r["smart"] and r["hits"][0]["code"] == "PHY3005" and r["expansion"]["zh"] == "量子力学"
    again = c.get("/api/search", params={"q": "i love  QUANTUM physics", "smart": 1}).json()
    assert again["hits"] == r["hits"] and len(llm.sent) == 1  # cached, no second model call


def test_smart_search_falls_back_to_plain(root):
    c, logs = client(root, FakeLLM(adv.LLMError("down")))
    r = c.get("/api/search", params={"q": "linear algebra", "smart": 1}).json()
    assert not r["smart"] and "did not answer" in r["note"] and r["hits"][0]["code"] == "MAT2040"
    c2, _ = client(root)  # no model configured at all
    r = c2.get("/api/search", params={"q": "linear algebra", "smart": 1}).json()
    assert not r["smart"] and "not configured" in r["note"]


def test_smart_rank_keeps_the_students_words_first():
    s = adv.Search({"A": {"title": "Linear Algebra", "description": "matrices"},
                    "B": {"title": "Quantum", "description": "matrices matrices operators operators spectra spectra"}})
    ranked = adv.smart_rank(s, "linear algebra", {"en": "matrices operators spectra eigenvalues", "zh": ""})
    assert ranked[0][0] == "A"

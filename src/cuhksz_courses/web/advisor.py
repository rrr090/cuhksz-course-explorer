"""Advisor back end: course search (BM25), DeepSeek calls, and validation of what the model picks.

The browser does the deterministic part (study-scheme status, eligibility, a
rule-based plan; see app/advisor.js) and sends the candidate courses here.
The model may only pick from those candidates; every pick is re-checked
against the SIS prerequisites and the unit cap before it is returned.
"""
from __future__ import annotations

import json
import math
import re
import time
from collections import Counter, defaultdict

import httpx

WORD = re.compile(r"[a-z][a-z0-9+#]*|\d{4}")
HAN = re.compile(r"[一-鿿]+")
STOP = set("""a an and are as at be by for from has have in into is it its of on or that the their this to was were will
with course courses students student study studies introduction basic basics topics topic include including also such
which these those can learn learning understanding provide provides use using used how what about through other more""".split())
MAX_CANDIDATES = 60
MAX_MESSAGES = 24
MAX_TOOL_ROUNDS = 4


def tokens(text: str) -> list[str]:
    text = (text or "").lower()
    out = [w for w in WORD.findall(text) if w not in STOP and len(w) > 1]
    for run in HAN.findall(text):  # Chinese: character bigrams
        out += [run[i:i + 2] for i in range(len(run) - 1)] or [run]
    return out


class Search:
    """BM25 over title, description (EN + ZH), outline topics and outcomes of every course."""

    def __init__(self, records: dict[str, dict], k1: float = 1.4, b: float = 0.75):
        self.k1, self.b = k1, b
        self.docs: dict[str, Counter] = {}
        self.title: dict[str, set] = {}
        for code, r in records.items():
            o = r.get("outline") or {}
            weeks = " ".join(w.get("topic") or "" for w in o.get("teaching_plan") or [])
            text = " ".join([r.get("title", ""), r.get("subject_name", ""), r.get("description", ""), r.get("description_zh", ""),
                             o.get("learning_outcomes") or "", weeks])
            self.docs[code] = Counter(tokens(text))
            self.title[code] = set(tokens(r.get("title", "")))
        self.n = len(self.docs) or 1
        self.avg = sum(sum(c.values()) for c in self.docs.values()) / self.n
        df: dict[str, int] = defaultdict(int)
        for c in self.docs.values():
            for t in c:
                df[t] += 1
        self.idf = {t: math.log(1 + (self.n - d + 0.5) / (d + 0.5)) for t, d in df.items()}

    def query(self, text: str, limit: int = 40, only: set[str] | None = None) -> list[tuple[str, float]]:
        q = list(dict.fromkeys(tokens(text)))
        if not q:
            return []
        scores = []
        for code, tf in self.docs.items():
            if only is not None and code not in only:
                continue
            length = sum(tf.values()) or 1
            s = 0.0
            for t in q:
                f = tf.get(t)
                if f:
                    s += self.idf[t] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * length / self.avg))
                    if t in self.title[code]:
                        s += self.idf[t]  # title words count extra
            if s > 0:
                scores.append((code, round(s, 3)))
        scores.sort(key=lambda x: -x[1])
        return scores[:limit]


class Limits:
    """Per-user and global daily call caps, in memory (reset on restart)."""

    def __init__(self, per_user: int, per_day: int):
        self.per_user, self.per_day = per_user, per_day
        self.day = ""
        self.users: Counter = Counter()
        self.total = 0

    def take(self, email: str) -> bool:
        today = time.strftime("%Y-%m-%d")
        if today != self.day:
            self.day, self.users, self.total = today, Counter(), 0
        if self.users[email] >= self.per_user or self.total >= self.per_day:
            return False
        self.users[email] += 1
        self.total += 1
        return True

    def left(self, email: str) -> int:
        if time.strftime("%Y-%m-%d") != self.day:
            return self.per_user
        return max(0, min(self.per_user - self.users[email], self.per_day - self.total))


class LLMError(RuntimeError):
    pass


class DeepSeek:
    def __init__(self, key: str, model: str = "deepseek-flash", client: httpx.Client | None = None, timeout: float = 60,
                 base_url: str = "https://api.deepseek.com"):
        self.key, self.model = key, model
        self.url = base_url.rstrip("/") + "/chat/completions"
        self.client = client or httpx.Client(timeout=timeout)

    def chat(self, messages: list[dict], *, tools: list[dict] | None = None, json_mode: bool = False, max_tokens: int = 1800) -> dict:
        body: dict = {"model": self.model, "messages": messages, "temperature": 0.3, "max_tokens": max_tokens}
        if tools:
            body["tools"] = tools
        if json_mode:
            body["response_format"] = {"type": "json_object"}
        try:
            r = self.client.post(self.url, json=body, headers={"Authorization": f"Bearer {self.key}"})
        except httpx.HTTPError as e:
            raise LLMError(f"DeepSeek unreachable: {e.__class__.__name__}") from e
        if r.status_code != 200:
            raise LLMError(f"DeepSeek error {r.status_code}")
        try:
            return r.json()["choices"][0]["message"]
        except (ValueError, KeyError, IndexError) as e:
            raise LLMError("DeepSeek sent an unexpected reply") from e


# ---------------------------------------------------------------- smart search: the model rewrites, BM25 still ranks

REWRITE = """You turn a student's course search into search keywords for a university course catalogue (CUHK-Shenzhen).
The catalogue text is course titles, descriptions (English and Chinese), learning outcomes and weekly topics.
Return JSON: {"en": "15-30 English keywords: the subject terms, synonyms and the specific topics such courses cover",
"zh": "5-15 Chinese keywords (简体) for the same", "note": "one short sentence on how you read the query, in the query's language"}
Keywords only, no course codes, no filler words like course, class or good."""


def expand_query(llm: "DeepSeek", query: str) -> dict:
    """{"en", "zh", "note"} for one search; LLMError if the model fails."""
    msg = llm.chat([{"role": "system", "content": REWRITE}, {"role": "user", "content": query[:200]}], json_mode=True, max_tokens=300)
    data = extract_json(msg.get("content") or "")
    return {k: str(data.get(k) or "")[:600] for k in ("en", "zh", "note")}


def smart_rank(search: "Search", query: str, expansion: dict, limit: int = 40) -> list[tuple[str, float]]:
    """The student's own words count fully, the model's keywords count a bit less and can only add courses."""
    scores: Counter = Counter()
    extra = f"{expansion.get('en', '')} {expansion.get('zh', '')}"
    for text, weight in ((query, 1.0), (extra, 0.5)):
        hits = search.query(text, limit=400)
        top = hits[0][1] if hits else 1.0  # scale each list to 0..1: 30 keywords must not drown 3 words
        for code, s in hits:
            scores[code] += weight * s / top
    return [(c, round(s, 3)) for c, s in scores.most_common(limit)]


# ---------------------------------------------------------------- prompts

SYSTEM = """You are a course-planning advisor for undergraduates at The Chinese University of Hong Kong, Shenzhen (CUHK-SZ).
You help one student choose courses for their NEXT term.

Hard rules:
- Only recommend course codes from the CANDIDATES list you are given. Every candidate already satisfies the official SIS prerequisites given what the student has taken. Never invent codes.
- Stay within the student's unit cap for the term.
- Open degree requirements come first (required courses the study scheme puts in this term or earlier), then courses that unlock many later requirements, then electives that match the student's interests and goals.
- The class timetable for next term is NOT available: say a course "is usually recommended in Term N" only when the candidate card says so, and remind the student to confirm the course runs next term in SIS.
- Quote facts only from the candidate cards and course data. Be concise and concrete. Reply in the language the student writes in (English or Chinese)."""

REFINE = """Pick the best set of courses for next term from CANDIDATES.
Return JSON: {"picks": [{"code": "...", "reason": "one or two sentences: which requirement it fills / why it fits this student"}],
"summary": "2-4 sentences on the overall plan and workload",
"alternatives": [{"code": "...", "reason": "short"}],
"questions": ["at most 2 short questions whose answers would change the plan, or empty"]}
Total units of picks must be <= the cap. Prefer the rule-based draft unless you have a concrete reason to change it; say the reason."""

CHAT = """You are chatting with the student. If you do not yet know enough to plan (their programme/stream, what they have taken, how many units they want, interests or career aim), ask at most 2 short questions at a time.
When you have enough, propose a plan. Use the tools to look up courses. When you propose a plan, end your message with one JSON block in a ```plan fenced code block:
{"picks": [{"code": "...", "reason": "..."}]}
Only use codes from CANDIDATES (or from search results marked eligible)."""


def card(c: dict) -> str:
    bits = [f"{c['code']} | {c.get('title', '')} | {c.get('units', '?')} units"]
    if c.get("block"):
        bits.append(f"fills: {c['block']}")
    if c.get("reasons"):
        bits.append("why: " + "; ".join(c["reasons"])[:300])
    if c.get("desc"):
        bits.append("about: " + c["desc"][:260])
    return " | ".join(bits)


def context_text(ctx: dict) -> str:
    lines = [
        f"Programme: {ctx.get('programme') or 'unknown'}" + (f" ({ctx['variant']})" if ctx.get("variant") else ""),
        f"Next term: {ctx.get('term') or 'unknown'}; unit cap: {ctx.get('max_units', 18)}",
        f"Taken or in progress: {', '.join(ctx.get('taken', [])) or 'nothing listed'}",
    ]
    if ctx.get("open"):
        lines.append("Open requirements: " + "; ".join(ctx["open"])[:1500])
    for key, label in (("interests", "Interests"), ("goals", "Goals"), ("avoid", "Avoid"), ("notes", "Other notes")):
        if ctx.get(key):
            lines.append(f"{label}: {str(ctx[key])[:600]}")
    if ctx.get("draft"):
        lines.append("Rule-based draft: " + ", ".join(ctx["draft"]))
    return "\n".join(lines)


def extract_json(text: str) -> dict:
    text = (text or "").strip()
    m = re.search(r"```(?:json|plan)?\s*(\{.*?\})\s*```", text, re.S)
    raw = m.group(1) if m else text[text.find("{"): text.rfind("}") + 1] if "{" in text else ""
    try:
        return json.loads(raw) if raw else {}
    except json.JSONDecodeError:
        return {}


# ---------------------------------------------------------------- validation

def eligible(code: str, taken: set[str], catalog) -> tuple[bool, str]:
    rec = catalog.course(code)
    if not rec:
        return False, "not in the SIS catalogue"
    if code in taken:
        return False, "already taken"
    unmet = [g for g in rec.get("prereq", []) if not any(p in taken for p in g)]
    if unmet:
        return False, "needs " + " and ".join("/".join(g) for g in unmet)
    if any(x in taken for x in rec.get("exclusion", [])):
        return False, "excluded by a course already taken"
    return True, ""


def validate_picks(picks, candidates: dict[str, dict], taken: set[str], cap: float, catalog) -> tuple[list[dict], list[str]]:
    """Keep picks that are candidates, eligible and under the cap; explain every drop."""
    out, dropped, units, seen = [], [], 0.0, set()
    for p in picks if isinstance(picks, list) else []:
        code = str((p or {}).get("code", "")).upper().replace(" ", "")
        if not code or code in seen:
            continue
        seen.add(code)
        if code not in candidates:
            dropped.append(f"{code}: not one of the eligible candidates")
            continue
        ok, why = eligible(code, taken, catalog)
        if not ok:
            dropped.append(f"{code}: {why}")
            continue
        u = float(candidates[code].get("units") or 3)
        if units + u > cap + 1e-9:
            dropped.append(f"{code}: over the {cap:g}-unit cap")
            continue
        excl = set(catalog.course(code).get("exclusion", []))
        clash = next((q["code"] for q in out if q["code"] in excl), None)
        if clash:
            dropped.append(f"{code}: excludes {clash}, already picked")
            continue
        units += u
        out.append({"code": code, "reason": str(p.get("reason", ""))[:500], "units": u})
    return out, dropped


def clean_candidates(raw) -> dict[str, dict]:
    out = {}
    for c in (raw or [])[:MAX_CANDIDATES]:
        if isinstance(c, dict) and c.get("code"):
            code = str(c["code"]).upper()
            out[code] = {"code": code, "title": str(c.get("title", ""))[:120], "units": c.get("units"),
                         "block": str(c.get("block", ""))[:80], "desc": str(c.get("desc", ""))[:300],
                         "reasons": [str(x)[:160] for x in (c.get("reasons") or [])][:5]}
    return out


def clean_context(raw) -> dict:
    raw = raw if isinstance(raw, dict) else {}
    ctx = {k: str(raw.get(k, ""))[:800] for k in ("programme", "variant", "term", "interests", "goals", "avoid", "notes")}
    ctx["taken"] = [str(c).upper()[:12] for c in (raw.get("taken") or [])][:120]
    ctx["open"] = [str(x)[:200] for x in (raw.get("open") or [])][:20]
    ctx["draft"] = [str(c).upper()[:12] for c in (raw.get("draft") or [])][:12]
    try:
        ctx["max_units"] = max(3.0, min(float(raw.get("max_units", 18)), 21.0))
    except (TypeError, ValueError):
        ctx["max_units"] = 18.0
    return ctx


# ---------------------------------------------------------------- the two calls

def refine(llm: DeepSeek, ctx: dict, candidates: dict[str, dict], catalog) -> dict:
    msgs = [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": f"{REFINE}\n\nSTUDENT\n{context_text(ctx)}\n\nCANDIDATES\n" + "\n".join(card(c) for c in candidates.values())},
    ]
    reply = llm.chat(msgs, json_mode=True)
    data = extract_json(reply.get("content", ""))
    taken = set(ctx["taken"])
    picks, dropped = validate_picks(data.get("picks"), candidates, taken, ctx["max_units"], catalog)
    alts = [{"code": a["code"], "reason": a["reason"]} for a in validate_picks(data.get("alternatives"), candidates, taken, 99, catalog)[0]
            if a["code"] not in {p["code"] for p in picks}][:5]
    return {"picks": picks, "dropped": dropped, "summary": str(data.get("summary", ""))[:1200], "alternatives": alts,
            "questions": [str(q)[:200] for q in (data.get("questions") or [])][:2]}


TOOLS = [
    {"type": "function", "function": {
        "name": "search_courses", "description": "Search all CUHK-SZ undergraduate courses by topic words (English or Chinese). Returns code, title, units and whether the student is eligible now.",
        "parameters": {"type": "object", "properties": {"query": {"type": "string"}, "limit": {"type": "integer", "minimum": 1, "maximum": 15}}, "required": ["query"]}}},
    {"type": "function", "function": {
        "name": "get_course", "description": "Full SIS data of one course: description, prerequisites, assessment, weekly topics.",
        "parameters": {"type": "object", "properties": {"code": {"type": "string"}}, "required": ["code"]}}},
]


def run_tool(name: str, args: dict, ctx: dict, candidates: dict, catalog, search: Search) -> str:
    taken = set(ctx["taken"])
    if name == "search_courses":
        hits = search.query(str(args.get("query", ""))[:200], limit=int(args.get("limit") or 8))
        rows = []
        for code, score in hits:
            rec = catalog.course(code)
            if not rec or rec.get("career") != "Undergraduate":
                continue
            ok, why = eligible(code, taken, catalog)
            rows.append({"code": code, "title": rec["title"], "units": rec["units"], "eligible": ok and code in candidates,
                         "note": why or ("" if code in candidates else "eligible by prerequisites but not in the candidate list")})
        return json.dumps(rows[:15], ensure_ascii=False)
    if name == "get_course":
        rec = catalog.course(str(args.get("code", "")))
        if not rec:
            return json.dumps({"error": "no such course"})
        o = rec.get("outline") or {}
        return json.dumps({"code": rec["code"], "title": rec["title"], "units": rec["units"], "description": (rec.get("description") or "")[:1200],
                           "prerequisites": rec.get("prereq"), "exclusions": rec.get("exclusion"),
                           "assessment": o.get("assessment"), "weeks": [w.get("topic") for w in (o.get("teaching_plan") or [])][:16],
                           "eligible_now": eligible(rec["code"], taken, catalog)[0]}, ensure_ascii=False)
    return json.dumps({"error": f"unknown tool {name}"})


def chat(llm: DeepSeek, messages: list[dict], ctx: dict, candidates: dict[str, dict], catalog, search: Search) -> dict:
    convo = [{"role": "system", "content": f"{SYSTEM}\n\n{CHAT}\n\nWHAT THE APP KNOWS ABOUT THE STUDENT\n{context_text(ctx)}\n\nCANDIDATES\n"
              + "\n".join(card(c) for c in candidates.values())}]
    for m in messages[-MAX_MESSAGES:]:
        if isinstance(m, dict) and m.get("role") in ("user", "assistant") and isinstance(m.get("content"), str):
            convo.append({"role": m["role"], "content": m["content"][:4000]})
    reply = {}
    for _ in range(MAX_TOOL_ROUNDS + 1):
        reply = llm.chat(convo, tools=TOOLS)
        calls = reply.get("tool_calls") or []
        if not calls:
            break
        convo.append({"role": "assistant", "content": reply.get("content") or "", "tool_calls": calls})
        for call in calls[:6]:
            fn = call.get("function", {})
            try:
                args = json.loads(fn.get("arguments") or "{}")
            except json.JSONDecodeError:
                args = {}
            convo.append({"role": "tool", "tool_call_id": call.get("id", ""), "content": run_tool(fn.get("name", ""), args, ctx, candidates, catalog, search)})
    text = reply.get("content") or ""
    plan = None
    if "```plan" in text or '"picks"' in text:
        data = extract_json(text)
        picks, dropped = validate_picks(data.get("picks"), candidates, set(ctx["taken"]), ctx["max_units"], catalog)
        plan = {"picks": picks, "dropped": dropped}
        text = re.sub(r"```plan.*?```", "", text, flags=re.S).strip()
    return {"reply": text[:6000], "plan": plan}

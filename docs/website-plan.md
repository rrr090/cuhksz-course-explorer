# Website plan: course browser, planner and advisor for any CUHK-SZ student

Status 2026-11-27: Phases 1, 2 and 4 done, Phase 5 prepared (`cuhksz-courses bundle`); Phase 3 (class
search) failed on the real SIS and is parked. What is left needs the user's accounts: a private
repo, a host (Render/Koyeb), a mail provider (Brevo) and optionally a DeepSeek key.

## Done 2026-11-27 (demo)

- **Schemes (Phase 4)**: 40 registry study-scheme PDFs (latest cohort per programme, linked from the
  Telegram course-selection guides) → `data/schemes/*.json`, format in `docs/scheme-format.md`,
  validated by `cuhksz-courses schemes check` (0 errors; remaining warnings are codes SIS does not
  list, each explained in the file's `review`). `app/schemes.test.js` evaluates every file.
- **Planner**: every scheme selectable (grouped by school), variants (stream/concentration/1st major),
  blocks with limits (e.g. "≥18 units from (a)"), choose-N, text blocks, University Core, optional
  specializations, recommended pattern loading, "I'm about to start" term, longer programmes.
- **Advisor (Phase 2)**: `app/advisor.js` (rule-based, works without a key) + form and chat UI
  (`app/advisor-ui.js`). Without a key the chat is a short guided script; with `DEEPSEEK_API_KEY`
  the AI reviews suggestions (`/api/advisor/refine`) and runs the chat with tools
  (`/api/advisor/chat`: `search_courses`, `get_course`). The server validates every AI pick
  (candidate, SIS prerequisites, exclusions, unit cap) and caps calls per user/day.
  Tested end to end against a mock DeepSeek.
- **Search**: `/api/search` BM25 over title, EN/ZH description, outline topics and outcomes.
- **Deploy**: `cuhksz-courses bundle` → `deploy/` (Dockerfile, DEPLOY.md, public data.json, newest
  SIS snapshot only); `COURSES_TRUST_PROXY` for the host's proxy; `COURSES_ROOT` for the image.

## Decisions (from the user, 2026-11-27)

| Question | Answer | Consequence |
|---|---|---|
| Who | Any CUHK-SZ student | Browse/plan any of the 1,733 SIS courses; degree checks per major once its scheme exists |
| Where | Public site on a free overseas host | Stateless server (no database, no disk), Docker image, sleeps when idle |
| Access | Whole site behind a `@link.cuhk.edu.cn` email login | SIS content is university-internal: nothing but the login page is public |
| LLM | DeepSeek | `DEEPSEEK_API_KEY` env var on the server only; OpenAI-compatible API, function calling |
| Advisor | Both: form → plan, and chat that asks then plans | Same backend pipeline, two front ends |
| Majors | User supplies study-scheme PDFs | Generic scheme format + parser; AI scheme converted first |
| Next term | New SIS class-search crawl (user on VPN) | "Offered next term", sections, timetable clashes |

## Architecture

```
browser (static app/, vanilla ES modules, no build step)
  ├─ rules.js           degree + prerequisite checks, runs client side (also in node tests)
  ├─ Catalogue view     search/filter all courses, course page
  ├─ Planner view       8 terms, any course, major picker (scheme checks if the major has one)
  └─ Advisor view       form mode + chat mode (streamed)
        │  fetch /api/*  (session cookie)
FastAPI server (src/cuhksz_courses/web/)
  ├─ auth.py      email code login, stateless signed tokens (no DB)
  ├─ catalog.py   loads data/sis/<newest>/ + schemes once at start; compact + full views
  ├─ advisor.py   eligibility → retrieval → DeepSeek → validation
  └─ limits.py    per-user and global daily caps (in memory)
```

Why stateless: free hosts (Render, Koyeb) have no persistent disk on the free
tier and restart often. Login codes and sessions are HMAC-signed tokens;
plans live in the browser (localStorage + export/import file). The only
state lost on restart is the rate-limit counters, which is acceptable.

### Auth

1. `POST /api/auth/start {email}`: only `…@link.cuhk.edu.cn` (students) and
   `…@cuhk.edu.cn` (staff). Server emails a 6-digit code and returns a signed
   challenge (email, hash of code, expiry 10 min) in an HttpOnly cookie.
2. `POST /api/auth/verify {code}`: checks the challenge, sets a signed
   session cookie (30 days). Everything except `/`, the login page and its
   assets requires it. Wrong-code attempts are capped per challenge.
3. Email delivery is pluggable: `console` (dev: code printed in the server
   log), `smtp`, or an HTTP API provider (Brevo/Resend), chosen by env var.
   Free hosts often block SMTP ports, so an HTTP provider is the likely choice.

### Data the server ships

- Compact catalogue (all courses): code, title, units, subject, school,
  career, level, short description, prereq/coreq/exclusion groups. About
  1 MB, gzipped. Sent once after login, cached by the browser.
- Full course record on demand: outline, weekly plan, assessment, readings.
- Schemes: `data/schemes/<major>.json` in the generic format (Phase 4).
- Deploying needs the SIS snapshot inside the image, so the deploy repo or
  image must be **private**. Never push `data/sis/` to a public repo.

### Advisor pipeline (Phase 2)

Same pipeline for form and chat:

1. **Context**: major (+ stream), year/term, courses taken, courses planned,
   max units next term, interests (free text, any language), goals.
2. **Eligibility** (deterministic, Python mirror of the prereq check): not
   taken, prerequisites met by taken courses, corequisites met or co-planned,
   no exclusion hit, offered next term (Phase 3 data; before that, "unknown").
   If the major has a scheme, rules.js output tells which requirement slots
   are still open; the browser sends those along.
3. **Retrieval** over eligible courses only: BM25 on title + description +
   outline topics + weekly plan (English and Chinese), with the interest text
   expanded into keywords by one cheap LLM call. No vector DB: DeepSeek has
   no embedding API and BM25 over ~1.7K short documents is fast and good
   enough; revisit if evaluation says otherwise.
4. **Ranking + plan**: DeepSeek gets about 40 candidate cards plus the
   context and returns JSON: chosen courses, total units, a reason per
   course quoting the course data, which slot each fills, and alternatives.
5. **Validation**: server re-checks every chosen code (exists, eligible, units
   cap); invalid picks are dropped and reported. The browser re-checks with
   rules.js before "Add to planner".

Chat mode is the same model with tools (function calling):
`search_courses(query, filters)`, `get_course(code)`, `check_plan(codes)`.
The system prompt makes it ask 2-4 questions first when the context is thin
(workload, interests, career aim, stream), then propose a plan. Answers stream
over SSE.

Cost control: per user 30 advisor calls a day, global daily cap, max tokens
per call, and the catalogue is never sent whole (retrieval keeps prompts
under ~12K tokens).

Evaluation: a dozen scripted student profiles (AI Y1, CSE Y2, Finance Y3, …)
with expected properties (all picks eligible, units under cap, fills open
required slots first). Run as a test with a recorded LLM response, and live
on demand.

## Phases

| # | What | Needs from the user |
|---|---|---|
| 1 | FastAPI server + login gate; catalogue view of all 1,733 courses; course page; planner takes any course; prereq/coreq/exclusion checks for every course | nothing (dev login prints the code) |
| 2 | Advisor: form mode, then chat mode; eval profiles | a DeepSeek API key in `.env` |
| 3 | SIS class search: record mode (user does one search, the tool saves every page state), parser, crawler; "offered next term", sections, clash check | one VPN session to record, one to crawl |
| 4 | Generic scheme format; convert AI scheme; parse the PDFs the user brings | study-scheme PDFs in `raw/schemes/` |
| 5 | Deploy: Dockerfile, private image/repo, host (Render or Koyeb), email provider, domain optional | host account, email provider account |

## Open risks

- Publishing SIS content even behind a campus login is the user's call; the
  registry may still object. The login gate keeps it to CUHK-SZ members.
- Free hosts sleep: first request after idle takes 30-60 s.
- Overseas hosts can be slow from mainland China; Hong Kong hosting is the
  fallback if students complain.
- Mail to `@link.cuhk.edu.cn` (Microsoft 365) may land in junk from a new
  sender; test early in Phase 5.

## Phase 3 run book: crawling SIS Class Search (2026-11-27)

**Result: the crawl did not work on the real SIS** (it read the term list, but no result pages were
saved). Parked at the user's request; the site works without timetable data and says so.

Built: `src/cuhksz_courses/sis_classes.py`, tested end to end against a mock
PeopleSoft Class Search (`tests/mock_class_search.py`: term switch, "open
classes only" ticked by default, ">50 classes" prompt, "exceeds the maximum"
split, empty subject, resume). Not yet tried on the real SIS.

**Fixed 2026-11-29** (why the first run saved nothing): `--terms "Term 2"` matched every Term 2 from
2014-15 to 2034-35, and the subject list came back empty, most likely because CUHK-SZ's form takes
the subject in a text box, not a dropdown. Now the crawler:
- needs one clear term (exact label or code; a partial label must match exactly one term);
- types each subject code from the SIS catalogue when the subject field is a text box;
- saves the Class Search form as SIS showed it (redacted) to `raw/sis/classes/_record/` on every run;
- stops with a message instead of creating empty term folders when it cannot find the subject field.
Tested end to end against the mock in both modes (`tests/mock_class_search.py 8765 text`).

**Fixed 2026-12-02** (why the 2026-11-29 run stalled on the search form). The pages saved that day show:
- The form says "Select at least 2 search criteria". "Show open classes only" counts as one, so after the
  crawler unticked it, a subject alone was refused. The refusal can come as a browser alert, which
  Playwright closed silently, so the crawler waited on the form until a search was done by hand in the window.
  That page (AIE, Term 1, open classes only) was then saved as GGE / Term 2, and the parser read 0 rows from it.
- The subject dropdown posts back to SIS on change (like the term). The crawler moved on after 0.6 s, so
  its next steps could land while SIS was still answering and get lost.
- Results show at most 3 sections per course ("First 1-3 of 6") until "View All Sections" is pressed.
- CUHK-SZ result rows use `DERIVED_CLSRCH_SSR_CLASSNAME_LONG$j` ("L01-LEC(4236)"), not `MTG_CLASS_NBR$j`.

The crawler now waits for SIS to go idle and for a new state number after every change; adds
"course number >= 0" as a second criterion that matches everything (if SIS does not count it, it
searches career by career, and remembers that for the rest of the run); listens for browser dialogs;
presses every "View All Sections" before saving; refuses a results page whose term or subject is not
the one it asked for; splits a too-big subject by career, then by single course number from the
catalogue. The parser reads the CUHK-SZ layout (plus enrolled/capacity, session, one room per meeting)
and skips pages for another term. The mock copies all of this (`tests/mock_class_search.py 8765
[text] [nbr-ignored]`); all three modes pass end to end in headless Edge. The bad 2026-11-29 page
moved to `raw/sis/classes/_record/bad-2026-11-29/`. **Leave the browser window alone during a crawl.**

In the project folder:

    uv run --extra sis cuhksz-courses sis classes crawl --list
        # logs in, opens Class Search, prints the terms SIS offers, stops
    uv run --extra sis cuhksz-courses sis classes crawl --terms "2026-27 Term 2" --limit 3
        # test run: first 3 subjects of matching terms
    uv run --extra sis cuhksz-courses sis classes crawl --terms "2026-27 Term 2"
        # everything for that term; rerun the same command to resume

If Class Search does not open or the crawl fails on the first subject:

    uv run --extra sis cuhksz-courses sis classes record
        # click through one search by hand; every page state is saved to raw/sis/classes/_record/

Then: `uv run cuhksz-courses sis classes parse` writes `classes.json`
into the newest `data/sis/<date>/` snapshot. Raw pages stay in
`raw/sis/classes/<term>/` (git-ignored); failures leave a screenshot and the
page in `raw/sis/classes/<term>/_debug/`.

**2026-12-02, full Term 2 run:** 117 subjects, 344 courses, all of them postgraduate (5000+): with
"course number >= 0" SIS returned no 1000-4000 course (course numbers are compared as text). On the
user's call the second criterion is now "course number <= 5" (`NBR_VALUE`), which covers 1000-4999.
The ">= 0" pages are kept as `ge0-*.html` (index `_ge0-index.jsonl`) and merged by `parse`.

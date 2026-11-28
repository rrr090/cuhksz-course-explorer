# CUHK-SZ Course Explorer

A website where any CUHK-Shenzhen student can browse every course in SIS, plan
their degree against their study scheme, and get next-term course suggestions.

- **Courses**: all 1,733 SIS courses, with search, filters, the full SIS record
  and outline, and the official prerequisites, corequisites and exclusions.
- **Planner**: 8 terms (12 for Clinical Medicine), drag and drop. It checks the
  40 study schemes of 2025-26/2026-27 (every major on the registry site, including
  streams, concentrations and double majors), University Core, prerequisite order,
  exclusions and units per term. The AI major also has a detailed hand-built planner.
- **Advisor**: a form or a chat that suggests next term's courses. It
  always works without AI: required courses due this term come first, then courses
  that open the most later courses, then electives matching your interests (BM25
  over SIS descriptions and outlines, any language). With a DeepSeek key, an AI can
  review the suggestions and hold the chat. It may only pick courses that passed the
  checks, and the server re-checks every pick.
- **Compare**: up to 4 courses side by side.

Everything is behind a `@link.cuhk.edu.cn` email login.

## Run it locally

    uv sync --extra dev
    uv run cuhksz-courses serve --open          # 127.0.0.1:8000, login off

With login, as on the public site (the code is printed in the terminal):

    uv run cuhksz-courses web

Settings go in a git-ignored `.env` (see `src/cuhksz_courses/web/settings.py`), e.g.
`DEEPSEEK_API_KEY=...` to turn on the AI review and chat.

## Data

| Folder | What | In git? |
|---|---|---|
| `data/sis/<date>/` | SIS catalogue crawl + parsed requirements | no (university-internal) |
| `data/schemes/*.json` | 40 study schemes in the generic format (`docs/scheme-format.md`), converted from the registry PDFs | yes (public documents) |
| `data/scheme.json` | the hand-built AI scheme | yes |
| `raw/` | crawl pages, PDFs | no |

Refresh the pieces:

    uv run --extra sis cuhksz-courses sis crawl     # on campus VPN
    uv run cuhksz-courses sis parse && uv run cuhksz-courses sis reqs
    uv run cuhksz-courses schemes check             # validate the scheme files against SIS

## Tests

    uv run pytest
    node --test app/*.test.js

## Deploy

    uv run cuhksz-courses bundle      # -> deploy/, with a Dockerfile and DEPLOY.md

The bundle contains SIS data. Push it to a **private** repository only, then follow
`deploy/DEPLOY.md` (Render or Koyeb free tier, mail provider, secrets).

## Known gaps

- Next term's class timetable is not loaded: the SIS Class Search crawler
  (`sis classes`) did not work against the real SIS. The advisor therefore cannot
  know which courses run next term. It warns when the study scheme or Blackboard
  history places a course in the other term, and tells students to confirm in SIS.
- The study schemes were converted from the PDFs with the help of an LLM and checked by
  `schemes check` (codes against SIS, unit totals) and by tests that complete each
  recommended pattern. Each file's `review` list names what could not be expressed.
  The registry PDF is the authority.

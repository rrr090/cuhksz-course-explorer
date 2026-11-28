# Course recommender: pre-plan

Status: plan only, nothing built yet (2026-11-26). SIS data collection comes first.

## Core (v1)

The student enters:

- free text about their interests ("I love quantum physics and computers")
- their context: year and term, school, major, stream, and courses already taken

The recommender returns **5-8 courses they can take next term**, ranked. Each
course comes with a short reason built only from that course's profile, and
says which scheme slot it fills.

The split of work never changes:

| Step | Done by | Why |
|---|---|---|
| Eligibility (prereqs, open slots, offered next term) | `app/rules.js`, deterministic | Must never be wrong; already tested |
| Ranking by fit to interests and the written reasons | LLM | The judgement part |
| Final check before "Add to planner" | `rules.js` again | Catches anything the LLM got wrong |

Not in v1: multi-term plans (the planner already does that), other schools'
courses, chat or follow-up questions, use of grades.

No vector database or embeddings. The compact catalogue (about 150 tokens per
course × 101 courses ≈ 15K tokens) goes into the prompt whole. Retrieval only
becomes worth it with thousands of courses, e.g. all schools.

## Phase 0: SIS data (now)

**Update 2026-11-26:** this is automated. `cuhksz-courses sis crawl` (in
`src/cuhksz_courses/sis.py`) drives Edge through Playwright and saves every
course's detail and outline page to `raw/sis/crawl/`. It was tested end to end
against a mock SIS built from the saved pages. `cuhksz-courses sis parse`
writes `data/sis/catalog.json`. The manual steps below are kept for reference.

**Update 2026-11-27: Phase 0 done.** The real crawl ran on 2026-11-26 (1,754
courses visited, 1,733 parsed in 85 subjects, 1,124 with outlines). Snapshots
now live in dated folders, `data/sis/YYYY-MM-DD/` (git-ignored):

    uv run cuhksz-courses sis parse --out data/sis/2026-11-26/catalog.json
    uv run cuhksz-courses sis reqs        # -> requirements.json in the newest snapshot
    uv run cuhksz-courses build           # app/data.json reads the newest snapshot

`src/cuhksz_courses/sis_reqs.py` parses the detail page's "Enrollment
Requirement" (the rule SIS enforces) into prerequisite / corequisite /
exclusion groups. 94 of the 110 non-slot scheme courses are in SIS; all 94
parse with no doubts (40 of 1,732 catalogue rows are flagged, mostly the ENB
English-business rules). Official groups replace the inferred ones in the
planner; the 16 codes SIS does not list keep their inferred groups.

Conflicts between SIS's wording and the recommended patterns (checked by hand,
pinned in `app/rules.test.js` KNOWN_SIS_CONFLICTS):

- Theory: STA2002H and DDA4230 accept STA2001H, not AIE2040 (the School
  Package either/or). DDA4220 needs DDA3020/CSC4020/DDA2020/FTE4560, none in
  the AI scheme.
- Business: BMA3001 wants STA2001H, not AIE2040; MKT3310 needs MKT2010 and
  ECO3080 needs ECO3121, both outside the scheme.
- AIE4901/AIE4902 (Capstone I/II, both Major Required) list each other as
  exclusions. The export ignores an exclusion between two required courses
  and says so in the drawer.

Worth asking the AI programme office whether AI students get these waived.

SIS only works on the campus VPN, and the VPN cuts Claude off. So: the user
saves pages while on VPN, and Claude parses them offline later.

Pages to save into `raw/sis/` (git-ignored), in priority order:

1. **Course catalogue detail** for each scheme course: description, units,
   **enrollment requirements** (official prereqs), course attributes.
   Folder: `raw/sis/catalog/`.
2. **Class search for next term**: which courses are actually offered,
   sections, times, instructors. Folder: `raw/sis/classes/<term>/`.
3. *(optional)* The user's own course history, to fill "courses taken"
   automatically. Folder: `raw/sis/me/`. Stays local and is never sent to an
   LLM.

How to save:

- If SIS is PeopleSoft, which is likely, the content sits inside an iframe.
  Ctrl+S on the outer page can save an empty shell. Check a saved file once
  before saving all of them. If it is empty, right-click inside the content
  → "Save as", or open the frame in its own tab first.
- "Webpage, HTML only" is enough. One file per course, named by code
  (`AIE2001.html`).
- Write down the navigation path once (menu → search → result) in
  `raw/sis/NOTES.md`.

What Claude builds after that:

- `cuhksz-courses sis parse` → `data/sis/catalog.json` and `data/sis/classes-<term>.json`
- `cuhksz-courses sis merge` → profiles get `prereqs_official`, which replaces
  the inferred groups in the planner. Inferred groups stay as a fallback and
  are labelled that way in the UI.
- A node test: all 5 official study patterns stay valid under the official
  prereqs. If one fails, the SIS text or our parse is wrong. Check it by hand.

## Phase 1: baseline without an LLM

Eligible set from `rules.js`, then score by overlap between the words in the
interest text and each course's `topics`/`summary`, adjusted by intensity
preferences.

This gives three things: a fallback when no API key is set, a baseline the
LLM has to beat, and a working feature for the app on day one.

## Phase 2: LLM ranker

Flow, so the rules are not duplicated in Python:

```
browser: rules.js computes the eligible set
   → POST /api/recommend {interests, context, eligible[]}   (local `serve`)
   → Python sends the compact catalogue + request to the LLM; API key stays server-side
   → JSON back: [{code, score, reason, evidence[], slot}]
   → server drops any code not in eligible[], then returns
```

- Provider behind one small interface (`llm.py`: `complete_json(system, user, schema)`),
  so the provider can be swapped with an env var.
- Prompt rules: rank only from the given list, base reasons only on profile
  fields, quote the field behind each claim in `evidence`, mark low-confidence
  profiles.
- Send only compact profiles. Blackboard materials (`materials/`, `data/bb/`)
  never go to an API.

## Phase 3: app panel

A "Suggest" tab with a text box and context taken from the planner (year and
courses done are already known). It shows ranked cards. Clicking a card opens
the existing drawer. "Add to planner" re-runs `rules.js`.

## Evaluation

`tests/personas.json` holds 8-10 personas, each with the picks a sensible
advisor would make, for example:

- Y1, loves quantum physics and computers
- Y2, hates proofs, wants an industry ML job
- Y1, weak at maths, likes design and HCI
- Y3, robotics stream, has done everything up to AIE3xxx

The metric is overlap between the top 5 and the expected picks, plus zero
ineligible picks (hard fail). Run it with `cuhksz-courses recommend --eval`
for the baseline and for each provider.

## LLM provider

Yes, Phase 2 needs an API from some provider. Phases 0 and 1 don't.

| Option | For | Against |
|---|---|---|
| **DeepSeek** | Works in mainland China without VPN, so a campus demo works. OpenAI-compatible API, JSON output mode, cheap, good Chinese | Weaker at strictly grounded explanations, which needs the validation step above |
| Qwen (Alibaba DashScope) | Also works in China, strong Chinese | Same caveat |
| Claude API | Strongest at following grounding rules and structured output | Anthropic doesn't serve mainland China, so access and payment are a problem for a campus demo |

Recommendation: start with **DeepSeek** through the provider interface. The
eval set will show whether a different model is worth switching to.

## Open questions

- Which term is "next"? Read it from the date, or let the user pick?
- Interest text in Chinese as well as English? Cheap with DeepSeek or Qwen,
  and good for the competition's intercultural theme.
- Should the competition entry be this project? Decide after Phase 1 works.

# Generic study-scheme format (format 1)

One JSON file per programme in `data/schemes/<id>.json`, converted from the
registry's study-scheme PDF (English part). The browser evaluates a student's
plan against it (`app/rules.js` `evaluateScheme`), and the advisor uses it to
know which requirements are still open. Check a file with

    uv run cuhksz-courses schemes check <id>

## Top level

```json
{
  "format": 1,
  "id": "cse",
  "programme": "Computer Science and Engineering",
  "school": "SDS",
  "kind": "single",
  "cohort": "2026-27 and thereafter",
  "updated": "2026-07-20",
  "source": "https://registry.cuhk.edu.cn/sites/default/files/....pdf",
  "variant_label": null,
  "variants": [ { "id": "default", "label": "Computer Science and Engineering", "total_units": 70, "blocks": [] } ],
  "specializations": [],
  "pattern": {},
  "units": {},
  "notes": [],
  "review": []
}
```

| Field | Meaning |
|---|---|
| `school` | `SSE`, `SME`, `SDS`, `HSS`, `MED`, `MUS`, `SAI`, or `X` for cross-school programmes |
| `kind` | `single`, `double` (two majors in one scheme), `joint` (joint programme), `x-double` ("X + ..." double major where X is any first major), `professional` (fixed curriculum, e.g. Clinical Medicine) |
| `cohort` | the "Applicable to students admitted in ..." wording |
| `updated` | the "Last Update" date as YYYY-MM-DD |
| `variant_label` | what the variants are called when the student must pick one: `"Stream"`, `"Concentration"`, `"Track"`; `null` when there is one variant |
| `variants` | one entry per mandatory stream/concentration that has its **own requirement list** (own blocks). A scheme without them has a single variant `"default"`. |
| `specializations` | optional, *declarable* streams that do not change the blocks (e.g. "may specialize in the AI stream by taking at least 4 of ..."): `{id, label, min_count or min_units, courses: [entries], note}` |
| `pattern` | the Recommended Course Pattern, keyed by variant id (see below); `{}` if the PDF has none |
| `units` | units for codes that SIS does not list but the scheme states, e.g. `{"MAT1002B": 3}` |
| `notes` | short paraphrases (one sentence each) of notes that matter when planning: substitutions, exemptions, "must be taken in Year 1", co-op, which courses count for major GPA |
| `review` | anything you could not express in this format or were unsure about, one line each. Empty if none. |

## Blocks

A variant's `blocks` are its requirement groups, in the order the PDF lists them.
A course counts toward one block only.

```json
{ "id": "school-package", "label": "School Package", "units": 23, "rule": "all",
  "courses": [["CSC1003", "CSC1001"], ["CSC1004", "CSC1002"], ["DDA1000"], ["MAT1001", "MAT1011"]] }
```

**Entries.** `courses` is a list of *entries*. An entry is a list of options;
taking any one option satisfies the entry. An option is a course code
(`"MAT1001"`) or a list of codes that must all be taken (`["PHY1001", "PHY1002"]`).
Expand the PDF's shorthand: `CSC1003, 1004` means `CSC1003`, `CSC1004`;
`MAT1001 or 1011` and `MAT1001/1011` mean one entry `["MAT1001", "MAT1011"]`;
`STA2001 or 2001H` means `["STA2001", "STA2001H"]`. Drop footnote marks like `[b]`.
Codes are upper case without spaces (`MAT 2002` becomes `MAT2002`).

**Rules.**

| `rule` | Satisfied when | Extra fields |
|---|---|---|
| `all` | every entry is satisfied | |
| `choose` | `count` entries are satisfied | `count` |
| `units` | courses from the pool add up to `units` | `patterns`, `limits` |
| `text` | cannot be checked automatically (e.g. "all Major Required courses of the 1st major", "any GE course") | `note` is required |

`units` is the block's unit total as printed. For `units` blocks it is the
minimum to reach. For a `units` block the pool is every code in `courses`
(entries are flattened) plus every SIS course whose code matches a regex in
`patterns` (e.g. `"^FIN[2-4]\\d{3}"` for "any FIN course at 2000 level or above").

`limits` restrict a `units` block. Each is `{label, courses: [codes] or patterns: [regex], min_units | max_units | min_count | max_count}`.
Examples: "no less than 18 units from (a)" becomes `{"label": "(a)", "min_units": 18, "courses": [... the (a) codes ...]}`;
"up to two courses below 3000 level" becomes `{"label": "below 3000 level", "max_count": 2, "patterns": ["^[A-Z]+[12]\\d{3}"]}`;
"15-24 units from list A and 0-9 from list B, 24 in total" becomes one block of 24
units over A and B, with `{"label": "list A", "min_units": 15, "courses": [A]}`.

Split mixed requirements into several blocks with the same label stem:
"HSS1004, 1011 and two courses from HSS1006, 1008, 1010 (12 units)" becomes
an `all` block (label "School Package", units 6) and a `choose` block (label
"School Package: two of", count 2, units 6). The unit totals of the split
blocks must add up to the printed total.

Optional fields on any block: `note` (the requirement wording, shortened),
`group` (e.g. `"1st major"` / `"2nd major"` in double majors).

## Recommended course pattern

```json
"pattern": { "default": [
  { "term": "Y1 T1", "items": [
      { "block": "school-package", "courses": [["CSC1003"], ["DDA1000"], ["MAT1001", "MAT1011"]] } ] },
  { "term": "Y2 T2", "items": [
      { "block": "required", "courses": [["CSC3060"]] },
      { "block": "electives", "count": 1, "units": 3, "note": "Any one elective course" } ] }
] }
```

`term` is `Y<year> T<1|2>` or `Y<year> Summer`. Items name a block id of the same
variant. They list either concrete course entries, or `count`/`units` for "any N
elective courses". In the PDF tables the year label is often printed
rotated/reversed (`raeY tsriF` = First Year) and "1st term"/"2nd term" may be
split as `st` / `1 term`.

## Not in the scheme

University Core (Chinese 3, English 12, Digital and AI Literacy 1, General
Education 18, PE 2) is the same for everyone and is handled by the app; do
not put it in blocks unless the scheme makes a specific course part of the major.

# Data sources (recon, 2026-11-20)

## Blackboard (bb.cuhk.edu.cn)
- Used only for **offering history**: which terms each scheme course has run in (e.g. "usually T1"), read with the
  owner's own logged-in session. Blackboard has no course descriptions.
- Course materials of the owner's enrolled courses can be dropped into `materials/` (git-ignored, never published).
- The detailed recon notes are kept privately and are not part of this repository.

## University library course guides (cuhk-shenzhen.libguides.com): public
- One guide per course with the official **course description** and **recommended books**. No prerequisites.
- Guide lists per subject: `GET /sb_process.php?action=540&subject_id=<id>` returns HTML with `c.php?g=<id>` links.
  Subjects scanned: SDS 173297, SSE 173296 (+ 174308 CS&ECE, 174322 Math, 174324 Chem, 174321 MSE, 174320, 174323),
  SME 173295, Management & Economics 153344, Science & Engineering 153321/153316/153322/153325/153334/153337, Data Science 171402,
  HSS 173287/173289/173293.
- 445 guides in those subjects. 51 of the 101 scheme courses have one. Missing: mostly new AIE courses, plus
  STA2002H, BMA3001/3011, CSC3060/4001/4107/4240, ECE3300/4011/4310/4320/4520, CHM4342, ACT4244, ECO3090, FIN3090, MAT2041, AIE2040.
- Check titles: CHM2210's guide is "Inorganic Chemistry"; ECE3080's guide is "Microprocessor and Computer Systems".

## Prerequisites
- No public source found (two web searches, the school sites and the library guides). Syllabi like MAT1001 don't list them.
- Still to check: does SIS (course registration) show enrolment requirements? Otherwise prerequisites are inferred and marked as such.

## Other public sources seen
- Equivalence lists from CUHK (main campus) map CUHK-SZ codes to CUHK courses, e.g. CSC3200 ~ CSCI2100, DDA4220 ~ AIST4010.
  Useful for borrowing public CUHK syllabi as preparation material.
- Course pages by TAs or instructors on GitHub Pages (e.g. a CSC3100 TA page).

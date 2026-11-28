"""All SIS courses, loaded once: a compact list for browsing and full records on demand."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from cuhksz_courses.export import required_together, sis_record
from cuhksz_courses.sis_reqs import by_code, latest_dir, parse

SCHOOLS = {
    "Sch of Humanities and Soc Sci": "School of Humanities and Social Science",
    "Sch of Management and Economic": "School of Management and Economics",
    "Sch of Science and Engineering": "School of Science and Engineering",
    "Sch of Artificial Intelligence": "School of Artificial Intelligence",
    "Cetr for Innov Desig Entrepre": "Centre for Innovation, Design and Entrepreneurship",
}
SHORT_DESC = 260


def school_name(group: str) -> str:
    return SCHOOLS.get(group, group or "Other")


def _short(text: str) -> str:
    text = " ".join((text or "").split())
    return text if len(text) <= SHORT_DESC else text[: SHORT_DESC - 1].rsplit(" ", 1)[0] + "…"


class Catalog:
    def __init__(self, root: Path):
        self.root = Path(root)
        folder = latest_dir(self.root)
        path = folder / "catalog.json"
        if not path.exists():
            raise FileNotFoundError(f"no SIS snapshot: run `cuhksz-courses sis parse` first ({path})")
        self.snapshot = folder.name
        raw = by_code(json.loads(path.read_text(encoding="utf-8")))
        scheme_path = self.root / "data" / "scheme.json"
        required = required_together(json.loads(scheme_path.read_text(encoding="utf-8"))) if scheme_path.exists() else set()

        self.full: dict[str, dict] = {}
        compact = []
        for code, c in sorted(raw.items()):
            text = c.get("enrollment_requirement", "")
            rec = sis_record(c, {"text": text, **parse(text, code)})
            # A required sequence listed as mutual exclusions (AIE4901/AIE4902) is a SIS slip.
            if code in required:
                bad = [x for x in rec["exclusion"] if x in required]
                if bad:
                    rec["exclusion"] = [x for x in rec["exclusion"] if x not in bad]
                    rec["overridden"] = [f"SIS lists {x} as an exclusion, but the AI study scheme requires both; ignored" for x in bad]
            nbr = c.get("nbr", "")
            rec.update(code=code, subject=c.get("subject", ""), subject_name=c.get("subject_name", ""),
                       school=school_name(c.get("academic_group", "")),
                       level=int(nbr[0]) * 1000 if nbr[:1].isdigit() else None,
                       language=(c.get("attributes") or "").replace("Medium of Instruction:", "").strip())
            self.full[code] = rec
            compact.append({
                "code": code, "title": rec["title"], "units": rec["units"], "subject": rec["subject"],
                "subject_name": rec["subject_name"], "school": rec["school"], "career": rec["career"],
                "level": rec["level"], "language": rec["language"], "desc": _short(rec["description"]),
                "prereq": rec["prereq"], "coreq": rec["coreq"], "exclusion": rec["exclusion"],
                "outline": rec["outline"] is not None,
            })
        self.compact = {"snapshot": self.snapshot, "count": len(compact), "courses": compact,
                        "schools": sorted({c["school"] for c in compact}),
                        "subjects": {c["subject"]: c["subject_name"] for c in compact}}
        self.compact_bytes = json.dumps(self.compact, ensure_ascii=False, separators=(",", ":")).encode()
        self.etag = hashlib.sha256(self.compact_bytes).hexdigest()[:16]

    def course(self, code: str) -> dict | None:
        return self.full.get(code.upper())

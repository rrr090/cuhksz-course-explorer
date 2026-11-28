"""Generic study schemes (docs/scheme-format.md): load, index and check against SIS."""
from __future__ import annotations

import json
import re
from pathlib import Path

CODE = re.compile(r"^[A-Z]{2,5}\d{4}[A-Z]{0,2}$")
TERM = re.compile(r"^Y[1-6] (T[12]|Summer)$")
RULES = {"all", "choose", "units", "text"}
KINDS = {"single", "double", "joint", "x-double", "professional"}
SCHOOLS = {"SSE", "SME", "SDS", "HSS", "MED", "MUS", "SAI", "X"}


def sis_units(value) -> float:
    """SIS units: a number, or a range like '0.00 - 10.00' (take the low end)."""
    if isinstance(value, (int, float)):
        return float(value)
    m = re.match(r"\s*(\d+(?:\.\d+)?)", str(value or ""))
    return float(m.group(1)) if m else 0.0


def scheme_dir(root: Path) -> Path:
    return Path(root) / "data" / "schemes"


def load_all(root: Path) -> dict[str, dict]:
    out = {}
    for f in sorted(scheme_dir(root).glob("*.json")):
        s = json.loads(f.read_text(encoding="utf-8"))
        out[s.get("id") or f.stem] = s
    return out


def options(entry) -> list[list[str]]:
    """An entry as a list of options, each a list of codes that must all be taken."""
    return [o if isinstance(o, list) else [o] for o in entry]


def entry_codes(entries) -> list[str]:
    return [c for e in entries for o in options(e) for c in o]


def block_pool(block: dict, all_codes) -> set[str]:
    pool = set(entry_codes(block.get("courses", [])))
    for p in block.get("patterns", []):
        rx = re.compile(p)
        pool |= {c for c in all_codes if rx.search(c)}
    return pool


def summary(s: dict) -> dict:
    """The short form for the major picker."""
    return {"id": s["id"], "programme": s["programme"], "school": s.get("school"), "kind": s.get("kind"),
            "cohort": s.get("cohort"), "variant_label": s.get("variant_label"),
            "variants": [{"id": v["id"], "label": v["label"], "total_units": v.get("total_units")} for v in s["variants"]]}


def check(s: dict, units: dict[str, float]) -> tuple[list[str], list[str]]:
    """(errors, warnings). `units` maps every SIS code to its units."""
    errors: list[str] = []
    warn: list[str] = []
    E, W = errors.append, warn.append
    for key in ("format", "id", "programme", "school", "kind", "cohort", "source", "variants"):
        if key not in s:
            E(f"missing top-level field {key!r}")
    if s.get("kind") not in KINDS:
        E(f"kind {s.get('kind')!r} not in {sorted(KINDS)}")
    if s.get("school") not in SCHOOLS:
        E(f"school {s.get('school')!r} not in {sorted(SCHOOLS)}")
    extra = s.get("units", {})
    known = set(units) | set(extra)

    def codes_ok(where: str, codes):
        for c in codes:
            if not isinstance(c, str) or not CODE.match(c):
                E(f"{where}: bad code {c!r}")
            elif c not in known:
                W(f"{where}: {c} is not in SIS (add to top-level 'units' if the scheme states its units)")

    def entries_ok(where: str, entries):
        if not isinstance(entries, list):
            E(f"{where}: courses must be a list of entries")
            return
        for e in entries:
            if not isinstance(e, list) or not e:
                E(f"{where}: entry {e!r} must be a non-empty list of options")
                continue
            for o in e:
                if isinstance(o, list):
                    if not o or not all(isinstance(c, str) for c in o):
                        E(f"{where}: option {o!r} must be a code or a list of codes")
                elif not isinstance(o, str):
                    E(f"{where}: option {o!r} must be a code or a list of codes")
        codes_ok(where, entry_codes([e for e in entries if isinstance(e, list)]))

    def u(code):
        return extra.get(code, units.get(code))

    def entry_min_units(e):
        vals = [sum(u(c) or 0 for c in o) for o in options(e)]
        return min(vals) if vals else 0

    ids = set()
    variant_ids = set()
    for v in s.get("variants", []):
        vid = v.get("id")
        if not vid or vid in variant_ids:
            E(f"variant id {vid!r} missing or repeated")
        variant_ids.add(vid)
        where_v = f"variant {vid}"
        block_ids = set()
        total = 0.0
        for b in v.get("blocks", []):
            bid = b.get("id")
            where = f"{where_v} block {bid}"
            if not bid or bid in block_ids:
                E(f"{where}: block id missing or repeated")
            block_ids.add(bid)
            rule = b.get("rule")
            if rule not in RULES:
                E(f"{where}: rule {rule!r} not in {sorted(RULES)}")
                continue
            if not isinstance(b.get("units"), (int, float)):
                E(f"{where}: units must be a number")
                continue
            total += b["units"]
            entries_ok(where, b.get("courses", []))
            for p in b.get("patterns", []):
                try:
                    re.compile(p)
                except re.error as exc:
                    E(f"{where}: bad pattern {p!r}: {exc}")
            if rule == "text":
                if not b.get("note"):
                    E(f"{where}: a text block needs a note")
                continue
            entries = [e for e in b.get("courses", []) if isinstance(e, list)]
            if rule == "all":
                got = sum(entry_min_units(e) for e in entries)
                if got and abs(got - b["units"]) > 0.01:
                    W(f"{where}: entries add up to {got:g} units (cheapest options), block says {b['units']:g}")
            elif rule == "choose":
                n = b.get("count")
                if not isinstance(n, int) or n < 1:
                    E(f"{where}: choose needs a positive integer count")
                elif n > len(entries):
                    E(f"{where}: count {n} > {len(entries)} entries")
            elif rule == "units":
                pool = block_pool(b, units)
                have = sum(u(c) or 0 for c in pool)
                if not pool:
                    E(f"{where}: empty pool")
                elif have < b["units"]:
                    W(f"{where}: pool has only {have:g} units for {b['units']:g} needed")
                for lim in b.get("limits", []):
                    if not any(k in lim for k in ("min_units", "max_units", "min_count", "max_count")):
                        E(f"{where}: limit {lim.get('label')!r} needs min/max units or count")
                    codes_ok(f"{where} limit {lim.get('label')}", lim.get("courses", []))
        vt = v.get("total_units")
        if not isinstance(vt, (int, float)):
            E(f"{where_v}: total_units must be a number")
        elif abs(total - vt) > 0.01:
            W(f"{where_v}: blocks add up to {total:g} units, total_units is {vt:g}")
        ids |= {(vid, b) for b in block_ids}

    for sp in s.get("specializations", []):
        entries_ok(f"specialization {sp.get('id')}", sp.get("courses", []))
        if not any(k in sp for k in ("min_count", "min_units")):
            E(f"specialization {sp.get('id')}: needs min_count or min_units")

    pattern = s.get("pattern", {})
    if not isinstance(pattern, dict):
        E("pattern must be an object keyed by variant id")
        pattern = {}
    for vid, terms in pattern.items():
        if vid not in variant_ids:
            E(f"pattern: unknown variant {vid!r}")
        for t in terms:
            if not TERM.match(t.get("term", "")):
                E(f"pattern {vid}: bad term {t.get('term')!r}")
            for it in t.get("items", []):
                if (vid, it.get("block")) not in ids:
                    E(f"pattern {vid} {t.get('term')}: unknown block {it.get('block')!r}")
                if "courses" in it:
                    entries_ok(f"pattern {vid} {t.get('term')}", it["courses"])
                elif not any(k in it for k in ("count", "units")):
                    E(f"pattern {vid} {t.get('term')}: item needs courses or count/units")
    return errors, warn

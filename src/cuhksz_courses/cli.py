"""Command line entry point: `cuhksz-courses <command>`."""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import sys
from pathlib import Path

from cuhksz_courses.scheme import check_against_pdf, load_scheme

# The project folder; COURSES_ROOT overrides it when the package is installed (Docker image).
ROOT = pathlib.Path(os.environ.get("COURSES_ROOT") or pathlib.Path(__file__).resolve().parents[2])


def cmd_check_scheme(args) -> int:
    scheme = load_scheme(args.scheme)
    problems = check_against_pdf(scheme, args.pdf)
    for p in problems:
        print(p)
    print("scheme.json matches the PDF course list." if not problems else f"{len(problems)} problem(s).")
    return 1 if problems else 0


def cmd_ingest_bb(args) -> int:
    import json

    from cuhksz_courses.ingest_bb import ingest

    result = ingest(args.catalog)
    out = args.catalog.with_name("offerings.json")
    out.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    never = sorted(c for c, o in result.items() if not o["runs"])
    print(f"{len(result)} courses, {len(result) - len(never)} with Blackboard offerings -> {out}")
    print(f"Never offered on Blackboard yet ({len(never)}): {' '.join(never)}")
    return 0


USER_AGENT = "cuhksz-course-explorer/0.1 (personal study planner)"


def scheme_codes(scheme: dict) -> list[str]:
    return [c for c, v in scheme["courses"].items() if "core" not in v and not v.get("slot")]


def cmd_libguides(args) -> int:
    import json

    from cuhksz_courses.fetch import Fetcher
    from cuhksz_courses.libguides import collect

    fetcher = Fetcher(ROOT / "data" / "cache", USER_AGENT, delay=10.0)  # robots.txt Crawl-delay: 10
    result = collect(fetcher, scheme_codes(load_scheme(args.scheme)))
    # The library's own wording stays local (git-ignored cache); the tracked file keeps links and titles.
    texts = {code: [g.pop("description") for g in e["guides"] if g.get("description")] for code, e in result.items()}
    (ROOT / "data" / "cache").mkdir(parents=True, exist_ok=True)
    (ROOT / "data" / "cache" / "libguides_text.json").write_text(json.dumps(texts, ensure_ascii=False, indent=1), encoding="utf-8")
    out = ROOT / "data" / "libguides.json"
    out.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(result)} courses with a library guide -> {out} (descriptions in data/cache/, not committed)")
    return 0


def cmd_receive(args) -> int:
    from cuhksz_courses.receive import serve

    serve(ROOT, args.port, token=args.token)
    return 0


def cmd_ingest_materials(args) -> int:
    from cuhksz_courses.ingest_materials import courses_with_material, ingest_course, write_course

    codes = args.codes or courses_with_material(ROOT)
    for code in codes:
        records = ingest_course(ROOT, code)
        out = write_course(ROOT, code, records)
        print(f"{code}: {len(records)} sources, {sum(r['chars'] for r in records):,} chars -> {out.relative_to(ROOT)}")
    return 0


def cmd_web(args) -> int:
    from cuhksz_courses.web.server import run

    return run(ROOT, host=args.host, port=args.port)


def cmd_build(args) -> int:
    from cuhksz_courses.export import write

    out = write(ROOT)
    print(f"Wrote {out.relative_to(ROOT)} ({out.stat().st_size:,} bytes)")
    return 0


def cmd_profiles(args) -> int:
    from cuhksz_courses.profiles_seed import seed

    if args.action == "seed":
        written, kept = seed(ROOT)
        print(f"Wrote {written} profiles, kept {kept} reviewed ones")
        return 0
    rows = []
    for code in scheme_codes(load_scheme(ROOT / "data" / "scheme.json")):
        path = ROOT / "data" / "profiles" / f"{code}.json"
        if not path.exists():
            rows.append((code, "missing"))
            continue
        p = json.loads(path.read_text(encoding="utf-8"))
        rows.append((code, f"{p.get('confidence', '?'):6} {'reviewed' if p.get('reviewed') else 'unreviewed'}"))
    for code, state in rows:
        print(f"{code:9} {state}")
    print(f"{sum(s != 'missing' for _, s in rows)}/{len(rows)} profiles present")
    return 0


def cmd_correlate(args) -> int:
    from cuhksz_courses.correlate import compute

    print(f"Wrote {len(compute(ROOT))} similarity edges to data/edges.json")
    return 0


def cmd_vault(args) -> int:
    from cuhksz_courses.export import build
    from cuhksz_courses.vault import build_vault

    n = build_vault(build(ROOT), args.out)
    print(f"Wrote {n} course notes to {args.out}")
    return 0


def cmd_serve(args) -> int:
    """Local use: the website on 127.0.0.1 with the login turned off."""
    import webbrowser

    from cuhksz_courses.web.server import run

    if not (ROOT / "app" / "data.json").exists():
        cmd_build(args)
    os.environ["COURSES_AUTH"] = "off"
    if args.open:
        webbrowser.open(f"http://127.0.0.1:{args.port}/")
    return run(ROOT, host="127.0.0.1", port=args.port)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="cuhksz-courses", description=__doc__)
    parser.add_argument("--scheme", type=pathlib.Path, default=ROOT / "data" / "scheme.json")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("check-scheme", help="compare data/scheme.json with the study-scheme PDF")
    p.add_argument("pdf", type=pathlib.Path)
    p.set_defaults(func=cmd_check_scheme)

    p = sub.add_parser("ingest-bb", help="summarise the Blackboard catalogue dump into offering history")
    p.add_argument("catalog", type=pathlib.Path, nargs="?", default=ROOT / "data" / "bb" / "catalog.json")
    p.set_defaults(func=cmd_ingest_bb)

    p = sub.add_parser("libguides", help="fetch course descriptions and books from the library's course guides")
    p.set_defaults(func=cmd_libguides)

    p = sub.add_parser("ingest-materials", help="extract text from materials/<CODE> and Blackboard pages into data/text")
    p.add_argument("codes", nargs="*")
    p.set_defaults(func=cmd_ingest_materials)

    p = sub.add_parser("build", help="merge all sources into app/data.json")
    p.set_defaults(func=cmd_build)

    p = sub.add_parser("profiles", help="seed or list course profiles")
    p.add_argument("action", choices=["seed", "status"])
    p.set_defaults(func=cmd_profiles)

    p = sub.add_parser("correlate", help="compute similarity edges")
    p.set_defaults(func=cmd_correlate)

    p = sub.add_parser("vault", help="generate the Obsidian vault")
    p.add_argument("--out", type=pathlib.Path, default=ROOT / "vault")
    p.set_defaults(func=cmd_vault)

    p = sub.add_parser("serve", help="serve the web app on 127.0.0.1")
    p.add_argument("--port", type=int, default=8000)
    p.add_argument("--open", action="store_true", help="open the browser")
    p.set_defaults(func=cmd_serve)

    p = sub.add_parser("web", help="run the website (login gate + catalogue API + app)")
    p.add_argument("--host", default="127.0.0.1", help="0.0.0.0 to serve publicly (needs COURSES_SECRET)")
    p.add_argument("--port", type=int, default=int(os.environ.get("PORT", "8000")))
    p.set_defaults(func=cmd_web)

    p = sub.add_parser("receive", help="accept files POSTed by collector scripts in the Blackboard tab")
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--token", help="fixed token (default: random, printed at start)")
    p.set_defaults(func=cmd_receive)

    p = sub.add_parser("sis", help="crawl the SIS course catalogue (on VPN), then parse it offline")
    sis_sub = p.add_subparsers(dest="sis_command", required=True)
    c = sis_sub.add_parser("crawl", help="open a browser, log in, save every course detail + outline page")
    c.add_argument("--subjects", help="only these subject codes, e.g. AIE,MAT,CSC (default: all)")
    c.add_argument("--letters", help="only subjects starting with these letters, e.g. ACM (default: A-Z, 0-9)")
    c.add_argument("--ug-only", action="store_true", help="skip postgraduate courses (numbers 5xxx and up)")
    c.add_argument("--limit", type=int, help="stop after this many new courses (for a test run)")
    c.add_argument("--delay", type=float, default=0.5, help="pause after each page, seconds")
    c.set_defaults(func=cmd_sis_crawl)
    c = sis_sub.add_parser("parse", help="saved pages -> data/sis/catalog.json")
    c.add_argument("--out", help="output JSON path (default: data/sis/catalog.json)")
    c.set_defaults(func=cmd_sis_parse)
    c = sis_sub.add_parser("classes", help="SIS Class Search: sections, times, rooms per term (record / crawl / parse)")
    cls = c.add_subparsers(dest="classes_command", required=True)
    r = cls.add_parser("record", help="save every page while you click through one search by hand (on VPN)")
    r.set_defaults(func=cmd_classes_record)
    r = cls.add_parser("crawl", help="search every subject of a term and save the result pages (on VPN)")
    r.add_argument("--terms", help='terms to crawl, comma separated full labels or codes, e.g. "2026-27 Term 2" (see --list)')
    r.add_argument("--subjects", help="only these subjects, e.g. AIE,CSC (default: all)")
    r.add_argument("--by-career", action="store_true", help="no longer needed: careers are used automatically when SIS wants it")
    r.add_argument("--list", action="store_true", help="only print the terms SIS offers")
    r.add_argument("--limit", type=int, help="only the first N subjects (test run)")
    r.set_defaults(func=cmd_classes_crawl)
    r = cls.add_parser("parse", help="saved result pages -> classes.json in the newest SIS snapshot")
    r.set_defaults(func=cmd_classes_parse)
    c = sis_sub.add_parser("reqs", help="enrollment requirements -> requirements.json (prereq/coreq/exclusion)")
    c.add_argument("--dir", help="snapshot folder (default: newest data/sis/YYYY-MM-DD/)")
    c.set_defaults(func=cmd_sis_reqs)

    p = sub.add_parser("bundle", help="build a self-contained deploy folder (Dockerfile + only the data the website needs)")
    p.add_argument("--out", default=str(ROOT / "deploy"), help="target folder (default: deploy/, git-ignored)")
    p.set_defaults(func=cmd_bundle)

    p = sub.add_parser("schemes", help="generic study schemes in data/schemes/ (docs/scheme-format.md)")
    sch = p.add_subparsers(dest="schemes_command", required=True)
    c = sch.add_parser("check", help="validate scheme files against the format and the SIS catalogue")
    c.add_argument("ids", nargs="*", help="scheme ids (default: all)")
    c.add_argument("-q", "--quiet", action="store_true", help="errors only")
    c.set_defaults(func=cmd_schemes_check)
    c = sch.add_parser("fetch", help="download the registry PDFs the scheme files were converted from (to raw/schemes/)")
    c.add_argument("ids", nargs="*", help="scheme ids (default: all)")
    c.add_argument("--list", action="store_true", help="only list the PDFs")
    c.set_defaults(func=cmd_schemes_fetch)

    args = parser.parse_args(argv)
    return args.func(args)


def cmd_bundle(args) -> int:
    from cuhksz_courses.bundle import build

    out = build(ROOT, Path(args.out))
    print(f"deploy bundle -> {out}")
    print("It contains SIS data: push it only to a PRIVATE repository or registry. See DEPLOY.md inside.")
    return 0


def cmd_schemes_fetch(args) -> int:
    from cuhksz_courses.fetch import Fetcher
    from cuhksz_courses.registry import download, scheme_sources

    if args.list:
        for s in scheme_sources(ROOT):
            if not args.ids or s["id"] in args.ids:
                print(f"{s['id']:<14} {s['url']}")
        return 0
    fetcher = Fetcher(ROOT / "data" / "cache", USER_AGENT, delay=3.0, legacy_tls_hosts=("https://registry.cuhk.edu.cn",))  # old TLS ciphers
    stats = download(fetcher, ROOT, ids=args.ids or None)
    print(f"PDFs in raw/schemes/: {stats['ok']} downloaded, {stats['skipped']} already there, {stats['failed']} failed")
    return 1 if stats["failed"] else 0


def cmd_schemes_check(args) -> int:
    from cuhksz_courses.schemes import check, scheme_dir, sis_units
    from cuhksz_courses.sis_reqs import by_code, latest_dir

    catalog = by_code(json.loads((latest_dir(ROOT) / "catalog.json").read_text(encoding="utf-8")))
    units = {code: sis_units(c.get("units")) for code, c in catalog.items()}
    files = [scheme_dir(ROOT) / f"{i}.json" for i in args.ids] if args.ids else sorted(scheme_dir(ROOT).glob("*.json"))
    bad = 0
    for f in files:
        try:
            s = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            print(f"{f.stem}: cannot read: {exc}")
            bad += 1
            continue
        errors, warnings = check(s, units)
        bad += bool(errors)
        print(f"{f.stem}: {len(errors)} error(s), {len(warnings)} warning(s), {len(s.get('variants', []))} variant(s)")
        for e in errors:
            print("  ERROR", e)
        for w in [] if args.quiet else warnings:
            print("  warn ", w)
    return 1 if bad else 0


def cmd_sis_crawl(args) -> int:
    from cuhksz_courses.sis import LETTERS, crawl

    only = {s.strip().upper() for s in args.subjects.split(",")} if args.subjects else None
    letters = args.letters.upper() if args.letters else LETTERS
    if only and not args.letters:
        letters = "".join(sorted({s[0] for s in only}, key=LETTERS.index))
    return crawl(letters=letters, only=only, ug_only=args.ug_only, limit=args.limit, delay=args.delay)


def cmd_sis_parse(args) -> int:
    from cuhksz_courses.sis import parse_all

    summary = parse_all(out=Path(args.out)) if args.out else parse_all()
    print(f"{summary['courses']} courses ({summary['with_outline']} with outline) "
          f"in {summary['subjects']} subjects -> {summary['out']}")
    for problem in summary["problems"][:20]:
        print("  !", problem)
    return 1 if summary["problems"] else 0


def cmd_classes_record(args) -> int:
    from cuhksz_courses.sis_classes import record

    return record()


def cmd_classes_crawl(args) -> int:
    from cuhksz_courses.sis_classes import crawl

    split = lambda v: [x.strip() for x in v.split(",") if x.strip()] if v else None  # noqa: E731
    subjects = {x.upper() for x in split(args.subjects)} if args.subjects else None
    return crawl(terms=split(args.terms), subjects=subjects, by_career=args.by_career, list_only=args.list, limit=args.limit)


def cmd_classes_parse(args) -> int:
    from cuhksz_courses.sis_classes import parse_all

    summary = parse_all()
    for key, t in summary["terms"].items():
        print(f"{t['label']}: {t['courses']} courses, {t['sections']} sections")
    print(f"-> {summary['out']}")
    return 0 if summary["terms"] else 1


def cmd_sis_reqs(args) -> int:
    from cuhksz_courses.scheme import load_scheme
    from cuhksz_courses.sis_reqs import latest_dir, write_requirements

    out, reqs = write_requirements(Path(args.dir) if args.dir else latest_dir(ROOT))
    scheme = load_scheme(ROOT / "data" / "scheme.json")
    codes = [c for c, v in scheme["courses"].items() if not v.get("slot")]
    flagged = [c for c, r in reqs.items() if r["check"]]
    print(f"{len(reqs)} courses, {sum(1 for r in reqs.values() if r['prereq'])} with prerequisites, "
          f"{len(flagged)} flagged for review -> {out}")
    missing = [c for c in codes if c not in reqs]
    print(f"scheme: {len(codes) - len(missing)}/{len(codes)} courses in SIS; missing: {' '.join(missing) or 'none'}")
    for c in codes:
        if c in reqs and reqs[c]["check"]:
            print(f"  ! {c}: {'; '.join(reqs[c]['check'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

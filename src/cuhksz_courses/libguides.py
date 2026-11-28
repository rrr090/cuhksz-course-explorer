"""Course descriptions and recommended books from the CUHK-SZ library's course guides.

cuhk-shenzhen.libguides.com is public. Each course guide has a "Course
Description" box and a "Recommended Books" box (title, library permalink,
ISBN from the cover image). Guides are listed per subject by
sb_process.php?action=540&subject_id=<id>, which returns JSON with HTML.
"""
from __future__ import annotations

import json
import re

from bs4 import BeautifulSoup

from cuhksz_courses.fetch import Fetcher

BASE = "https://cuhk-shenzhen.libguides.com"
SUBJECTS = {
    173297: "SDS", 173296: "SSE", 174308: "SSE: CS & ECE", 174322: "SSE: Mathematics", 174324: "SSE: Chemistry",
    174321: "SSE: Materials", 174320: "SSE: Energy", 174323: "SSE: Financial Mathematics", 173295: "SME",
    153344: "Management & Economics", 153321: "Science & Engineering", 153316: "S&E: Computer Science",
    153322: "S&E: Chemistry & Materials", 153325: "S&E: Mathematics & Statistics", 153334: "S&E: Engineering",
    153337: "S&E: Physics", 171402: "S&E: Data Science", 173287: "HSS: Computational Social Science",
    173289: "HSS: General Education", 173293: "HSS: Physical Education",
}
GUIDE_LINK = re.compile(r"c\.php\?g=(\d+)")
ISBN = re.compile(r"isbn=(\d{13}|\d{9}[\dX])", re.I)


def parse_guide_list(payload: str) -> dict[str, str]:
    """{guide id: title} for guides whose title contains a course code."""
    try:
        data = json.loads(payload)
        html = data.get("data", {}).get("guides", "") if isinstance(data, dict) else ""
    except json.JSONDecodeError:
        html = payload
    guides = {}
    for a in BeautifulSoup(html, "html.parser").find_all("a", href=True):
        m = GUIDE_LINK.search(a["href"])
        title = " ".join(a.get_text(" ", strip=True).split())
        if m and re.search(r"[A-Z]{3}\d{4}", title):
            guides[m.group(1)] = title
    return guides


def match_codes(guides: dict[str, str], codes: list[str]) -> dict[str, list[str]]:
    """{course code: [guide ids]}. Whole-code match, so STA2002 does not match STA2002H."""
    out: dict[str, list[str]] = {}
    for gid, title in guides.items():
        for code in codes:
            if re.search(rf"(?<![A-Z0-9]){code}(?![A-Z0-9])", title):
                out.setdefault(code, []).append(gid)
    return out


def _box(soup: BeautifulSoup, name: str):
    for box in soup.select(".s-lib-box"):
        title = box.select_one(".s-lib-box-title")
        if title and title.get_text(" ", strip=True).lower().startswith(name.lower()):
            return box.select_one(".s-lib-box-content") or box
    return None


def parse_guide(html: str) -> dict:
    soup = BeautifulSoup(html, "html.parser")
    heading = soup.select_one("#s-lib-public-header-title, h1")
    desc_box = _box(soup, "Course Description")
    description = desc_box.get_text("\n", strip=True) if desc_box else ""
    books = []
    books_box = _box(soup, "Recommended Books")
    if books_box:
        for cap in books_box.select(".s-lib-cpane-caption"):
            link = cap.select_one("h3 a")
            if not link:
                continue
            img = cap.find_previous_sibling("img") or cap.parent.find("img")
            isbn = ISBN.search(img.get("src", "")) if img else None
            blurb = " ".join(p.get_text(" ", strip=True) for p in cap.find_all("p", recursive=False)).strip()
            books.append({
                "title": " ".join(link.get_text(" ", strip=True).split()),
                "library_url": link.get("href"),
                "isbn": isbn.group(1) if isbn else None,
                "blurb": blurb[:600],
            })
        if not books:  # other LibGuides book widgets
            for t in books_box.select(".s-lg-book-title"):
                books.append({"title": " ".join(t.get_text(" ", strip=True).split()), "library_url": None, "isbn": None, "blurb": ""})
    return {"guide_title": heading.get_text(" ", strip=True) if heading else "", "description": description, "books": books}


def collect(fetcher: Fetcher, codes: list[str], log=print) -> dict[str, dict]:
    guides: dict[str, str] = {}
    for sid, name in SUBJECTS.items():
        url = f"{BASE}/sb_process.php?action=540&subject_id={sid}"
        if not fetcher.allowed(url):
            log(f"  robots.txt disallows {name}; skipped")
            continue
        page = fetcher.get(url)
        found = parse_guide_list(page.html) if page.status == 200 else {}
        guides.update(found)
        log(f"  {name}: {len(found)} course guides")
    matched = match_codes(guides, codes)
    result = {}
    for code, gids in sorted(matched.items()):
        entries = []
        for gid in gids:
            url = f"{BASE}/c.php?g={gid}"
            page = fetcher.get(url)
            if page.status != 200:
                continue
            entry = parse_guide(page.html)
            entry.update({"guide_id": gid, "url": url, "listed_title": guides[gid]})
            entries.append(entry)
        result[code] = {"guides": entries}
        log(f"  {code}: {len(entries)} guide(s), {sum(len(e['books']) for e in entries)} book(s)")
    return result

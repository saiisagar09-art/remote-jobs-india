#!/usr/bin/env python3
"""Check the company tables in README.md.

Runs on every pull request. Prints one clear message per problem so a
first-time contributor can see exactly which line to fix.
Uses only the Python standard library.
"""

import os
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

README = Path(__file__).resolve().parent.parent / "README.md"

HEADER = "| Company | Hires for | Type | Freshers | Apply |"
SEPARATOR = "|---|---|---|---|---|"
TYPES = {"Full-time", "Part-time", "Contract", "Freelance", "Gig"}
FRESHERS = {"Yes", "No", "Not stated"}
BANNED_DOMAINS = {
    "linkedin.com", "naukri.com", "indeed.com", "indeed.co.in", "glassdoor.com",
    "glassdoor.co.in", "internshala.com", "monster.com", "foundit.in",
    "shine.com", "apna.co", "bit.ly", "tinyurl.com", "t.co", "lnkd.in",
}
APPLY_RE = re.compile(r"^\[Apply\]\((https://[^\s)]+)\)$")


def domain_is_banned(host: str) -> bool:
    host = host.lower()
    return any(host == d or host.endswith("." + d) for d in BANNED_DOMAINS)


def check(text: str) -> list[str]:
    errors: list[str] = []
    lines = text.splitlines()

    try:
        start = next(i for i, l in enumerate(lines) if l.strip() == "<!-- list:start -->")
        end = next(i for i, l in enumerate(lines) if l.strip() == "<!-- list:end -->")
    except StopIteration:
        return ["README.md must keep the `<!-- list:start -->` and `<!-- list:end -->` lines."]
    if end < start:
        return ["`<!-- list:end -->` must come after `<!-- list:start -->`."]

    seen: dict[str, int] = {}
    section = None
    previous_name = None
    rows_in_section = 0

    def close_section():
        if section is not None and rows_in_section == 0:
            errors.append(f"Section '{section}' has no companies.")

    for i in range(start + 1, end):
        n = i + 1  # 1-based line number for messages
        line = lines[i].rstrip()

        if line.startswith("### "):
            close_section()
            section = line[4:].strip()
            previous_name = None
            rows_in_section = 0
            continue
        if not line.strip():
            continue
        if not line.startswith("|"):
            errors.append(f"Line {n}: only section headings (###) and table rows are allowed inside the list.")
            continue
        if section is None:
            errors.append(f"Line {n}: table row appears before any ### section heading.")
            continue
        if line == HEADER or line == SEPARATOR:
            continue

        if not line.endswith("|"):
            errors.append(f"Line {n}: a table row must start and end with `|`.")
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) != 5:
            errors.append(f"Line {n}: expected 5 columns (Company | Hires for | Type | Freshers | Apply), found {len(cells)}.")
            continue
        name, roles, kind, freshers, apply = cells
        rows_in_section += 1

        if not name:
            errors.append(f"Line {n}: company name is empty.")
        if not roles:
            errors.append(f"Line {n}: 'Hires for' is empty.")

        kinds = [k.strip() for k in kind.split("/")]
        bad = [k for k in kinds if k not in TYPES]
        if bad or not kind:
            errors.append(f"Line {n}: Type '{kind}' is not valid. Use {', '.join(sorted(TYPES))}, joined with ' / ' if more than one.")

        if freshers not in FRESHERS:
            errors.append(f"Line {n}: Freshers must be one of: Yes, No, Not stated (found '{freshers}').")

        m = APPLY_RE.match(apply)
        if not m:
            errors.append(f"Line {n}: Apply must look like [Apply](https://company.com/careers).")
        else:
            url = urlparse(m.group(1))
            if not url.netloc:
                errors.append(f"Line {n}: the Apply link has no website address.")
            elif domain_is_banned(url.netloc):
                errors.append(f"Line {n}: {url.netloc} is not allowed. Link to the company's own careers page.")
            if "utm_" in url.query:
                errors.append(f"Line {n}: remove tracking parameters (utm_...) from the link.")

        key = name.casefold()
        if key in seen:
            errors.append(f"Line {n}: '{name}' is already listed on line {seen[key]}.")
        else:
            seen[key] = n

        if previous_name is not None and key < previous_name.casefold():
            errors.append(f"Line {n}: '{name}' should come before '{previous_name}' (keep each section alphabetical).")
        previous_name = name

    close_section()
    return errors


def count_companies(text: str) -> int:
    block = text.split("<!-- list:start -->", 1)[1].split("<!-- list:end -->", 1)[0]
    return sum(1 for l in block.splitlines()
               if l.startswith("|") and l.rstrip() not in (HEADER, SEPARATOR))


def main() -> int:
    text = README.read_text(encoding="utf-8")
    errors = check(text)
    if errors:
        print(f"Found {len(errors)} problem(s) in README.md:\n")
        for e in errors:
            print(f"  ✗ {e}")
            m = re.match(r"Line (\d+): (.*)", e)
            if os.environ.get("GITHUB_ACTIONS") and m:
                # Shows the message right next to the line in the pull request.
                print(f"::error file=README.md,line={m.group(1)}::{m.group(2)}")
        print("\nSee CONTRIBUTING.md for the exact format.")
        return 1
    print(f"README.md looks good: {count_companies(text)} companies checked.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

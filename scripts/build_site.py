#!/usr/bin/env python3
"""Build the static site into _site/ from repository sources, then check it.

    python3 scripts/build_site.py               # build and check
    python3 scripts/build_site.py --check-only  # check an existing _site/

Standard library only. Content that could drift is read from its source: the
board is a golden file, the install line comes from README.md and the version
from the package. The check refuses unresolved placeholders, missing local
links and any third-party resource load.
"""

from __future__ import annotations

import html
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE, OUT = ROOT / "site", ROOT / "_site"
COPY = ["README.md", "LICENSE", "docs/INSTALL.md", "docs/VALIDATION.md", "docs/PLACEMENT.md",
        "skills/smart-status/SKILL.md", "tests/golden/full_example_signals.txt"]
ASSETS = {"theme/style.css": "family.css", "style.css": "style.css", "site.js": "site.js",
          "assets/favicon.svg": "favicon.svg", "theme/LICENSE": "THEME-LICENSE"}


def version() -> str:
    text = (ROOT / "src" / "amplifier_capability_smart_status" / "core.py").read_text(encoding="utf-8")
    m = re.search(r'^VERSION = "([^"]+)"', text, re.M)
    if not m:
        raise SystemExit("build_site: VERSION not found in core.py")
    return m.group(1)


def install_line() -> str:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    m = re.search(r"```sh\n(git [^\n]*capability\.py install)\n```", readme)
    if not m:
        raise SystemExit("build_site: no one-line install found in README.md")
    return m.group(1)


def build() -> None:
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "assets").mkdir(parents=True)
    board = (ROOT / "tests" / "golden" / "full_example_signals.txt").read_text(encoding="utf-8")
    page = (SITE / "template.html").read_text(encoding="utf-8")
    for key, value in {"VERSION": version(), "INSTALL": install_line(), "BOARD": board}.items():
        page = page.replace(f"@@{key}@@", html.escape(value, quote=False))
    (OUT / "index.html").write_text(page, encoding="utf-8")
    for src, dst in ASSETS.items():
        shutil.copyfile(SITE / src, OUT / "assets" / dst)
    for rel in COPY:
        (OUT / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / rel, OUT / rel)
    (OUT / ".nojekyll").write_text("")
    print(f"built {OUT}")


def check() -> int:
    page = (OUT / "index.html").read_text(encoding="utf-8")
    problems = []
    if "@@" in page:
        problems.append("unresolved @@placeholder@@")
    for attr, url in re.findall(r'\b(href|src)="([^"]+)"', page):
        if url.startswith("#"):
            if f'id="{url[1:]}"' not in page:
                problems.append(f"missing anchor {url}")
        elif url.startswith("https://github.com/michaeljabbour/amplifier-capability-smart-status") and attr == "href":
            continue
        elif url.startswith(("http:", "https:", "//")):
            problems.append(f"third-party {attr}: {url}")
        elif not (OUT / url.split("#")[0]).exists():
            problems.append(f"missing file {url}")
    if "WARP PORT OVERALL" not in page:
        problems.append("board missing")
    for p in problems:
        print(f"FAIL  {p}")
    print("site check: " + ("ok" if not problems else f"{len(problems)} problem(s)"))
    return 1 if problems else 0


if __name__ == "__main__":
    if "--check-only" not in sys.argv:
        build()
    sys.exit(check())

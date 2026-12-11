#!/usr/bin/env python3
"""Regenerate the auto-maintained coverage block in README.md.

Reads sive-posts.json (already refreshed by the daily pull) and rewrites the
text between <!-- COVERAGE:START --> and <!-- COVERAGE:END --> with the
current total, UTC date range, last-updated date (Asia/Shanghai), and a
per-month table linking to posts/YYYY-MM.md. Static notes below the block
are left untouched. Fails loudly if the markers are missing, so a broken
README surfaces as a failed update instead of a silent stale one.

Usage: update_readme.py [repo_dir]   (default: this repo)
"""
import json
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

START = "<!-- COVERAGE:START -->"
END = "<!-- COVERAGE:END -->"


def main() -> int:
    repo = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent
    readme = repo / "README.md"
    posts = json.loads((repo / "sive-posts.json").read_text(encoding="utf-8"))

    dates = []
    months: Counter = Counter()
    for p in posts:
        dt = datetime.strptime(p["created_at"], "%a %b %d %H:%M:%S %z %Y")
        dates.append(dt)
        months[dt.strftime("%Y-%m")] += 1

    total = len(posts)
    first, last = min(dates), max(dates)
    today = datetime.now(ZoneInfo("Asia/Shanghai")).strftime("%Y-%m-%d")
    lines = [
        f"{total} posts, {first.strftime('%Y-%m-%d')} → {last.strftime('%Y-%m-%d')} (UTC). Last updated {today}.",
        "",
        "| Month | Posts |",
        "|-------|------:|",
    ]
    for ym in sorted(months):
        lines.append(f"| [{ym}](posts/{ym}.md) | {months[ym]} |")
    lines.append(f"| **Total** | **{total}** |")

    text = readme.read_text(encoding="utf-8")
    if START not in text or END not in text:
        raise RuntimeError("README.md is missing the COVERAGE markers")
    before, rest = text.split(START, 1)
    _, after = rest.split(END, 1)
    block = "\n" + "\n".join(lines) + "\n"
    readme.write_text(before + START + block + END + after, encoding="utf-8")
    print(f"README coverage updated: {total} posts, {len(months)} months, last updated {today}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

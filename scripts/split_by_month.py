#!/usr/bin/env python3
"""Split sive-posts.md into one file per month under posts/YYYY-MM.md.

Source of truth is the rendered sive-posts.md (same section format, newest
first), so the monthly files keep the exact rendering. Sections are split on
`## <Twitter date>` headers, sorted newest-first, grouped by UTC month
(the file's own timestamps are UTC), and written as posts/YYYY-MM.md with a
month header. Stale month files are removed. Intended to run after the daily
pull, from scripts/update.sh.

Usage: split_by_month.py [repo_dir]   (default: this repo)
"""
import re
import sys
from datetime import datetime
from pathlib import Path

DATE_RE = re.compile(r"^## (\w{3} \w{3} \d{2} \d{2}:\d{2}:\d{2} \+0000 \d{4})")
HEADER_RE = re.compile(r"(?m)^## (?=\w{3} \w{3} \d{2} \d{2}:\d{2}:\d{2} \+0000 \d{4})")

MONTH_NAMES = ["", "1月", "2月", "3月", "4月", "5月", "6月",
               "7月", "8月", "9月", "10月", "11月", "12月"]


def main() -> int:
    repo = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent
    src = repo / "sive-posts.md"
    outdir = repo / "posts"
    text = src.read_text(encoding="utf-8")

    parts = HEADER_RE.split(text)
    file_header = parts[0]
    sections = ["## " + p for p in parts[1:]]
    # file_header is "# Serenity ...\n\n共 202 条...\n\n"; sections carry the posts.
    parsed = []
    for sec in sections:
        m = DATE_RE.match(sec)
        if not m:
            raise RuntimeError(f"section without a parseable date header: {sec[:80]!r}")
        dt = datetime.strptime(m.group(1), "%a %b %d %H:%M:%S %z %Y")
        parsed.append((dt, sec.rstrip()))
    parsed.sort(key=lambda t: t[0], reverse=True)

    months: dict[str, list] = {}
    for dt, sec in parsed:
        months.setdefault(dt.strftime("%Y-%m"), []).append((dt, sec))

    outdir.mkdir(exist_ok=True)
    written = set()
    for ym in sorted(months):
        items = months[ym]
        year, month = ym.split("-")
        dates = [dt for dt, _ in items]
        header = (
            f"# Serenity (@aleabitoreddit) 关于 SIVE 的帖子 · {year}年{MONTH_NAMES[int(month)]}\n\n"
            f"共 {len(items)} 条（{min(dates).strftime('%Y-%m-%d')} – {max(dates).strftime('%Y-%m-%d')}，UTC），最新在前。\n"
        )
        body = "\n\n---\n\n".join(sec for _, sec in items)
        path = outdir / f"{ym}.md"
        path.write_text(header + "\n" + body + "\n", encoding="utf-8")
        written.add(path.name)
        print(f"{ym}: {len(items)} 条")
    # remove stale month files (e.g. after a re-filter moved a post)
    for old in outdir.glob("????-??.md"):
        if old.name not in written:
            old.unlink()
            print(f"removed stale {old.name}")
    print(f"total: {len(parsed)} 条，{len(written)} 个月")
    return 0


if __name__ == "__main__":
    sys.exit(main())

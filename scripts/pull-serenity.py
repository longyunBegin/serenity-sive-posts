#!/usr/bin/env python3
"""Pull @aleabitoreddit's full timeline via FxEmbed (count=10 pages; larger
counts 404 upstream) and filter posts mentioning SIVE/Sivers.

Writes:
  raw-timeline.json  - all pulled posts (deduplicated)
  sive-posts.json    - only SIVE-mentioning posts
  sive-posts.md      - the same, human-readable
"""
import json
import re
import subprocess
import sys
import time
import urllib.parse
from datetime import datetime

# Match SIVE as a token: $SIVE, SIVE, Sivers, SIVEF. Boundaries on BOTH sides
# exclude false positives like "abusive", "massive", "expensive", "defensive".
SIVE_RE = re.compile(r"(?i)\$?\bsive\b|\$?\bsivers\b|\$?\bsivef\b")

HANDLE = "aleabitoreddit"
BASE = f"https://api.fxtwitter.com/2/profile/{HANDLE}/statuses"
OUTDIR = "/home/hatch/workspace/serenity-sive-posts"
MAX_PAGES = 300
SLEEP = 1.0


def fetch_page(cursor=None):
    url = BASE + "?count=10&with_replies=1"
    if cursor:
        url += "&cursor=" + urllib.parse.quote(cursor, safe="")
    for attempt in range(6):
        p = subprocess.run(
            ["curl", "-s", "--max-time", "30", "-w", "\n%{http_code}", url],
            capture_output=True, timeout=45,
        )
        body, _, code = p.stdout.rpartition(b"\n")
        if code.strip() == b"200":
            return json.loads(body.decode("utf-8", "replace"))
        time.sleep(10 * (attempt + 1))
    raise RuntimeError(f"FxEmbed failed for {url[:80]}... last HTTP {code!r}")


def _ts(p):
    try:
        return datetime.strptime(p.get("created_at") or "", "%a %b %d %H:%M:%S %z %Y")
    except ValueError:
        return datetime.min.replace(tzinfo=None)


def _is_sive(p):
    text = (p.get("text") or "")
    q = p.get("quote") or {}
    if isinstance(q, dict):
        text += " " + (q.get("text") or "")
    return bool(SIVE_RE.search(text))


def write_outputs(posts):
    """Write sive-posts.json + sive-posts.md from a full timeline list."""
    sive = [p for p in posts if _is_sive(p)]
    with open(f"{OUTDIR}/sive-posts.json", "w") as f:
        json.dump(sive, f, ensure_ascii=False, indent=1)
    sive_sorted = sorted(sive, key=_ts, reverse=True)
    lines = [f"# Serenity (@aleabitoreddit) 关于 SIVE 的帖子", "",
             f"共 {len(sive_sorted)} 条（从拉取的 {len(posts)} 条时间线帖子中筛出），最新在前。", ""]
    for p in sive_sorted:
        author = (p.get("author") or {}).get("screen_name") or HANDLE
        reply_to = (p.get("replying_to") or {}).get("screen_name")
        kind = f"回复 @{reply_to}" if reply_to else "原创/转发"
        url = p.get("url") or f"https://x.com/{author}/status/{p.get('id')}"
        lines.append(f"## {p.get('created_at') or ''} · {kind}")
        lines.append(f"链接：{url}")
        lines.append(
            f"点赞 {p.get('likes')} · 转发 {p.get('reposts')} · 回复 {p.get('replies')} · 浏览 {p.get('views')}")
        lines.append("")
        q = p.get("quote") or {}
        if isinstance(q, dict) and (q.get("text") or "").strip():
            q_author = (q.get("author") or {}).get("screen_name") or "?"
            lines.append(f"引用 @{q_author}：{(q.get('text') or '').strip()}")
            lines.append("")
        lines.append((p.get("text") or "").strip())
        lines.append("")
        lines.append("---")
        lines.append("")
    with open(f"{OUTDIR}/sive-posts.md", "w") as f:
        f.write("\n".join(lines))
    return sive


def main():
    posts, seen, cursor, pages = [], set(), None, 0
    state_path = f"{OUTDIR}/pull-state.json"
    try:
        st = json.load(open(state_path))
        cursor = st.get("cursor")
        for s in st.get("posts", []):
            sid = str(s.get("id") or "")
            if sid and sid not in seen:
                seen.add(sid)
                posts.append(s)
        print(f"resumed: {len(posts)} posts, cursor={'set' if cursor else 'none'}", file=sys.stderr)
    except FileNotFoundError:
        pass
    while pages < MAX_PAGES:
        pages += 1
        try:
            d = fetch_page(cursor)
        except Exception as e:
            print(f"page {pages}: {e} -- stopping with {len(posts)} posts", file=sys.stderr)
            with open(state_path, "w") as f:
                json.dump({"cursor": cursor, "posts": posts}, f, ensure_ascii=False)
            break
        batch = d.get("results") or []
        if not batch:
            print(f"page {pages}: empty batch -- done", file=sys.stderr)
            break
        before = len(posts)
        for s in batch:
            sid = str(s.get("id") or "")
            if sid and sid not in seen:
                seen.add(sid)
                posts.append(s)
        new_cursor = ((d.get("cursor") or {}).get("bottom")) or None
        print(f"page {pages}: +{len(posts) - before} posts, total {len(posts)}", file=sys.stderr)
        if not new_cursor or new_cursor == cursor or len(posts) == before:
            print("cursor exhausted -- done", file=sys.stderr)
            cursor = None
            break
        cursor = new_cursor
        with open(state_path, "w") as f:
            json.dump({"cursor": cursor, "posts": posts}, f, ensure_ascii=False)
        time.sleep(SLEEP)

    with open(f"{OUTDIR}/raw-timeline.json", "w") as f:
        json.dump(posts, f, ensure_ascii=False, indent=1)

    sive = write_outputs(posts)

    print(f"TIMELINE_POSTS={len(posts)}")
    print(f"SIVE_POSTS={len(sive)}")
    if posts:
        dates = sorted((_ts(p) for p in posts if p.get("created_at")), reverse=False)
        print(f"RANGE={dates[0].date()} .. {dates[-1].date()}")
    print(f"PAGES={pages}")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--refilter":
        # Re-filter already-pulled raw-timeline.json without re-fetching.
        posts = json.load(open(f"{OUTDIR}/raw-timeline.json"))
        sive = write_outputs(posts)
        print(f"TIMELINE_POSTS={len(posts)}")
        print(f"SIVE_POSTS={len(sive)}")
        if posts:
            dates = sorted((_ts(p) for p in posts if p.get("created_at")))
            print(f"RANGE={dates[0].date()} .. {dates[-1].date()}")
    else:
        main()

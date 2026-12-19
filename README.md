# Serenity on SIVE — X Posts Archive

An unofficial, research-only archive of [@aleabitoreddit](https://x.com/aleabitoreddit) (Serenity)'s X (Twitter) posts about Sivers Semiconductors AB (STO:SIVE / $SIVE), updated daily.

Serenity is an independent semiconductor supply-chain researcher on X. Her SIVE posts trace the company's story through 2026: the CPO laser bottleneck thesis, capacity expansion, customer qualifications (Jabil, GlobalFoundries, Ayar, POET, O-Net, WT Microelectronics), the NASDAQ listing debate, and her public criticism of management communication.

## Contents

- `sive-posts.md` — all SIVE-related posts, newest first, with date, link, and engagement counts (likes / reposts / replies / views). The header states the current count and date range.
- `posts/` — the same posts split by month (`2026-03.md` … `2026-12.md`), newest first within each month. Regenerated on every update from `sive-posts.md` (`scripts/split_by_month.py`).
- `sive-posts.json` — the same posts as structured data.
- `data/raw-timeline.json` — the full pulled timeline (1,272 posts) the SIVE posts were filtered from.
- `scripts/pull-serenity.py` — the pull + filter script (FxEmbed API, 10 posts per page, cursor pagination, resumable).

## Coverage

<!-- COVERAGE:START -->
281 posts, 2026-03-18 → 2026-12-18 (UTC). Last updated 2026-12-19.

| Month | Posts |
|-------|------:|
| [2026-03](posts/2026-03.md) | 2 |
| [2026-04](posts/2026-04.md) | 4 |
| [2026-05](posts/2026-05.md) | 7 |
| [2026-06](posts/2026-06.md) | 2 |
| [2026-07](posts/2026-07.md) | 35 |
| [2026-08](posts/2026-08.md) | 101 |
| [2026-09](posts/2026-09.md) | 42 |
| [2026-10](posts/2026-10.md) | 28 |
| [2026-11](posts/2026-11.md) | 39 |
| [2026-12](posts/2026-12.md) | 21 |
| **Total** | **281** |
<!-- COVERAGE:END -->

The timeline API only reaches back to 2026-08-13; earlier posts were recovered individually via search cross-checks. One exception: the 2026-05-19 X Article "SIVE - The CPO Laser Chokepoint for Hyperscalers" — only its title and opening could be recovered; the full article body is not available through public mirrors.

## Attribution & disclaimer

All post text is © @aleabitoreddit. Each post links to its original on X — read and share from the original. This repo is an unofficial archive for research and reference, not affiliated with Serenity, Sivers Semiconductors, or X. Post text is reproduced verbatim with attribution; nothing here is investment advice.

Filtering: a post is included if it mentions $SIVE / SIVE / Sivers / SIVEF as a standalone token (regex with word boundaries — this excludes false positives like "abusive" or "massive"). Quote-tweet context is included where present.

## How it updates

Daily (Asia/Shanghai): the pull script resumes from the last cursor, fetches new posts, re-filters, commits, and pushes. See `scripts/update.sh`. Each run also regenerates the per-month files (`scripts/split_by_month.py`) and the coverage table in this README (`scripts/update_readme.py`, between the `COVERAGE` markers), so the README never goes stale. Pushes go through the GitHub Git Database API (`scripts/gh_push.py`, same pattern as the BotMemory sync), because git-protocol pushes are blocked in this environment.

## License

The scripts in this repo are MIT licensed (see LICENSE). Tweet content remains the property of its author, as noted above.

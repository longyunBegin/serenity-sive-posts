#!/bin/bash
# Daily update for serenity-sive-posts:
#   1. pull newest Serenity timeline posts (FxEmbed, cursor pagination)
#      and union them into the existing archive (never shrink it),
#   2. re-filter SIVE posts,
#   3. copy fresh outputs into this repo, commit, and push via the
#      GitHub Git Database API (scripts/gh_push.py).
# Intended to run from cron once a day (Asia/Shanghai).
set -euo pipefail

DATA="/home/hatch/workspace/serenity-sive-posts"
REPO="/home/hatch/workspace/serenity-sive-posts-repo"

python3 "$DATA/pull-serenity.py" 2>&1 | tail -5

cp "$DATA/sive-posts.md" "$DATA/sive-posts.json" "$REPO/"
cp "$DATA/raw-timeline.json" "$REPO/data/raw-timeline.json"

# regenerate the per-month files from the fresh sive-posts.md
python3 "$REPO/scripts/split_by_month.py" "$REPO"

# regenerate the README coverage table from the fresh sive-posts.json
python3 "$REPO/scripts/update_readme.py" "$REPO"

cd "$REPO"
# Guard: the archive must never shrink. A partial pull once deleted the
# earliest months (2026-12-12); abort instead of committing a smaller set.
python3 - <<'PY'
import json, subprocess, sys
old = json.loads(subprocess.check_output(["git", "show", "HEAD:sive-posts.json"]))
new = json.load(open("sive-posts.json"))
old_ids = {str(p.get("id")) for p in old}
new_ids = {str(p.get("id")) for p in new}
missing = old_ids - new_ids
if missing:
    print(f"ABORT: {len(missing)} previously archived SIVE posts missing "
          f"from new pull ({len(old)} -> {len(new)}); not committing")
    sys.exit(1)
print(f"guard ok: {len(old)} -> {len(new)} SIVE posts, none lost")
PY
git add -A
if git diff --cached --quiet; then
  echo "no changes"
  exit 0
fi
git commit -m "Daily update: Serenity SIVE posts through $(date +%Y-%m-%d)"
python3 scripts/gh_push.py "$REPO" main

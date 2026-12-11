#!/bin/bash
# Daily update for serenity-sive-posts:
#   1. resume the Serenity timeline pull (FxEmbed, cursor pagination),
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
git add -A
if git diff --cached --quiet; then
  echo "no changes"
  exit 0
fi
git commit -m "Daily update: Serenity SIVE posts through $(date +%Y-%m-%d)"
python3 scripts/gh_push.py "$REPO" main

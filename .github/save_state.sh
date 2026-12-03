#!/bin/bash
# Commit model/state to main (used mid-backfill so progress survives a crash).
cd "$(git rev-parse --show-toplevel)" || exit 0
git config user.name "j-stumpers-bot"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
git add model/state
if ! git diff --cached --quiet; then
  git commit -q -m "$1"
  for i in 1 2 3; do git pull -q --rebase origin main && git push -q origin HEAD:main && break; sleep 5; done
fi
exit 0

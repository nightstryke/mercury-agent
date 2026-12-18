#!/usr/bin/env bash
# Pull a NousResearch/hermes-agent update into Mercury.
#
# Model: branch `upstream-renamed` holds pure upstream + rename (no Mercury
# features). Each sync appends one commit to it, then merges it into main, so
# git's 3-way merge keeps our multi-user changes and only real conflicts surface.
#
# Usage: scripts/sync_upstream.sh [upstream-ref]   (default: upstream/main)
# First run: also bootstraps `upstream-renamed` from the import commit.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

REF="${1:-upstream/main}"
IMPORT=$(git log --reverse --grep="^Import .* upstream snapshot" --format=%H main | head -1)  # cb129807
RENAME=scripts/mercury_rename.py
[ -z "$(git status --porcelain)" ] || { echo "dirty tree"; exit 1; }
git remote get-url upstream >/dev/null 2>&1 || git remote add upstream https://github.com/NousResearch/hermes-agent.git
git fetch upstream
SHA=$(git rev-parse --short "$REF")
WT=$(mktemp -d)
trap 'git worktree remove --force "$WT" 2>/dev/null || true' EXIT

if ! git rev-parse --verify -q upstream-renamed >/dev/null; then
  echo "bootstrapping upstream-renamed from $IMPORT"
  git worktree add -q -b upstream-renamed "$WT" "$IMPORT"
  (cd "$WT" && python "$OLDPWD/$RENAME" --root . && git add -Af && git commit -qm "Rename upstream snapshot cb129807 to Mercury")
  git worktree remove --force "$WT"; WT=$(mktemp -d)
  git merge -s ours -m "Mark bootstrap as merged" upstream-renamed   # base for future merges
fi

# New upstream tree -> rename -> commit on upstream-renamed
git worktree add -q --detach "$WT" upstream-renamed
(
  cd "$WT"
  git rm -rq --cached . && git clean -fdxq
  git --git-dir="$OLDPWD/.git" archive "$REF" | tar -x
  python "$OLDPWD/$RENAME" --root .
  git add -Af && git commit -qm "Upstream sync: NousResearch/hermes-agent @ $SHA (renamed)" || { echo "no changes"; exit 0; }
  NEW=$(git rev-parse HEAD)
  git -C "$OLDPWD" branch -f upstream-renamed "$NEW"
)
git merge upstream-renamed -m "Merge upstream NousResearch/hermes-agent @ $SHA" || {
  echo "Conflicts: resolve, run scripts/check + tests/mercury_users, then commit."; exit 1; }
[ -n "${SKIP_CHECK:-}" ] || scripts/check || true

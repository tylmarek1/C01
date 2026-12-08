#!/usr/bin/env sh
# Regenerates docs/git-history.txt, the git history for a ZIP without .git.
# Run from the repository root before creating the final-submission tag:
#   sh docs/git-history.sh v4.2.6 > docs/git-history.txt
# The argument is the release whose lockfile hashes are recorded.
set -eu
release="${1:?usage: sh docs/git-history.sh <release-tag>}"

echo "# Git history export for a ZIP without .git (generated $(date -u +%Y-%m-%d), HEAD $(git rev-parse --short HEAD))"
echo "# HEAD is the commit this file was generated on; the final-submission tag points to a later commit, the merge on main that adds this file."
echo
echo "## Tags (name, tag object -> commit, subject)"
git tag -l --sort=creatordate \
  --format='%(refname:short)  %(objectname:short) -> %(*objectname:short)  %(contents:subject)' \
  | grep -v '^final-submission '
echo
echo "## Lockfile sha256 (as stored in git, release $release)"
for f in backend/uv.lock frontend/package-lock.json; do
  printf '%s  %s\n' "$(git show "$release:$f" | sha256sum | cut -d' ' -f1)" "$f"
done
echo
echo "## main, first-parent (merges = pull requests)"
git log --first-parent --format='%h %ad %an  %s' --date=short HEAD

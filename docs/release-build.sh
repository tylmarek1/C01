#!/usr/bin/env sh
# Builds the release artifacts from a commit exactly as stored in git (LF line
# endings, no working-copy changes) and prints their sha256. Used for the
# "Built artifacts" row of each release record in docs/evidence-and-evolution.md.
#   sh docs/release-build.sh <commit-or-tag> <empty-work-dir>
# Needs uv and Node/npm. SOURCE_DATE_EPOCH = the commit time (the backend wheel
# was byte-identical across runs and commit times, see § "Release v4.2.6"); the
# frontend dist/ is not claimed reproducible (see § "Release v4.2.2").
set -eu
rev="${1:?commit or tag}"; work="${2:?empty work directory}"
mkdir -p "$work"
git -c core.autocrlf=false archive --format=tar "$rev" | tar -x -C "$work"
SOURCE_DATE_EPOCH="$(git show -s --format=%ct "$rev^{commit}")"; export SOURCE_DATE_EPOCH
echo "# release build of $(git rev-parse --short "$rev^{commit}") ($rev), SOURCE_DATE_EPOCH=$SOURCE_DATE_EPOCH"
echo "# $(uv --version); node $(node --version); npm $(npm --version)"
(cd "$work/backend" && uv build --wheel -q -o dist >/dev/null 2>&1 && sha256sum dist/*.whl)
(cd "$work/frontend" && npm ci --silent >/dev/null 2>&1 && npm run build --silent >/dev/null 2>&1 \
  && printf '%s  frontend/dist (%s files, sha256 over sorted per-file sha256sums)\n' \
     "$(cd dist && find . -type f | sort | xargs sha256sum | sha256sum | cut -d' ' -f1)" \
     "$(find dist -type f | wc -l | tr -d ' ')")

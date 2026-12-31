#!/usr/bin/env bash
# Test server for Playwright. Builds a copy of the working tree with a fixed day and serves the copy, so a test run
# never writes to tracked files, whatever day the committed output was built for.
set -euo pipefail

root=$(cd "$(dirname "$0")/.." && pwd)
dir=$(mktemp -d "${TMPDIR:-/tmp}/arstech-test-site.XXXXXX")
srv=""
cleanup() {
  if [ -n "$srv" ]; then kill "$srv" 2>/dev/null || true; fi
  rm -rf "${dir:?}"
}
trap cleanup EXIT
trap 'exit 130' INT TERM

tar -C "$root" --exclude=./node_modules --exclude=./.git --exclude=./test-results --exclude=./playwright-report \
  -cf - . | tar -C "$dir" -xf -
chmod 700 "$dir"
# The offer line stays in the test HTML after 1 Feb 2027, because the build for this day keeps it.
BUILD_DATE=2026-12-27 python3 "$dir/build.py"
cd "$dir"
python3 -m http.server 4173 --bind 127.0.0.1 &
srv=$!
wait "$srv"

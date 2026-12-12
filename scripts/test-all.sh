#!/usr/bin/env bash
# Run every tool test suite in this repository. Used by CI and locally.
set -uo pipefail
cd "$(dirname "$0")/.."
fail=0
for d in tools/*/; do
  if ls "$d"test_*.py >/dev/null 2>&1; then
    echo "== $d"
    python3 -m unittest discover -s "$d" || fail=1
  fi
done
echo "== tools/docs-reality (node)"
node --test tools/docs-reality/tests/docs-reality.test.mjs || fail=1
exit $fail

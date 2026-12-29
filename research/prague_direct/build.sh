#!/usr/bin/env bash
# Run only at the root of the isolated experimental candidate.
set -euo pipefail
unset HARDHAT_NETWORK TEST_RPC TEST_STREAM
test "$(git rev-parse HEAD)" = a697dce09cce5a0539d406af9fe4c4a29bc56248
test -z "$(git status --porcelain --untracked-files=no)"
lab="$PWD/qualification/prague/developer"
for project in "$lab" "$lab/markets" "$lab/extended" "$lab/rebuild"; do
    test ! -e "$project/node_modules"
    npm ci --ignore-scripts --no-fund --no-audit --prefix "$project" >&2
done
(cd "$lab" && node_modules/.bin/hardhat compile --force) >&2
node "$lab/rebuild/compare.cjs" "$lab/markets/node_modules"

#!/usr/bin/env bash
# Run after portability.sh in the same environment. No live chain input.
set -euo pipefail
cd "$(dirname "$0")/../../.."
D="$PWD/qualification/prague/developer"
E=$(mktemp -d)
echo "TEST evidence $E"
export PYTHONPATH="$PWD"
for project in markets extended rebuild; do
  npm ci --ignore-scripts --no-audit --no-fund --prefix "$D/$project"
done
node "$D/rebuild/compare.cjs" "$D/markets/node_modules" > "$E/source-rebuild.json"
python "$D/extended/entry.py" > "$E/entry.json"
for suite in direct bootstrap; do
  args=()
  if [[ $suite == bootstrap ]]; then args+=(--bootstrap); fi
  python "$D/extended/successor.py" "$E/$suite" "${args[@]}"
  cp "$E/$suite/pin.json" "$E/$suite-pin.json"
  sha256sum "$E/$suite-pin.json"
  python "$D/extended/successor.py" "$E/$suite" "${args[@]}" --pin "$E/$suite-pin.json"
  python "$D/extended/compare.py" "$E/$suite/report.json" > "$E/$suite-reference.json"
done
echo "PASS $E"

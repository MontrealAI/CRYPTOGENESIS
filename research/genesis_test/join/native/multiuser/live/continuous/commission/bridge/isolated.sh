#!/bin/bash
# Ephemeral, container-only CI fixture. No home directory, state or host network mounted.
set -euo pipefail
umask 077
test "$EUID" != 0
test -e /.dockerenv
test "$(ls /sys/class/net)" = lo
test ! -e /opt/join-test
test ! -e /var/lib/join-test
test ! -e /var/lib/join-room
C=$(realpath "$(dirname "$0")/..")
D=$(mktemp -d)
export HOME="$D"
mkdir "$D/temp"
export TMPDIR="$D/temp" PYTHONDONTWRITEBYTECODE=1
trap 'for k in memory.peak memory.events cpu.stat; do cat "/sys/fs/cgroup/$k"; done' EXIT
git config --global --add safe.directory /code
python -I -B "$C/single_host/load/headroom.py"
B=$D/build
bash "$C/single_host/prepare.sh" /inputs/assets "$B"
python -I -B "$C/single_host/load/headroom.py"
if ! python -I -B -u "$C/bridge/isolated.py" "$B/private" "$B/fronts" \
    "$B/builds/candidate/web" "$D/room" >"$D/trace" 2>&1; then
  echo "Disposable three-seat rehearsal failed"
  # Never export the room, journals or private trace.
  sed -nE 's@^  File ".*/([A-Za-z_0-9]+[.]py)", line ([0-9]+), in .*@\1 line \2@p' "$D/trace" | tail -24
  grep -E '^(DRAIN at five|REOPENED both fronts|GRANT |PAID )' "$D/trace" | cut -d' ' -f1-2 || :
  grep -E '^[[:alpha:]_.]+(Error|Timeout):' "$D/trace" | cut -d: -f1 || :
  exit 1
fi
grep -Fx 'PASS one host, two signer sessions 33 blocks 133 objects [10, 10, 40, 70, 86]' "$D/trace"
jq '{height:(.blocks|length),objects,balances}' "$D/room/original.json"
python -I -B "$C/single_host/load/headroom.py"

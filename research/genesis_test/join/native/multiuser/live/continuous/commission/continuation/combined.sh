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
echo "91a61e0f2825e3d633cd2cf252b4ae5b768dfc4c991a9d7f08a562283c760946  /inputs/headroom.py" | sha256sum -c -
python -I -B /inputs/headroom.py
git config --global --add safe.directory /code
bash "$C/continuation/rebuild.sh" /inputs "$D/mesh"
APP=$D/mesh/reader/app
BUILD=$D/build
bash "$C/single_host/prepare.sh" /inputs/assets "$BUILD"
python -I -B "$C/node_access/build.py" "$BUILD/builds/candidate/web" "$D/base"
python -I -B "$C/payment_links/check.py" "$D/base"
python -I -B "$C/continuation/catch_up.py" "$APP" > "$D/replayed.json"
jq -e '.stale_rejections==3 and .cold.proof.height==7' "$D/replayed.json"
python -I -B /inputs/headroom.py
cd "$C/integrated"
sha256sum -c --quiet SHA256SUMS
if ! python -I -B -u "$C/continuation/local_return.py" --fresh-lab "$D/room" "$BUILD/fronts" \
    "$BUILD/builds/candidate/web" "$APP" "$BUILD/private" > "$D/trace" 2>&1; then
  echo "Combined private exercise failed"
  # Report source locations only. Never export the private trial log.
  sed -nE 's@^  File ".*/([A-Za-z_0-9]+[.]py)", line ([0-9]+), in .*@\1 line \2@p' "$D/trace" | tail -24
  grep -E '^(Renewed |Clean |drained |Three grants|Fourth grant|Payment and repeat|Sealed at |reopened seat-)' "$D/trace" | cut -d' ' -f1-4 || :
  grep -E '^[[:alpha:]_.]+(Error|Timeout):' "$D/trace" | cut -d: -f1 || :
  exit 1
fi
grep -qx 'PASS Debian kit, 8 blocks, 33 original objects, two sealed sessions' "$D/trace"
python -I -B cold.py "$APP" "$D/room" > "$D/cold.json"
jq '{height:(.blocks|length),objects,balances,signer_sessions,reboot,repeats,cold_helia_ms,offline_ms,spend_ready_ms,turn_spread_ms,field_verified}' "$D/room/observations.json"
jq '{transport,refused,repeated,field_verified,elapsed_ms:.proof.elapsed_ms}' "$D/cold.json"
python -I -B /inputs/headroom.py
python -I -B "$C/payment_links/browser_check.py" "$D/base" "$BUILD/private/chromium"

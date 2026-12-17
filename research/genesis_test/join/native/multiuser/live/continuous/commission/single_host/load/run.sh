#!/bin/bash
# Isolated CI container only. Nothing from this disposable identity is exported.
set -euo pipefail
umask 077
cd "$(dirname "$0")"
test "$EUID" != 0
test -e /.dockerenv
test "$(ls /sys/class/net)" = lo
test ! -e /var/lib/join-test
test ! -e /var/lib/join-room
test ! -e /opt/join-test
export PYTHONDONTWRITEBYTECODE=1
python3 -B -m unittest -v test_headroom
python3 -I -B ../preflight.py assets /inputs
python3 -I -B headroom.py
export TMPDIR=$(mktemp -d /tmp/test.XXXXXXXX)
export HOME="$TMPDIR"
tar -xzf /inputs/Private-Linux-amd64.tar.gz -C "$TMPDIR"
K="$TMPDIR/private"
unzip -q /inputs/Website.zip -d "$K/client"
H=$(realpath ../../../overlap)
trap 'for k in memory.peak memory.events cpu.stat; do cat "/sys/fs/cgroup/$k"; done' EXIT
python3 -I -B headroom.py
if ! bash "$H/trial.sh" "$K" candidate >"$TMPDIR/trace" 2>&1; then
  echo "Trial failed. Last completed milestones:"
  grep -E '^(READY |ALL-GRANTS|ALL-PAYMENTS|OVERLAP-PASS|Renewed |Clean |drained )' "$TMPDIR/trace" | cut -d' ' -f1,2 || :
  exit 1
fi
grep -qx OVERLAP-PASS "$TMPDIR/trace"
test "$(grep -c '^ONCE ' "$TMPDIR/trace")" = 6
mapfile -t feeds < <(find "$TMPDIR" -path '*/spool/out/feed' -type f)
test "${#feeds[@]}" = 1
out=$(dirname "${feeds[0]}")
first=$(jq -er '.entries[0].cid' "$out/feed")
last=$(jq -er '.entries[6].cid' "$out/feed")
bash "$H/audit.sh" "$K" "$out" "$first" "$last" "$TMPDIR/copy" > "$TMPDIR/a"
bash "$H/audit.sh" "$K" "$TMPDIR/copy" "$first" "$last" > "$TMPDIR/b"
cmp "$TMPDIR/a" "$TMPDIR/b"
jq -e '.objects==29 and (.balances|sort)==[84,85,86] and (.blocks|length)==7' "$TMPDIR/a"
jq '{objects,balances,height:(.blocks|length)}' "$TMPDIR/a"
python3 -I -B headroom.py
echo 'Three seats, three grants and payments, six repeats, clean stop and offline replay. No deployment.'

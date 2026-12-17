#!/bin/bash
# Review build only. Use the pinned, isolated #215 Debian 13 environment.
set -eu
umask 077
: "${REPO:?}" "${BUILD:?}" "${APP:?}" "${SCRATCH:?}"
src=$(cd "$(dirname "$0")" && pwd -P)
M="$REPO/research/genesis_test/join/native/multiuser/live/continuous/commission"
mode=${1:-build}
case "$mode" in build|--disposable-peer|--disposable-continuity) ;; *) exit 2;; esac
work=$(mktemp -d "$SCRATCH/portable.XXXXXXXX")
echo "Private working directory $work"
mkdir "$work/temp"
export TMPDIR="$work/temp"
py() { python3 -I -B -u "$@"; }
chrome="$BUILD/private/chromium"
web="$BUILD/builds/candidate/web"
decoder="$REPO/cryptogenesis/wallet_web/scan-qr.js"
py "$M/node_access/build.py" "$web" "$work/static"
if [ "$mode" = --disposable-continuity ]; then
 mkdir "$work/v1"
 cp "$src"/*.mjs "$src/qr.js" "$src/worker-head.js" "$work/v1/"
 cp "$src/previous/"* "$work/v1/"
 version="$work/v1"
else
 version="$src"
fi
py "$version/build.py" "$work/static" "$M/integrated/evidence/history.json.xz" "$work/Wallet.html"
py "$src/offline_check.py" "$chrome" "$work/Wallet.html" "$decoder"
if [ "$mode" = build ]; then exit 0; fi
if [ "$mode" = --disposable-peer ];then
 py "$version/peer.py" "$M/integrated" "$work/room" "$BUILD/fronts" "$web" "$APP" "$chrome" "$work/Wallet.html"
 py "$src/audit_peer.py" "$M/archive_trial" "$APP" "$work/peer.json.xz" --from-run "$work/room"
else
 py "$version/trial.py" "$M/integrated" "$work/room" "$BUILD/fronts" "$web" "$APP" "$chrome" "$work/Wallet.html"
 py "$M/quorum/challenge/audit.py" "$APP" "$work/trial.json.xz" --from-run "$work/room"
 py "$M/integrated/cold.py" "$APP" "$work/room"
fi
cd "$work"
py "$src/check_invitation.py" "$chrome" "$work/room/replicas/recovered.html" "$decoder"

#!/usr/bin/env bash
# Installed package, no signing or network.
set -euo pipefail
umask 077
cd -- "$(dirname -- "$0")"
temp=$(mktemp -d)
export OMEGA_HOME="$temp/sample"
trap 'if test -d "$temp/sample"; then OMEGA_HOME="$temp/sample" bash node stop >/dev/null 2>&1 || true; fi; rm -rf -- "$temp"' EXIT
bash node setup >"$temp/setup"
bash node start >"$temp/start"
bash node status >"$temp/status"
grep -q '"writer": true' "$temp/status"
if bash node start >/dev/null 2>&1;then exit 1;fi
bash node seat seat-d |grep retired
bash node stop
bash node backup "$temp/backup" >"$temp/pins"
read -r label digest label floor <"$temp/pins"
if OMEGA_HOME="$temp/wrong" bash node restore "$temp/backup" "$digest" bad >/dev/null 2>&1;then exit 1;fi
test ! -e "$temp/wrong"
export OMEGA_HOME="$temp/wrong"
bash node restore "$temp/backup" "$digest" "$floor" >"$temp/result"
grep -q "$floor" "$temp/result"
tx=$(env/bin/python -IB -c 'import json;print(json.load(open("sample/pins.json"))["before"])')
bash node receipt "$tx" "$temp/rebuilt"
cmp sample/before.json "$temp/rebuilt"
if bash node relay "$temp/public" >/dev/null 2>&1;then exit 1;fi
env/bin/python -B test_node.py
echo 'PASS install lifecycle, exclusive writer, backup, restore, stale pin refusal, original receipt'

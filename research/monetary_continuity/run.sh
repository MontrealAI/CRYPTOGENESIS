#!/bin/sh
# Use absolute evidence and optional private archive paths. No online services.
set -eu
umask 077
unset PYTHONPATH
export PYTHONDONTWRITEBYTECODE=1
s="$PWD/research/restoration_trial"
lab="$PWD/research/monetary_continuity"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
python -B research/genesis_test/constitutional_testnet/build_installed.py "$tmp/base"
if [ "$#" = 3 ]; then
    test -z "${GITHUB_ACTIONS:-}"
    flavor=private
    pin=7b55d73ee082ad6fa95fc05280b81396d06e9c6b2e6a5b9045296488e3d788d9
    python -B "$s/build.py" --review311 "$tmp"/base/*.whl research/r2_restoration/opening.patch "$3" "$tmp/dist" "$pin"
    printf '%s  %s\n' 10fead5fb067548ef495c5041e7c2b41ce64d572beaade9f56c63d383cdcedb4 "$tmp"/dist/*.whl | sha256sum -c -
elif [ "$#" = 2 ]; then
    flavor=public
    python -IB "$lab/public.py" > "$tmp/edition"
    python -B "$s/build.py" "$tmp"/base/*.whl research/r2_restoration/opening.patch "$tmp/edition" "$tmp/dist"
else
    exit 2
fi
python -IB -m zipfile -e "$tmp"/dist/*.whl "$tmp/site"
python -IB "$lab/install.py" "$tmp/site" "$flavor"
if [ "$1" = answer ]; then
    PYTHONPATH="$tmp/site" python -BP "$lab/recipient.py" "$2" "$ROLE"
    exit 0
elif [ "$1" = issue ] || [ "$1" = split ]; then
    PYTHONPATH="$tmp/site:$s:$PWD" python -BP "$lab/issue.py" "$2" "$1"
    if [ "$1" = split ]; then set -- verify "$2/final"; fi
elif [ "$1" != verify ]; then
    exit 2
fi
PYTHONPATH="$tmp/site" python -BP "$lab/verify.py" "$2"

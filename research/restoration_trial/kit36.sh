#!/bin/sh
# Disposable RPC check. Never alter the installed host or the pinned RC9 wheel.
set -eu
umask 077
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
plan=qualification/prague/erc1155/protocol.json
echo "42777eed3e2d1655a17d8a1a252ce9ce85bb521913f981559af9e5f49bd7bc66  $plan" | sha256sum -c -
python -m pip install --no-index --no-deps --no-compile --target "$tmp/site" "$1"
cp "$plan" "$tmp/site/$plan"
cd "$tmp"
PYTHONPATH="$tmp/site${PYTHONPATH:+:$PYTHONPATH}" python -B -m unittest qualification.prague.developer.test_batch

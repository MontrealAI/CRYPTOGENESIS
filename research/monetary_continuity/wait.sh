#!/bin/sh
# Read-only check for the current attempt's public exchange files.
set -eu
for n in $(seq 1 100); do
    files=$(gh api "repos/$GITHUB_REPOSITORY/actions/runs/$GITHUB_RUN_ID/artifacts?per_page=100" --jq '.artifacts[].name')
    ready=yes
    for name in "$@"; do
        if ! printf '%s\n' "$files" | grep -Fxq "$name-$GITHUB_RUN_ATTEMPT"; then
            ready=no
        fi
    done
    if [ "$ready" = yes ]; then exit 0; fi
    sleep 5
done
echo "Missing public evidence. No substitute signatures." >&2
exit 1

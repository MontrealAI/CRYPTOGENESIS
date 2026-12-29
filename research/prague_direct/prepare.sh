#!/usr/bin/env bash
# Reconstruct the isolated candidate in a NEW local clone without changing source.
set -euo pipefail
if [[ $# != 2 ]]; then
    echo 'Usage: bash prepare.sh LOCAL_CHECKOUT NEW_DIRECTORY' >&2
    exit 2
fi
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_OBJECT_DIRECTORY
base=122573cdf3c5ae655adff2cdb4efba3cd9d3f681
tree=7d1c9ef3bcd5866d7025e4cba764fdf79311ccf1
candidate=a697dce09cce5a0539d406af9fe4c4a29bc56248
lab=$(cd "$(dirname "$0")" && pwd -P)
src=$(cd "$1" && git rev-parse --show-toplevel)
[[ ! -e "$2" && ! -L "$2" ]]
[[ "$(git -C "$src" rev-parse "$base^{tree}")" == 064057d9e183672c1fe4b24e22ad22495459000e ]]
(
    cd "$lab"
    echo '464059f417680095eb4da58ddc9c58fe9f0e2ee4f3ff654f2e0eeb4e4d3c3fb8  profile.patch' | sha256sum -c -
    echo '827eea1e72b1ee92ed173989664427a5354edf5bc653f14979ac6be69971209d  profile.commit' | sha256sum -c -
)
git clone --quiet --local --no-hardlinks --no-checkout "$src" "$2"
cd "$2"
git remote remove origin
git checkout --quiet --detach "$base"
git apply --check --index "$lab/profile.patch"
git apply --index "$lab/profile.patch"
[[ "$(git write-tree)" == "$tree" ]]
[[ "$(git hash-object -t commit -w "$lab/profile.commit")" == "$candidate" ]]
git checkout --quiet --detach "$candidate"
[[ "$(git rev-parse HEAD)" == "$candidate" && "$(git rev-parse HEAD^)" == "$base" ]]
[[ -z "$(git status --porcelain)" ]]
printf 'Isolated TEST candidate %s\nTree %s\n' "$candidate" "$tree"

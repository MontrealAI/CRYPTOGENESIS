#!/usr/bin/env bash
# Run only in a disposable clone prepared by the parent lab. No network access.
set -euo pipefail
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_OBJECT_DIRECTORY
here=$(cd "$(dirname "$0")" && pwd -P)
parent=$(dirname "$here")
base=a697dce09cce5a0539d406af9fe4c4a29bc56248
tree=f87cb2bc362cf4e0c1c5f65be719e327653ba0ba
candidate=809ca4b4b092e01410d3121939ed624806cd18a2
[[ $# == 0 && -d .git && ! -L .git && -z "$(git remote)" ]]
[[ "$(git rev-parse HEAD)" == "$base" && -z "$(git status --porcelain --untracked-files=no)" ]]
[[ ! -e warm && ! -L warm ]]
dest=sovereign_compute/prague_call_warm_worker.py
[[ ! -e "$dest" && ! -L "$dest" ]]
(
    cd "$parent"
    sha256sum -c --quiet MANIFEST.sha256
    cd "$here"
    sha256sum -c --quiet MANIFEST.sha256
)
sha256sum -c --quiet "$here/artifacts.sha256"
mkdir warm
cp "$parent"/{boundary_checks,checkpoint,run,reference}.py warm/
git apply --check "$here/probes.patch"
git apply "$here/probes.patch"
cp sovereign_compute/prague_resource_worker.py "$dest"
git add -f "$dest"
git apply --check --index "$here/profile.patch"
git apply --index "$here/profile.patch"
[[ "$(git write-tree)" == "$tree" ]]
[[ "$(git hash-object -t commit -w "$here/profile.commit")" == "$candidate" ]]
git checkout --quiet --detach "$candidate"
[[ "$(git rev-parse HEAD)" == "$candidate" && "$(git rev-parse HEAD^)" == "$base" ]]
[[ -z "$(git status --porcelain --untracked-files=no)" ]]
printf 'Isolated warm TEST candidate %s\nTree %s\n' "$candidate" "$tree"

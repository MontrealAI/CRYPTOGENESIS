#!/usr/bin/env bash
# Prepare a separate disposable checkout. No installation or network activity.
set -eu
umask 077
root=$(git rev-parse --show-toplevel)
test "$(git -C "$root" rev-parse HEAD)" = "${1:?full reviewed commit required}"
test -z "$(git -C "$root" status --porcelain)"
dest=${2:?absolute path to an unused directory required}
[[ "$dest" = /* && ! -e "$dest" && ! -L "$dest" ]]
mkdir -m 700 -- "$dest"
git clone --local --no-hardlinks --no-checkout --quiet -- "$root" "$dest"
cd "$dest"
git remote remove origin
git checkout --quiet --detach "$1"
kit=research/prague_admission
target=qualification/prague/developer
test ! -e "$target/admission.py"
git apply --check --directory="$target" "$kit/clients.patch"
git apply --directory="$target" "$kit/clients.patch"
cp "$kit/admission.py" "$target/admission.py"
git diff --check
printf 'Prepared disposable TEST clients at %s\n' "$1"

#!/usr/bin/env bash
# From a clean Git checkout, supply the authenticated #295 outer tar and a new destination.
set -euo pipefail
umask 077
[[ $# == 2 && ! -e $2 ]]
stock=$(realpath "$1")
out=$(realpath -m "$2")
cd "$(git rev-parse --show-toplevel)"
test -z "$(git status --porcelain)"
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
legacy=92a843838ae37264a742b490461d5cfd46fef15e
q=research/genesis_test
test "$(git rev-parse "$legacy:$q/browser_return")" = 7a2fa3a94ec4f6393397d633792e42ffdcc69a4e
git archive --prefix=legacy/ "$legacy" "$q/browser_return" | tar -C "$work" -xf -
git archive HEAD "$q"/browser_return "$q"/browser_visitor_* "$q"/community_reproduction docs/COMMUNITY-TEST-00001-REPRODUCTION.md | tar -C "$work" -xf -
git rev-parse 'HEAD^{tree}' > "$work/SOURCE_TREE"
cd "$work"
cp "$stock" community-00001-TEST.tar
echo '69f116de1b1074b375feb47b5bb2b069e3a868fdca39e30756b659be6fcaf2ef  community-00001-TEST.tar' | sha256sum -c -
cp "$q/community_reproduction/run-package.sh" RUN.sh
find . -type f ! -path ./SHA256SUMS -print0 | LC_ALL=C sort -z | xargs -0 sha256sum > SHA256SUMS
tar --sort=name --format=gnu --mtime=@0 --mode='u=rwX,go=' --owner=0 --group=0 --numeric-owner -cf "$out" .
sha256sum "$out"

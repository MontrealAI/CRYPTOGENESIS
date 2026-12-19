#!/usr/bin/env bash
set -euo pipefail
umask 077
here="$(cd "$(dirname "$0")" && pwd)"
test "$(git -C original rev-parse HEAD)" = f1451c5747db481977bc0b1bf2aac89130108ad7
test "$(git -C original rev-parse HEAD^{tree})" = aec0f1238818588b9dffd60c5611fb7d378798bd
test "$(git -C adapter rev-parse HEAD)" = bf264e1505c202a2741acf8bb4a1357f3a539ecf
test "$(git -C adapter rev-parse HEAD^{tree})" = 12e59723d607286681aed41a88065d019106d344
test "$(git -C tool rev-parse HEAD)" = "$GITHUB_SHA"
RECIPE_TREE="$(git -C tool rev-parse HEAD:research/genesis_test/native_runtime)"
export RECIPE_TREE
python3 -ISB "$here/../runtime_public/qualify_inputs.py" inputs
echo 'c51e78778e1ed70e9e9dee2af93e39eae498b1b220eb0cbaf7add8869c39c1f8  inputs/qualification.json' | sha256sum -c -
echo '540c6895268822c90e4e285ce22badfce6846c3b36cf8aef62be97cd081a6b0b  inputs/py.tgz' | sha256sum -c -
tar xzf inputs/py.tgz --no-same-owner --no-same-permissions
echo 'ffa91f4fb142089dcfe1b2b874ce8641ef1a6f55c2505b8a81ca687ed7b8e796  python/bin/python3.12' | sha256sum -c -
echo 'd69833c831aa04be76ca4e97d25f72486233b075b8956ab08b4a246369cee0de  tool/research/genesis_test/native_runtime/stage.py' | sha256sum -c -
python3 -ISB "$here/stage.py" original adapter components
(
  cd adapter/research/genesis_test/join/native
  echo 'b06a07e67e33142491f09356714b19fd5c10bb06196528441bd4b90f2c684ffd  package-lock.json' | sha256sum -c -
  npm ci --ignore-scripts --no-audit --no-fund
  python3 -ISB packages.py
  # The resulting bundle must also match the pinned adapter input digest.
  sed -i 's/\.keygen()/.keygen(globalThis.walletSeeds?.get(name))/' pq.js
  node_modules/.bin/esbuild pq.js --bundle --platform=browser --outfile=web/pq.js
)
python/bin/python3.12 -ISB "$here/assemble.py"
python3 -ISB "$here/qualify.py" sovereign-validator-TEST.tar.gz evidence.json

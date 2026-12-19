#!/usr/bin/env bash
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
test "$(git -C original rev-parse HEAD)" = f1451c5747db481977bc0b1bf2aac89130108ad7
test "$(git -C original rev-parse HEAD^{tree})" = aec0f1238818588b9dffd60c5611fb7d378798bd
test "$(git -C adapter rev-parse HEAD)" = bf264e1505c202a2741acf8bb4a1357f3a539ecf
test "$(git -C adapter rev-parse HEAD^{tree})" = 12e59723d607286681aed41a88065d019106d344
test "$(git -C tool rev-parse HEAD)" = "$GITHUB_SHA"
get() {
  curl -fLsS --retry 3 --max-time 120 "$1" -o "$2"
  echo "$3  $2" | sha256sum -c -
}
get 'https://github.com/astral-sh/python-build-standalone/releases/download/20261211/cpython-3.12.16%2B20261211-x86_64-unknown-linux-gnu-install_only_stripped.tar.gz' py.tar.gz cd332a11067f6b347839bc5f88a350b0bc00437a1e1db7629d66e03a7d4fba56
tar xzf py.tar.gz
get 'https://security.debian.org/debian-security/pool/updates/main/o/openssl/libssl3t64_3.5.10-1~deb13u1_amd64.deb' ssl.deb 0637cf06d62cb22ef7b285b2e9b43a2ad6c27efcd6cc477e4b17115ded573031
get 'https://deb.debian.org/debian/pool/main/libs/libsodium/libsodium23_1.0.18-1+deb13u1_amd64.deb' sodium.deb 9ff9d97bb7ce3aee7f6e6ec3a785cdbe237454a7b9fd84728121bc4ef2bebebe
dpkg-deb -x ssl.deb debs
dpkg-deb -x sodium.deb debs
echo 'd69833c831aa04be76ca4e97d25f72486233b075b8956ab08b4a246369cee0de  tool/research/genesis_test/native_runtime/stage.py' | sha256sum -c -
python3 -ISB tool/research/genesis_test/native_runtime/stage.py original adapter components
(
  cd adapter/research/genesis_test/join/native
  echo 'b06a07e67e33142491f09356714b19fd5c10bb06196528441bd4b90f2c684ffd  package-lock.json' | sha256sum -c -
  npm ci --ignore-scripts --no-audit --no-fund
  python3 -ISB packages.py
  # Apply the #269 adapter hook before bundling. The resulting bytes must match its pinned inventory.
  sed -i "s/.keygen()/.keygen(globalThis.walletSeeds?.get(name))/" pq.js
  node_modules/.bin/esbuild pq.js --bundle --platform=browser --outfile=web/pq.js
)
python/bin/python3.12 -ISB "$here/assemble.py"
sha256sum SOVEREIGN-Validator-TEST/MANIFEST.json sovereign-validator-TEST.tar.gz

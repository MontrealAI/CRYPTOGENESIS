#!/usr/bin/env bash
# Run inside research/genesis_test. No network listeners or keys created here.
set -euo pipefail
umask 077
src=$(realpath "$1")
out=$(realpath -m "$2")
here=$(pwd)
mkdir "$out"
printf '%s  %s\n' bd169d00519f657dc831eba16ab9d5940a71ce0870384da8d0dd956c41141550 "$src" | sha256sum -c -
unzip -q "$src" 'software/*' -d "$out"
cd "$out/software"
echo '40ee7f723937943cbfd95b19ff4fa570f0f4ed980c300076ce3e5a817247b36a  SHA256SUMS' | sha256sum -c -
sha256sum -c SHA256SUMS
python3 -I -m venv "$out/env"
"$out/env/bin/python" -I -m pip install --no-index --no-deps cryptogenesis_omega-3.3.3-py3-none-any.whl
echo 'wasmtime==51.0.0 --hash=sha256:cb4a48bae3de3c0ca99a67e05debbe4bfe48bea7f25ac71ee42fb3fd681ef93c' > "$out/runtime.txt"
"$out/env/bin/python" -I -m pip install --require-hashes --only-binary=:all: -r "$out/runtime.txt"
tar -xzf CRYPTOGENESIS-SOVEREIGN-f1451c5747db.tar.gz --strip-components=2 -C "$out" CRYPTOGENESIS-SOVEREIGN/wallet-adapters/browser
cd "$out/browser"
npm ci --ignore-scripts --no-audit --no-fund
node_modules/.bin/esbuild --bundle --platform=browser --minify --outfile="$out/app.js" < "$here/app.mjs"
cd "$out"
echo '4e749e62f33342a5ec7f106696abcccd35cc029aab48e6e441e34c123cb0f919  app.js' | sha256sum -c -

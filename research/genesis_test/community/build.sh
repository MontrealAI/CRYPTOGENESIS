#!/usr/bin/env bash
# Run in this directory. Use separate inputs from ../prepare.sh. Never overwrite the lab bundle.
set -euo pipefail
umask 077
build=$(realpath "${1:?prepared directory}")
out=$(realpath -m "${2:?empty output directory}")
here=$PWD
sha256sum --quiet --check SHA256SUMS
mkdir "$out"
(
  cd "$build/browser"
  echo 'c0d57d7cd7a1c2cea5a2c2db0e8672e27c76e5f1875b4812a598c50464cbf3c8  package-lock.json' | sha256sum -c -
  worker=$(node_modules/.bin/esbuild --bundle --platform=browser --minify < "$here/finality.mjs" |
    node -p 'JSON.stringify(require("node:fs").readFileSync(0,"utf8"))')
  node_modules/.bin/esbuild --bundle --platform=browser --minify --define:FINALITY_SOURCE="$worker" --outfile="$out/app.js" < "$here/app.mjs"
)
python3 -IB build_checker.py "$build/browser" "$out/checker-template.html"
(cd "$out" && sha256sum -c "$here/APP.sha256" "$here/CHECKER.sha256")

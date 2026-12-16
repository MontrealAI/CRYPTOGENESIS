#!/bin/bash
set -euo pipefail
mkdir wheels
while read -r digest wheel; do
  pkg=${wheel%%-*}
  ver=${wheel#*-}
  url=$(curl -fsSL --retry 3 "https://pypi.org/pypi/$pkg/${ver%%-*}/json" | jq -er --arg file "$wheel" '.urls[] | select(.filename==$file) | .url')
  curl --proto '=https' -fsSL --retry 3 "$url" -o "wheels/$wheel"
done < wheels.lock
(cd wheels && sha256sum -c ../wheels.lock)
curl -fsSL --retry 3 https://registry.npmjs.org/@sparticuz/chromium/-/chromium-158.0.1.tgz -o chromium.tgz
test "$(openssl dgst -sha512 -binary chromium.tgz|openssl base64 -A)" = 'Dke+49EVhHZTFiaNV65V7+U0WCQMvQp1cDSs14zy5lSPu5hQgkv0Z13L9JOCfTKMGImHEhN9R/BlOugLE+G5Vw=='
tar xf chromium.tgz package/bin/chromium.br package/LICENSE
node -e 'const fs=require("fs");fs.writeFileSync("chromium",require("zlib").brotliDecompressSync(fs.readFileSync("package/bin/chromium.br")))'

#!/bin/bash
# Recheck the public evidence. No launch, private assets, or network access.
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"
cd "$D"
export PYTHONPATH="$D/../..:$D${PYTHONPATH:+:$PYTHONPATH}"
export CRYPTOGENESIS_BUNDLED_LIBCRYPTO="${CRYPTOGENESIS_BUNDLED_LIBCRYPTO:-/usr/lib/x86_64-linux-gnu/libcrypto.so.3}"
export PYTHONDONTWRITEBYTECODE=1
OUT=$(mktemp -d)
trap 'rm -rf "$OUT"' EXIT
sha256sum -c SHA256SUMS > "$OUT/manifest"
(cd profile && sha256sum -c SHA256SUMS) > "$OUT/profile"
unzip -q evidence/ethereum.zip -d "$OUT/ethereum"
for z in evidence/sov/*.zip
do
    unzip -q "$z" -d "$OUT/native"
done
for z in evidence/pairs/*.zip
do
    unzip -q "$z" -d "$OUT/batch"
    python3 pair_probe.py "$OUT/batch/$(basename "$z" .zip)"
done
python3 repro_eth.py "$OUT/ethereum" --offline "$OUT/ethereum/readback.json" > "$OUT/eth"
cmp "$OUT/eth" "$OUT/ethereum/verified.json"
python3 eth_chain.py "$OUT/ethereum/eth.json" "$OUT/ethereum/readback.json" > "$OUT/chain"
cmp "$OUT/chain" "$OUT/ethereum/chain.json"
python3 equiv_match.py "$OUT/ethereum" "$OUT/ethereum/readback.json" "$OUT"/native/*/ > "$OUT/matched"
cmp "$OUT/matched" evidence/matched.json
python3 scorecard.py evidence/joint-screen.zip > "$OUT/card"
cmp "$OUT/card" evidence/scorecard.json
python3 economics.py > "$OUT/econ"
cmp "$OUT/econ" evidence/economics.json
python3 history192.py > "$OUT/previous"
cmp "$OUT/previous" evidence/history192.json
python3 report.py > "$OUT/measured"
cmp "$OUT/measured" evidence/measurements.json
echo "PASS W1 native, L1 and paired proofs, W1-B signed batches, scorecards and measured arithmetic"

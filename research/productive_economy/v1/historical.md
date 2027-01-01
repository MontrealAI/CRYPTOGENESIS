# Historical verification · TEST-Y H15

The three cumulative ranges supply all 31 original public files. Treat the first five heights plus Genesis and the two incremental ranges as one inventory. The historical chain has no link of financial succession to the economic experiment. No TEST-Y funds paid for the new work.

## Reproduce the independent checks

Use Python 3.12 and Node 24.24 or later with support for both signature families. From this directory run the following commands. Replace `run` with the directory containing the three deliveries if necessary.

```sh
python3 -B test_review.py
python3 -B check_h15.py --from-ranges run > restored.json
cmp historical-check.json restored.json
python3 -B check_h15.py > direct.json
cmp historical-check.json direct.json
```

The checks cover file identity, canonical bytes, block links, transaction and quorum signatures, witness commitments and visitor transfers. Every original signature passes. Changing one bit in each signature independently yields 180 refusals. The second implementation uses Python integer serialization and Node's verification API with the mandatory CRYPTOGENESIS-v1 context. The initial development attempt omitted that context and refused H1. The corrected verifier made no changes to the input files.

## Reproduce the VM and state replay

The exact [public observer](https://github.com/MontrealAI/CRYPTOGENESIS/tree/e182f87cda44834c68e74d972fd1a9135703f575/docs/test-y/observer) includes its own English and French reproduction instructions. The canonical build uses [the #426 historical source](https://github.com/MontrealAI/CRYPTOGENESIS/tree/cf97c8d2372962af6139e35fb7949cb2ed088c83) and its pinned Docker image. Supply the flat `public` directory as the history. Compare parsed JSON to `historical-native.json`. Do not pass the three compressed ranges directly to the native observer, which accepts a directory or its own historical ZIP.

This session ran the exact verifier on Linux x86-64 with Python 3.12.16 and OpenSSL 3.5.10, outside Docker, using the published RC9 wheel. The two independent repository inputs below are clean source trees. Execute in a new private scratch directory with verified Git checkouts and a pre-existing cache of the hash-locked wheels. Nothing in the following procedure starts a validator or submits any transaction.

```sh
# PUBLIC is the e182f87 checkout, BASE is the cf97c8d checkout.
# FILES is the absolute path to this delivery's public directory.
# WHEELS contains the Linux CPython 3.12 packages from fork.txt.
# LIBCRYPTO names the local absolute OpenSSL 3.5 libcrypto.so.3 file.
set -eu
q="$BASE/research/genesis_test/constitutional_experiment"
cp "$PUBLIC/docs/test-y/observer/verify.py" .
zip="$PUBLIC/docs/test-y/downloads/SOVEREIGN-NODE-RC9-531461ada348-TEST.zip"
unzip -p "$zip" '*.whl' > base.whl
unzip -p "$zip" '*fork-linux-x64.txt' > fork.txt
printf '%s\n' \
 '96b3bdecbd075389a46c90114e230795530191791756facb424878c8663aad30  verify.py' \
 '785925266c7e47f359e506531ecd0d9a6faed6cf8995e5cb2e149cbc4dd3ceaa  base.whl' \
 '54972dc155f56f377b4c0e6071ceb3be68d4e9f4134fc1b18d6cf6b23ee877bb  fork.txt' | sha256sum -c -
python3 -IB "$q/serve/stage.py" "$q/newnet" newnet
python3 -IB newnet/prepare.py base.whl core
python3 -m venv --without-pip env
python3 -Im pip --python env/bin/python3 install --no-compile --no-index --no-deps --only-binary=:all: \
  --find-links="$WHEELS" --require-hashes --target env/sovereign-forks-v1 -r fork.txt
grep '^wasmtime==' fork.txt > wasm.txt
python3 -Im pip --python env/bin/python3 install --no-compile --no-index --no-deps --only-binary=:all: \
  --find-links="$WHEELS" --require-hashes -r wasm.txt
PYTHONPATH=core:env/sovereign-forks-v1 CRYPTOGENESIS_BUNDLED_LIBCRYPTO="$LIBCRYPTO" \
  env/bin/python3 -Bs verify.py "$FILES" > observed.json
python3 -IB - "$FILES/../historical-native.json" <<'PY'
import json,sys
if json.load(open('observed.json')) != json.load(open(sys.argv[1])):
    raise ValueError('native report differs')
print('H15 native report matched')
PY
```

The staged TEST core digest is `61f1754c6e2244d9c83cf30746b0dbc99d96c860b0cebf35df9ee69180b5f58f`. The first unprepared environment lacked runtime dependencies. Once installed, a replay encountered the 12-second Wasm worker timeout. A fresh run using the official in-memory OpenSSL backend completed with the same worker deadline. All 15 signed blocks and witness records verified. The two Osaka and seven Wasm receipts are preserved in the result. The supply is 10¹⁸ TEST atoms. The visitor received 10,000, paid 1,838 and incurred 27 in fees, leaving 8,135. The history establishes a verified prefix only. Its freshness is unknown.

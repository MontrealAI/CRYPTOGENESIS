#!/usr/bin/env bash
set -euo pipefail
umask 077
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
export DISPOSABLE_STOCK_RECOVERY=1
export COMPOSED_REPO="$(cd "$here/../../../.." && pwd)"
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
f="$COMPOSED_REPO/research/genesis_test"
driver="$f/browser_visitor_field/guided/reconciliation"
tempbase="$work/base/research/genesis_test"
mkdir -p "$tempbase"
cp -a "$BASE_SOURCE_DIR/research/genesis_test/browser_return" "$tempbase/"
python - "$tempbase/browser_return/exercise.py" <<'PY'
from pathlib import Path
from sys import argv
p=Path(argv[1]);s=p.read_text()
old='seats=tuple(f"validator-{i}" for i in range(4))'
assert s.count(old)==1
s=s.replace(old,'seats=tuple("seat-"+c for c in "abcd")')
s=s.replace('f"governor-{i}"','f"gov-{i}"').replace('f"witness-{i}"','f"witness-{i+1}"')
s=s.replace('name="Disposable browser return TEST"','name="SOVEREIGN Community TEST 00001"')
p.write_text(s)
PY
export COMPOSED_REPO BASE_SOURCE_DIR="$work/base" READER_SITE_DIR STOCK GRANTS_DIR DYNAMIC_MODULE_DIR
export ADAPTER_DIR="$f/browser_visitor_service" EXACT_FIXTURE="$f/browser_visitor_https/fixture.py" EDGE_SOURCE_DIR="$f/browser_visitor_edge"
export EDGE_BROWSER_DRIVER="$driver/guided_browser_test.py" GUIDED_MODULE="$driver/entrance.mjs"
export LD_LIBRARY_PATH="$STOCK/candidate/lib" CRYPTOGENESIS_BUNDLED_LIBCRYPTO="$STOCK/candidate/lib/libcrypto.so.3" PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$here:$STOCK/candidate/baseline:$GRANTS_DIR:$ADAPTER_DIR:$EDGE_SOURCE_DIR:$f/browser_visitor_field:$driver"
cd "$work"
python -ISB "$BASE_SOURCE_DIR/research/genesis_test/browser_return/stage_ui.py" "$READER_SITE_DIR" "$STOCK" "$work/closed" >/dev/null
openssl req -x509 -newkey rsa:2048 -nodes -days 1 -keyout tls.key -out tls.crt -subj /CN=localhost -addext 'subjectAltName=IP:127.0.0.1' 2>/dev/null
openssl x509 -pubkey -noout -in tls.crt|openssl pkey -pubin -outform der|openssl dgst -sha256 -binary|base64 >tls.spki
"$STOCK/python/bin/python3.12" "$driver/guided_integration.py"

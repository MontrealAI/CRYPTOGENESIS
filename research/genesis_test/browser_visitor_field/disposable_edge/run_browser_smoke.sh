#!/usr/bin/env bash
set -euo pipefail
umask 077
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
: "${BASE_SOURCE_DIR:?Pinned #297 checkout}" "${READER_SITE_DIR:?Pinned #292 community directory}"
: "${STOCK:?Authenticated #295 archive extraction}" "${GRANTS_DIR:?Pinned #290 grant module directory}"
: "${DYNAMIC_MODULE_DIR:?Exact #299 frontend modules}" "${ADAPTER_DIR:?Exact #299 disposable journal adapter}"
: "${EXACT_FIXTURE:?Exact disposable #299 fixture.py}" "${EDGE_SOURCE_DIR:?Exact reviewed hardened gateway.py directory}"
export BASE_SOURCE_DIR READER_SITE_DIR STOCK GRANTS_DIR DYNAMIC_MODULE_DIR ADAPTER_DIR EXACT_FIXTURE EDGE_SOURCE_DIR
export EDGE_BROWSER_DRIVER="$here/edge_browser_driver.py"
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
cd "$work"
python -ISB "$BASE_SOURCE_DIR/research/genesis_test/browser_return/stage_ui.py" "$READER_SITE_DIR" "$STOCK" "$work/closed" >/dev/null
openssl req -x509 -newkey rsa:2048 -nodes -days 1 -keyout tls.key -out tls.crt -subj /CN=localhost -addext 'subjectAltName=IP:127.0.0.1' 2>/dev/null
openssl x509 -pubkey -noout -in tls.crt |openssl pkey -pubin -outform der |openssl dgst -sha256 -binary|base64 >tls.spki
entry=edge_integration.py
if [[ ${DISPOSABLE_PUBLIC_VISITOR_LOOPBACK:-} == 1 ]]; then entry=public_loopback.py; fi
LD_LIBRARY_PATH="$STOCK/candidate/lib" CRYPTOGENESIS_BUNDLED_LIBCRYPTO="$STOCK/candidate/lib/libcrypto.so.3" \
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$STOCK/candidate/baseline:$GRANTS_DIR:$ADAPTER_DIR:$EDGE_SOURCE_DIR" \
  "$STOCK/python/bin/python3.12" "$here/$entry"

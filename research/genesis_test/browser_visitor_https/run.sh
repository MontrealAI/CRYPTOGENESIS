#!/usr/bin/env bash
set -euo pipefail
umask 077
here=$(cd "$(dirname "$0")" && pwd)
mode="${1:-baseline}"
[[ "$mode" == baseline || "$mode" == dynamic || "$mode" == private-single || "$mode" == private-minimal ]]
: "${BASE_SOURCE_DIR:?provide an exact #297 checkout}"
: "${READER_SITE_DIR:?provide the #292 community dir}"
: "${STOCK:?provide the authenticated #295 inner bundle directory}"
: "${GRANTS_DIR:?provide exact #290 trial_grants source directory}"
export BASE_SOURCE_DIR READER_SITE_DIR STOCK GRANTS_DIR
if [[ "$mode" != baseline ]]; then
  : "${DYNAMIC_MODULE_DIR:?provide the reviewed disposable visitor modules directory}"
  : "${ADAPTER_DIR:?provide the verified disposable sponsor adapter directory}"
  export DYNAMIC_MODULE_DIR ADAPTER_DIR
fi
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
cd "$work"
(cd "$STOCK" && env -i PATH=/usr/bin:/bin ./python/bin/python3.12 -ISB verify.py 37f2353edfda06836a31ecbe85010a95e59892dd131a18ef1edb5b5642a15626)
python -ISB "$BASE_SOURCE_DIR/research/genesis_test/browser_return/stage_ui.py" "$READER_SITE_DIR" "$STOCK" "$work/closed"
openssl req -x509 -newkey rsa:2048 -nodes -days 1 -keyout tls.key -out tls.crt -subj /CN=localhost -addext 'subjectAltName=DNS:localhost,IP:127.0.0.1' 2>/dev/null
openssl x509 -pubkey -noout -in tls.crt | openssl pkey -pubin -outform der | openssl dgst -sha256 -binary | base64 > tls.spki
args=()
[[ "$mode" == baseline ]] || args+=(--dynamic)
[[ "$mode" != private-single && "$mode" != private-minimal ]] || args+=(--single)
[[ "$mode" != private-minimal ]] || args+=(--named-payee)
LD_LIBRARY_PATH="$STOCK/candidate/lib" CRYPTOGENESIS_BUNDLED_LIBCRYPTO="$STOCK/candidate/lib/libcrypto.so.3" \
  PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$STOCK/candidate/baseline:$GRANTS_DIR${ADAPTER_DIR:+:$ADAPTER_DIR}" \
  "$STOCK/python/bin/python3.12" "$here/fixture.py" "$STOCK/candidate/web" "${args[@]}"

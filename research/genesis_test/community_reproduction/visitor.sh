#!/usr/bin/env bash
# Internal stage of reproduce.sh. Working directory is its authenticated scratch tree.
set -euo pipefail
umask 077
ulimit -c 0
Q=$(cd "$(dirname "$0")/.." && pwd)
export BASE_SOURCE_DIR=$PWD STOCK=$PWD/SOVEREIGN-Validator-TEST GRANTS_DIR=$PWD/adapters
export READER_SITE_DIR=$PWD/site/community DYNAMIC_MODULE_DIR=$Q/browser_return
export ADAPTER_DIR=$Q/browser_visitor_service EDGE_SOURCE_DIR=$Q/browser_visitor_edge
export EXACT_FIXTURE=$Q/browser_visitor_https/fixture.py
export CHROMIUM_EXECUTABLE=$PWD/browser-lab/chromium
[[ $# == 0 && -x "$CHROMIUM_EXECUTABLE" && -f verified.json ]]
mkdir visitor-lab
cd visitor-lab
export TMPDIR=$PWD HOME=$PWD PYTHONDONTWRITEBYTECODE=1
# Never stream a driver's exception, recovery value, request or URL to Actions.
check() {
  local title=$1 marker=$2 start=$SECONDS
  echo "START $title UTC $(date -u +%FT%TZ)"
  shift 2
  if ! "$@" >diagnostics 2>&1 || ! grep -Fq -- "$marker" diagnostics; then
    # Keep only static source basenames and line numbers, never exception messages.
    sed -nE 's/^  File ".*\/(guided_browser_test|guided_integration|guarded|guarded_h2_round|fixture_pipes|test_guarded_h2_round|guided_render)\.py", line ([0-9]+),.*$/fixture location \1.py line \2/p' diagnostics
    echo "FAIL $title after $((SECONDS-start))s (diagnostics suppressed)"
    exit 1
  fi
  if [[ $title == guided* ]]; then
    if [[ $title == 'guided stock recovery'* ]]; then
      grep -Fx 'Stock recovery Chromium 158.0.8127.0' diagnostics
      grep -Ex 'Stock readback H[34] / 4 stores / 3 votes / 2 witnesses / pending 0' diagnostics
      test "$(grep -c '^Stock readback H[34] /' diagnostics)" = 2
    fi
    # Emit only the disposable manifest digest from the private diagnostics.
    grep -Ex 'Disposable guided build SHA256 [0-9a-f]{64}' diagnostics
  fi
  rm diagnostics
  echo "PASS $title in $((SECONDS-start))s"
}
python3.12 --version
python3.12 -m venv env
export PATH=$PWD/env/bin:$PATH
check 'locked Python browser dependencies' 'Successfully installed' \
  python -m pip --isolated install --disable-pip-version-check --no-cache-dir \
  --only-binary=:all: --require-hashes -r "$Q/community_reproduction/visitor-requirements.txt"
python -m playwright --version
export CRYPTOGENESIS_BUNDLED_LIBCRYPTO=$STOCK/candidate/lib/libcrypto.so.3
export CRYPTOGENESIS_LIBSODIUM=$STOCK/candidate/lib/libsodium.so.23
check 'fresh visitor policy and refusal cases' PASS node \
  "$DYNAMIC_MODULE_DIR/visitor_profile_test.mjs" "$STOCK/candidate/web/pq.js"
# Isolate the closed-database fixture from every other test and field import.
check 'guarded H2 to H4 / lost seat ACK / restart fence / witnesses' 'PASS GUARDED H2' \
  env LD_LIBRARY_PATH="$STOCK/candidate/lib" \
  PYTHONPATH="$STOCK/candidate/baseline:$Q/browser_visitor_field/disposable_db" \
  "$STOCK/python/bin/python3.12" -B "$Q/browser_visitor_field/test_guarded_h2_round.py"
for test in browser_visitor_field/test_stock_poll_response.py \
            browser_visitor_controls/test_h24_controls.py \
            browser_visitor_field/preprompt/test_readiness.py \
            browser_visitor_field/test_gateway_unit_plan.py \
            browser_visitor_field/test_owner_exchange.py \
            browser_visitor_field/test_h2_restore_readback.py \
            browser_visitor_edge/smoke.py \
            browser_visitor_service/test_operator_sponsor_handoff.py \
            browser_visitor_service/test_operator_sponsor_one_grant.py \
            browser_visitor_service/test_operator_grant_courier.py \
            browser_visitor_service/test_private_h2_h4_disposable.py; do
  marker=PASS
  if [[ $test == */test_owner_exchange.py || $test == */test_gateway_unit_plan.py ]]; then marker=OK; fi
  check "disposable $test" "$marker" env LD_LIBRARY_PATH="$STOCK/candidate/lib" \
    PYTHONPATH="$STOCK/candidate/baseline:$GRANTS_DIR:$ADAPTER_DIR:$Q/browser_visitor_field:$EDGE_SOURCE_DIR" \
    "$STOCK/python/bin/python3.12" -B "$Q/$test"
done
check 'EN fresh visitor / lost ACK / same ID in clean FR profile / 10000 TEST' \
  'Native audit: 4 certified heights, 1 grants, 1 settlement, native 3-of-4, 2 witnesses, 10,000 TEST conserved' \
  env TEST_SEND_LANGUAGE=en bash "$Q/browser_visitor_https/run.sh" private-minimal
check 'FR fresh visitor / signer-free HTTPS edge / grant and payment / H4' \
  'PASS: actual browser through exact hardened edge' \
  bash "$Q/browser_visitor_field/disposable_edge/run_browser_smoke.sh"

# Explicitly qualify the candidate's 25 TEST fixture without changing the guided 100 TEST journey.
check 'disposable 25 TEST edge offer / wrong grant and fee refusal' 'PASS: deterministic renderer' \
  env DISPOSABLE_STARTER_25=1 LD_LIBRARY_PATH="$STOCK/candidate/lib" \
  PYTHONPATH="$STOCK/candidate/baseline:$GRANTS_DIR:$ADAPTER_DIR:$Q/browser_visitor_field:$EDGE_SOURCE_DIR" \
  "$STOCK/python/bin/python3.12" -B "$Q/browser_visitor_edge/smoke.py"
# The native starter test reads exercise.mjs next to its Python entrypoint.
# Use the exact #297 browser subtree already authenticated/extracted by
# reproduce.sh. Keep both source checkouts untouched.
starter="$PWD/native-starter-fixture"
mkdir -m 700 "$starter"
legacy="$BASE_SOURCE_DIR/research/genesis_test/browser_return"
for module in exercise entrance journey local wallet ui_test; do
  install -m 600 "$legacy/$module.mjs" "$starter/$module.mjs"
done
install -m 600 "$ADAPTER_DIR/adapter.py" "$ADAPTER_DIR/test_fresh_adapter_native.py" "$ADAPTER_DIR/public_visitor_admission.py" "$ADAPTER_DIR/community_h5_policy.py" "$starter/"
check 'native 25 TEST starter / cap, reserve and exact-ID replay' 'PASS finite 25 TEST starter' \
  env LD_LIBRARY_PATH="$STOCK/candidate/lib" \
  PYTHONPATH="$STOCK/candidate/baseline:$GRANTS_DIR:$starter:$Q/browser_visitor_field:$EDGE_SOURCE_DIR" \
  "$STOCK/python/bin/python3.12" -B "$starter/test_fresh_adapter_native.py" "$STOCK/candidate/web"

# The guided overlay keeps the legacy 100 TEST recovery path. Its alternate exact edge is disposable only.
for lang in en fr; do
  check "guided mobile Chromium ($lang) / lost ACK / fresh profile / H4 / no resend" \
    'PASS guided lost ACK, exact receipt recovered, one grant POST and one payment POST' \
    env GUIDED_LOST_ACK=1 GUIDED_SEND_LANGUAGE="$lang" \
    bash "$Q/browser_visitor_field/guided/run_guided_smoke.sh"
done

check 'disposable browser 25 TEST / lost ACK / clean EN recovery / H4' \
  'PASS disposable browser 25 TEST, lost payment ACK, clean EN recovery and native H4 verification' \
  env DISPOSABLE_BROWSER_STARTER_25=1 bash "$Q/browser_visitor_field/disposable_edge/run_browser_smoke.sh"
check 'guided stock recovery / four stores / both ACKs lost / two tab closures' \
  'PASS exact grant and payment recovered with one POST each' \
  bash "$Q/browser_visitor_field/stock_recovery/run.sh"

check 'disposable public loopback / two visitors / grant race / native proofs and cache' \
  'PASS disposable public loopback: two bilingual wallets, exact native receipts, no duplicate, 10000 TEST' \
  env DISPOSABLE_PUBLIC_VISITOR_LOOPBACK=1 DISPOSABLE_VISITOR_GRANT_RACE=1 DISPOSABLE_VISITOR_CID_CACHE=1 \
  bash "$Q/browser_visitor_field/disposable_edge/run_browser_smoke.sh"

check 'bound H4 and peer receipts after witness renewal and restart' \
  'PASS disposable H4 and peer continuity' bash "$Q/community_reproduction/continuity.sh"

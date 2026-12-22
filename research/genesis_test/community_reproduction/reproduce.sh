#!/usr/bin/env bash
# Disposable TEST only. No operational mode and no private inputs.
set -euo pipefail
umask 077
ulimit -c 0
[[ $# == 0 && $(uname -sm) == 'Linux x86_64' ]]
root=$(git rev-parse --show-toplevel)
cd "$root"
test -z "$(git status --porcelain --untracked-files=normal)"
# Only fixed stage names and public checkout commitments reach the summary.
started=$SECONDS
stage_start=$started
stage=prerequisites
report() {
  printf '%s\n' "$1"
  if [[ ${GITHUB_ACTIONS:-} == true && -n ${GITHUB_STEP_SUMMARY:-} ]]; then
    printf '%s\n\n' "$1" >> "$GITHUB_STEP_SUMMARY"
  fi
}
finish_stage() {
  report "- $(date -u +%FT%TZ) $stage $1 ($((SECONDS-stage_start))s)"
}
advance() {
  finish_stage PASS
  stage=$1
  stage_start=$SECONDS
}
cleanup() {
  local rc=$?
  trap - EXIT
  if [[ -n $scratch ]]; then rm -rf -- "$scratch" || rc=1; fi
  if (( rc )); then finish_stage FAIL; else finish_stage PASS; fi
  report "Disposable only. Exit $rc after $((SECONDS-started))s. Field status unobserved."
  exit "$rc"
}
scratch=
trap cleanup EXIT
trap 'exit 1' HUP INT TERM
report "Disposable TEST · $(date -u +%FT%TZ) · commit $(git rev-parse HEAD) · tree $(git rev-parse 'HEAD^{tree}')"
# Include the exact fixture settings, dependency locks and runner recipe.
config=$(git ls-tree -r --full-tree HEAD | LC_ALL=C awk -F '\t' \
  '$2 == ".github/workflows/community-00001-reproduction.yml" || $2 ~ /^research\/genesis_test\/(community_reproduction\/|browser_return\/|browser_visitor_)/' | sha256sum)
report "Fixture input inventory SHA-256 ${config%% *}"
echo "Start UTC $(date -u +%FT%TZ) / Git tree $(git rev-parse 'HEAD^{tree}')"
echo "Checkout $(git rev-parse HEAD) / $(node --version) / $(gh --version | head -1)"
for tool in python3 python3.12 npm certutil openssl gh node; do
  command -v "$tool" >/dev/null || { echo "Missing prerequisite $tool"; exit 1; }
done
python3.12 --version
[[ $(node --version) == v24.24.0 ]]
help=$(gh attestation verify --help) || { echo "Use gh 2.106.0 or compatible"; exit 1; }
for flag in --signer-workflow --source-digest --source-ref --deny-self-hosted-runners; do
  [[ "$help" == *"$flag"* ]] || { echo "Missing gh support for $flag"; exit 1; }
done
repo=MontrealAI/CRYPTOGENESIS
release=community-00001-test-b1fe8530f7ee
source=b1fe8530f7eef851bd5a357429ed060aa12da6da
outer=community-00001-TEST.tar
inner=sovereign-validator-TEST.tar.gz
tmp=$(mktemp -d)
scratch=$tmp
advance 'release download and both publisher attestations'
cd "$tmp"
gh release download "$release" -R "$repo" -p "$outer" -p "$inner"
sha256sum -c <<'PINS'
69f116de1b1074b375feb47b5bb2b069e3a868fdca39e30756b659be6fcaf2ef  community-00001-TEST.tar
a46cd79931027cbcff6e66806cf6071e1d745dd64dcdc06fb74480bd5df6ec33  sovereign-validator-TEST.tar.gz
PINS
for archive in "$inner" "$outer"; do
  gh attestation verify "$archive" -R "$repo" \
    --signer-workflow "$repo/.github/workflows/v333-public-input-qualification.yml" \
    --source-digest "$source" --source-ref refs/heads/test/v333-operational-publisher \
    --deny-self-hosted-runners
done
unset GH_TOKEN GITHUB_TOKEN
echo 'PASS both publisher attestations'
advance 'nested archives and inactive inventory'
tar -xOf "$outer" "$inner" | cmp - "$inner"
tar xf "$outer" --no-same-owner SOFTWARE.json adapters/trial_grants.py site/community
tar xzf "$inner" --no-same-owner
stock=$tmp/SOVEREIGN-Validator-TEST
manifest=37f2353edfda06836a31ecbe85010a95e59892dd131a18ef1edb5b5642a15626
sha256sum -c <<PINS
5b5a160ffc44413e89f9ba9fcd07f24a8fb565f25ec516f7de024aaa8c91898b  SOFTWARE.json
e5013e7beeaa49094a445b4578f1c47943656e110fdf7f138709978b7719796b  adapters/trial_grants.py
$manifest  SOVEREIGN-Validator-TEST/MANIFEST.json
b5209a94c06ecdffb3b46e02cda4b23f089c0a4d79c3eaaa8c77213ce9803984  SOVEREIGN-Validator-TEST/candidate/runtime.json
a6420012a483678f59ff33f634c95014a092a31569602425834d9eae6e98d8f1  SOVEREIGN-Validator-TEST/DEPENDENCIES.json
4be250e6778d3de2a6b090a9a3cb01ad7761de5d8f8f0031f1317cd6c5f5c380  SOVEREIGN-Validator-TEST/candidate/web/core.zip
be434653832542e15b488c373112c2d26d7c4820a474124ef771e9e8792e738f  SOVEREIGN-Validator-TEST/candidate/web/pq.js
279f547a798cff51b9d24e4f8e7c1553e648f82e759ab80f5c1d8631e7721b01  SOVEREIGN-Validator-TEST/candidate/web/worker.js
d74455537cf926dfe975f53113b992e99c90f44ee765529fdc9428d352b21658  SOVEREIGN-Validator-TEST/candidate/web/port.py
7cce1c07999eddbeaa7abc028fcd18d8eff0f22934a650cebddd4d8457502e19  SOVEREIGN-Validator-TEST/candidate/web/field.py
PINS
(cd "$stock"; env -i PATH=/usr/bin:/bin ./python/bin/python3.12 -ISB verify.py "$manifest") > verified.json
python3 -ISB - <<'PY'
import json
v = json.load(open("verified.json"))
s = json.load(open("SOFTWARE.json"))
if (v.get("activation") is not False or v.get("authority") is not False
    or (v["status"], v["modules"], v["verified_files"], v["loaded"], v["runtime"])
    != ("verified", 770, 1448, 42, s["runtime"])):
    raise SystemExit("Unexpected installed inventory or authority")
print("PASS inactive 770 modules / 1448 files / 42 loaded")
PY

advance 'pending grant / genuine native composite tip / four disposable SSH seats'
env -i PATH="$PATH" HOME="$tmp" TMPDIR="$tmp" bash \
  "$root/research/genesis_test/browser_visitor_field/qualify_pending.sh" "$stock" \
  > "$tmp/pending-qualification.log" 2>&1 || {
    failed=pending-startup
    for phase in stock-isolated-startup pending-guard-unit-tests native-composite-tip four-loopback-ssh-seats; do
      if grep -Fxq "PENDING_STAGE $phase" "$tmp/pending-qualification.log"; then failed=$phase; fi
    done
    printf 'Pending qualification failed at %s. Private fixture diagnostics suppressed.\n' "$failed"
    exit 1
  }
grep -F 'PASS genuine disposable native H2 composite tip' "$tmp/pending-qualification.log"
grep -F 'PASS four independent host-key-pinned local SSH' "$tmp/pending-qualification.log"
grep -F 'zero cold re-admits' "$tmp/pending-qualification.log"
advance 'original Git objects and browser core'
# Use the immutable pre-browser regression independently of the PR branch name.
ref=92a843838ae37264a742b490461d5cfd46fef15e
path=research/genesis_test/browser_return
git init -q fixture
git -C fixture remote add origin "https://github.com/$repo.git"
original=f1451c5747db481977bc0b1bf2aac89130108ad7
git -C fixture fetch -q --filter=blob:none --depth=1 --no-tags origin "$ref" "$original"
python3 -ISB "$root/research/genesis_test/community_reproduction/verify_stock.py" fixture "$stock"
echo "Authenticated and compared UTC $(date -u +%FT%TZ)"
test "$(git -C fixture rev-parse "$ref:$path")" = 7a2fa3a94ec4f6393397d633792e42ffdcc69a4e
git -C fixture archive "$ref" "$path" | tar xf -
here=$tmp/$path
advance 'native fixture and simulated DOM'
python3 -ISB "$here/stage_ui.py" site/community "$stock" closed
node --check closed/verify.js
env -i PATH="$PATH" HOME="$tmp" TMPDIR="$tmp" LD_LIBRARY_PATH="$stock/candidate/lib" \
  CRYPTOGENESIS_BUNDLED_LIBCRYPTO="$stock/candidate/lib/libcrypto.so.3" \
  CRYPTOGENESIS_LIBSODIUM="$stock/candidate/lib/libsodium.so.23" \
  PYTHONPATH="$stock/candidate/baseline:$tmp/adapters" \
  "$stock/python/bin/python3.12" -B "$here/exercise.py" "$stock/candidate/web" \
  > result 2>&1 || { echo 'FAIL disposable native rehearsal (private diagnostics suppressed)'; exit 1; }
grep -q '^PASS disposable native TEST .*supply 10000' result
echo 'PASS simulated DOM / native TEST / 2 grants / 7 then 5 / 70 and 112 / 10000'

# Current PR/merge checkout. Failure or an absent browser is a failed job.
echo "Running checked-out wallet with a fresh disposable history UTC $(date -u +%FT%TZ)"
advance 'two-wallet HTTPS'
bash "$root/$path/https/run.sh"

# Reuse only authenticated inputs and the browser executable, never a wallet/profile.
advance 'visitor controls and EN FR guided HTTPS'
env -i PATH="$PATH" bash "$root/research/genesis_test/community_reproduction/visitor.sh"
echo "Complete UTC $(date -u +%FT%TZ)"

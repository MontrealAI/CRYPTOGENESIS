# One-host TEST room · private commissioning

This branch connects the English and French browser wallet and no-account watcher to the restartable TEST service through a separate HTTP process. The relay has no vote, wallet seed or validator profile. The original five-block public room stays [read-only](../community/README.md). The origin here is loopback only. No public community invitation.

**Qualification privée sur un seul hôte.** Le portefeuille et le suivi en direct utilisent un relais local distinct du service de signature. Les reçus restent vérifiables après une interruption. Les unités TEST sont sans valeur. La chaîne publique historique de cinq blocs reste en lecture seule.

## Boundaries

* The immutable session commits to the first certified root, chain ID, witness policy and origin. Its digest is independent of the relay's renewable access time. The gateway issues short leases only with a recent signer heartbeat, an unexpired checkpoint and all three active seats of this four-seat roster. A silent publisher goes stale within 45 seconds. There is no start signal, demo timer or 40-block check. The manifest and message sizes are still bounded. A synthetic 129-entry HTTP test exercises the transport only.
* The browser verifies the exact witness signatures, chain, policy, issuance, expiry, monotonicity, state commitment, height and tip of a detached renewal against independently executed history. A newer issuance leaves the signed block and all receipt CIDs unchanged. A renewal for a different tip cannot extend access. The relay's own clock cannot authorize a signature.
* The signer writes a keyless projection to out and accepts one canonical envelope at a time from in. Only a successful queue acknowledgement or an existing ID triggers pending tracking in the wallet. Preserve the original body ID for grants and the signed transaction ID for payments. Do not blindly retry on ambiguous delivery. The signer independently checks admission and full native replay. The wallet and watcher reconstruct the proof before showing a final state.
* The guided Job fields cover commission, submission, review, acceptance and settlement. The wallet hashes local criteria, work references and verdict text with the native dual commitment function. Participants must share work privately. A quote carries no state effect. Arbitrary contracts, governance controls, validator replacement, disputes and refunds are unavailable here. Keep the service private until ordinary work and its failure paths are qualified end to end. The preset Job uses synthetic role fixtures.
* See the [native pins](../restart/evidence/r4/native-pins.json), [signer manifest](evidence/idle.json), [participant manifest](evidence/client.json) and [earlier runbook](../restart/OPERATIONS.md). The idle kit omits a redundant SQLite snapshot after the read-only ping. The pre-call journal check remains and state-changing calls still save. The new Chromium configuration limits disk cache and uses the size-optimized JavaScript engine without Wasm tier-up. These changes do not establish the cause of a browser crash.

## Reproduce in an isolated directory

Run from the live directory with the pinned [base assets](../README.md), Python 3.12, Wasmtime 51.0.0, Playwright 1.62.0, aiohttp 3.14.5 and an absolute CHROMIUM executable. The observed desktop engine was 158.0.8127.0. Use a dedicated machine with adequate memory and private disk. Never point a fixture at an existing community directory. Each explicit commission creates a separate test identity. Only resume is used at boot.

~~~sh
set -eu
umask 077
export PYTHONPATH="$PWD:$PWD/..:$PWD/../../web:$(git rev-parse --show-toplevel)"
D=$(mktemp -d)
python standing/assemble.py "$D/base"
python restart/prepare_idle.py "$D/base" "$D/kit" > "$D/kit.json"
cmp continuous/evidence/idle.json "$D/kit.json"
python continuous/assemble_room.py "$D/base" "$D/site"
cmp continuous/evidence/client.json "$D/site/build.json"
(cd continuous && python -m unittest test_gateway test_exchange)
(cd restart && python -m unittest test_restart test_service test_intake)
python continuous/verify.py | cmp - continuous/evidence/extension.json
mkdir -p "$D/spool/in" "$D/spool/out"
python restart/service.py commission "$D/kit" "$D/state" "$CHROMIUM"
python restart/service.py finish-fixture "$D/kit" "$D/state" "$CHROMIUM"
python -u restart/service.py resume "$D/kit" "$D/state" "$CHROMIUM" --exchange "$D/spool" &
signer=$!
until test -s "$D/spool/out/feed"; do kill -0 "$signer"; sleep 2; done
python -u continuous/restart_check.py "$D/site/client" "$D/spool" "$CHROMIUM" "$D/kit" "$D/state" "$D/control"
wait "$signer"
python restart/service.py verify "$D/kit" "$D/state" "$CHROMIUM"
python restart/audit_service.py "$D/state/reader.json"
~~~

The test supervisor starts a loopback relay at port 8764 with a 20-second access lease, checks that the first expiry passes without a reload, takes the watcher offline for two actions, checks payment and backup, then closes the relay. It requests an orderly signing stop and checks the authenticated checkpoint against the last published root before reopening the service. The fresh wallet context imports the encrypted backup in French, verifies the old payment and attempts a second payment. No private export is written to the evidence directory. The test description is an acceptance procedure. Consult the observed results before assuming a pass.

## Isolated boot layout

The two sample units are alternatives to the earlier private fixture unit. Do not enable two signers for one identity. Use the read-only paths under /opt/join-test from the earlier runbook. Install the participant client separately from the signer kit. The signer owns /var/lib/join-test with mode 0700. The spool under /var/lib/join-room must be outside both the served directory and the private volume. Precreate its out directory owned by join-test with group join-room and mode 2750. Precreate in owned by join-test with group join-room and mode 2770. Grant join-test supplementary membership in join-room. Keep the parent writable only by the administrator. The relay may read out and write in. It must never mount the signer state. Ensure the first commission and projection are complete before enabling boot. The qualification harness uses a single OS account, so cross-account isolation requires a separate installation test.

~~~sh
systemd-analyze verify ./continuous/join-room-signer.service ./continuous/join-room.service
~~~

The signer uses a private network namespace. The relay binds only to loopback. A graceful stop drains every seat and closes browsers before recording a clean marker. A STOP file inside the signing directory is an administrative pause. Remove it only after checking the clean handoff. If a browser dies, leave the active marker untouched, verify the public projection separately and keep writes closed. A copied profile, rollback of an entire disk, power failure and loss of the host are outside this recovery boundary.

## Public commissioning

This build rejects external origins. An authorized always-on runtime with a provider-enforced C$0 ceiling and independent proof retention is still required. Before public admission, qualify the HTTPS origin and broker, service isolation, real boot, resource limits, finite grant policy, provider failover, physical cellular restore, recovery under load and long-idle renewal. Keep every prior receipt route and its own genesis digest unchanged. The existing Pages entry must remain read-only pending those checks.

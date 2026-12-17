# SOVEREIGN Ω ∞ · Keep Verify responsive during renewal

**Private TEST, HOLD.** [#184 operating decision](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7781712370) · [#188 historical evidence](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7781702101). This is an unsigned wallet revision for review. No public endpoint, accepted placement, signer operation, or deployment.

**Essai privé, ouverture suspendue.** Pendant le renouvellement, le portefeuille conserve le reçu choisi au premier appui sur Vérifier. Il ne met aucun paiement en file. Le solde reste masqué sans état actuel vérifié. Les essais utilisent des preuves historiques. Ils ne qualifient ni un iPhone ni la perte physique d’un hôte.

## What failed

The timer in phone.js set busy before awaiting the wallet lock and feed. Both Verify and Verify receipt could remain enabled. Their handler returned immediately when busy. A user could therefore see the finalized payment, click Verify once and wait indefinitely for a link, without any receipt read. This also happens with English controls. The earlier integration1 run did not record the exact timer ordering. The race reproduces its symptom, without establishing what happened at that instant.

[prepare.py](prepare.py) binds to the exact [two-front client](../fronts) from 409fe81008e34e6927212f0b738785fe28d1936b. Only web/phone.js changes among the listed files. Renewal pauses the spending view and redraws immediately. The first verification request during renewal freezes a public receipt selection, disables repeated requests and runs the normal independent verifier when renewal finishes, including on a failed feed. An action arriving while a foreground operation runs cannot enqueue a transfer. The existing native worker still has to authenticate the requested chain, ancestry, quorum, settlement and original prefix. The earlier read-only session and link corrections are included. Receipt verification never restores a current balance. No change to signer authority, relay or admission.

## Reproduce offline

Use the exact [integration1 input](../stream/evidence/ZIP.sha256), the existing two-front builder and the pinned Debian Chromium. Run as a non-root test user in a fresh private directory. Python 3.12.16, cryptography 50.0.0, Playwright 1.62.0, Chromium 158.0.8127.0 (SHA-256 78af8b346e62fd075f14f898754c867a217302095cac0efb5560f9307aff3121). The directory signing key is transient and only signs mocked localhost routes. No live system or account is needed.

~~~sh
set -eu
umask 077
export PYTHONDONTWRITEBYTECODE=1
T=$(mktemp -d)
python ../fronts/prepare.py "$INTEGRATION1_ZIP" "$T/base"
cmp "$T/base/FRONTS.json" ../fronts/evidence/FRONTS.json
python prepare.py "$T/base" "$T/app"
cmp "$T/app/FRONTS.json" evidence/FRONTS.json
python bind.py "$T/app" "$T/controls" > "$T/controls.json"
cmp "$T/controls.json" evidence/bound.json
python test_controls.py "$T/base" -v
python regression.py "$CHROMIUM" "$T/base"
~~~

[Application manifest](evidence/FRONTS.json) SHA-256 **9708a7f6139b7a85336398128e6fc6f440af06615f98d5c85b0e4968f3bfae6e**. Authenticate this digest and the review revision independently. Use the outer FRONTS.json. The nested BUILD.json records the older input. [Bound controls](evidence/bound.json) are separate copies of the private gap and exclusive-inbox helpers, pinned to the corrected app. Binding does not start them. The two-front runner still uses the lab edge. Never combine the gap harness's synthetic staging mailbox with field intake. A field installation needs a single genuinely exclusive admission path across gateways and active verification of its ownership. Do not reuse the previous closed room or its journals for a new trial.

[Regression observations](evidence/taps.jsonl) use the active wallet view with a public historical activity row supplied by the test, no unlocked wallet and all requests intercepted. The real renewal callback waits for an unavailable feed. The test clicks during that wait, observes the button state, changes the displayed activity and releases the feed. The original returned with zero manifest reads. The corrected version verified one exact manifest with the real browser worker, while Pay was disabled and the balance unavailable. The French second-origin case has one unavailable first route and one successful manifest read. An early test counter included the failed route. The final assertion requires the precise route sequence. A changed receipt byte also failed verification. There were zero POSTs. The first two rows use the earlier h13 history with the original h11 payment. Reproduce those rows only if the original public objects were retained by adding the extracted integration1 directory and the public proof directory to the last command. The remaining rows use the [committed h11 archive](../beacon/evidence/h11.json.xz) and h10 payment.

## Operator sizing and qualification

Use the [existing reservation](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7779169929) for host B. Minimum tested restart configuration is Debian 13 amd64, 4 vCPUs, 8 GiB assigned RAM and ≥12 GiB encrypted persistent disk with ≥8 GiB free before install. Three seats on B can cover loss of A only. Failure of B pauses finality. A separate signer-free provider C must retain all proofs. Confirm unattended restart, custody, time synchronization, alternate HTTPS and discovery and enforceable zero incremental costs including storage and traffic.

Run `python capacity.py "$VOLUME"` on the selected guest before installation and at each phase boundary. Use `--seconds 3600` during a measured load window. It reads filesystem counters without reading wallet or journal contents. It reports available memory, visible cgroup v2 limits, CPU ceiling and net filesystem growth. Hidden hypervisor quotas need administrator confirmation. Compare before and after on a dedicated volume. Rates include unrelated activity on a shared volume. No sample grants authority or establishes sustainable throughput.

| Private harness | Minimum available at that phase |
| --- | ---: |
| Three-wallet overlap, two origins | 4,194,304 KiB |
| Subsequent gap, one wallet at a time | 3,473,408 KiB |
| Older integration1 with extra viewer | 5,767,168 KiB |

These are distinct preflight floors. Keep physical browsers off the signer host and measure the installed combination. [Offline checks](evidence/controls.txt) cover exact boundaries, resource limits, reproducibility, wrong builds and changed files. No target-host sizing result is available.

**Continuity boundary.** The [515-block archive](../stream/generate.py) used transient fixture validators and preserved proofs only. Preserve the original archive and receipts for both cold transport checks. There is no retained quorum to authorize block 516 from those proofs. Demonstrate an actual fresh extension separately on a durable, authorized field history at or beyond h515 with its own original chain identity, latest journals and quorum. Never reconstruct a signer from an archive. The legacy browser feed still has a 512-entry ceiling. Do not transfer results between histories or treat historical sync as live payment eligibility.

No full two-route payment retest of these new bytes, independent review, package signing, physical host outage, iPhone, desktop or next-day acceptance. Keep payments closed pending their field results. Jobs, Compute, governance and LEGACY remain separate.

## Distribution boundary

The [existing operator verifier](../../commission/distribution/README.md) from 84bc2d086a6cb31246daec0b69985d44e622b248 must reject this wallet under beacon1. Run `node compatibility.mjs "$T/base" "$T/app"` with Node 24.24.0. The original 30 assets matched. Substitution of either the changed app or its new inventory was [refused](evidence/compatibility.txt). Do not overwrite the original profile or reuse any prior approval. A reviewed successor needs its own authenticated statement and installation check. The current app is unsigned.

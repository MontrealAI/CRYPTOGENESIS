# Community payments · private TEST only

**Public opening on hold.** [Hosting and custody decision](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7778837261). This laboratory starts a new isolated fixture for each trial. Never point it at an existing service or copy a profile. The production and founding decisions are independent.

**Ouverture publique suspendue.** Essais locaux sur une seule machine. Chaque essai crée une chaîne TEST distincte et sans valeur. Ne réutilisez jamais un disque de signature. Le réseau public exige encore trois signataires survivants, un historique complet conservé ailleurs et une vérification sur les appareils physiques.

## Changes under test

[The downloaded Debian kit](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/join1-demo-test-v0.1.0-pre.1) has one intake slot. In the [two-wallet control](evidence/baseline.txt), one grant returned 200. The other returned 429. The wallet had persisted its sent flag before the response and could only look up an unaccepted ID. Competing grants also share the sponsor nonce.

The candidate obtains a short, single-use turn **before** signing. It waits through a busy slot, refreshes verified state, then signs. It never automatically resends an ambiguous submission. The relay serializes turns and accepts only TEST account sponsorship and transfers. A turn does not authorize funds. Native admission and certificate verification remain in force. Abandoned turns expire. This single-process mutex does not coordinate independent gateways, provide fair scheduling or prevent public resource exhaustion. An ambiguous result still needs lookup. A public design needs a common admission authority behind the replaceable transports.

The viewer disables Join immediately on feed failure. It retains a fully checked stream in memory only across a failed feed read. It checks prefix commitments, certificates, the new feed and witness renewal before reconnecting. Verification errors still discard the worker. The latest verified wallet height stays visible. Historical proofs do not imply a current balance. Cold recovery still replays the whole prefix.

## Reproduce on a disposable Debian 13 amd64 machine

Use the base packages from START-HERE plus jq, curl and Python venv. Use a machine with enough headroom for four browser contexts and the signer. The launcher checks available host RAM as a precaution. A tighter cgroup also needs separate capacity checks. Run one trial at a time and leave port 8765 free. Do not change any system trust store. Compare the five downloads against the [independent digest record](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7777454267) before unpacking. Run from this directory with ASSETS pointing to them.

~~~bash
set -eu
umask 077
echo "440958b63e6bb876e781b509960879afeda3e4968e8db0579c24b91fdedb292c  $ASSETS/SHA256SUMS" | sha256sum -c -
(cd "$ASSETS" && sha256sum -c SHA256SUMS)
D=$(mktemp -d)
tar -xzf "$ASSETS/Private-Linux-amd64.tar.gz" -C "$D"
K=$D/private
unzip -q "$ASSETS/Website.zip" -d "$K/client"
(cd "$K" && sha256sum --quiet -c CONTENTS.sha256)
L=$K/repo/research/genesis_test/join/native/multiuser/live
KIT="$K" PYTHONPATH="$K/lib:$K/repo:$L:$L/continuous:$L/restart" /usr/bin/python3 -B -m unittest -v test_admission
PYTHONPATH="$K/lib" /usr/bin/python3 -B app_digest.py "$ASSETS" "$K/client" > "$D/site.json"
cmp "$D/site.json" evidence/site.json
bash trial.sh "$K" baseline
bash trial.sh "$K" candidate
bash trial.sh "$K" gap
~~~

The app digest commits to the sorted JSON map of relative file names and SHA-256 values, with compact separators. The in-memory changes apply to three files. The release remains intact. This provides an independent operator check. Automatic browser authentication of the served code and chain still needs an approved independent trust anchor. Do not use a website's own report as that anchor.

**Gap trial.** The relay has its own local input slot ahead of signer admission. Hold the second payment there after the wallet displays Pending. The harness drains the three active seats with an empty signer inbox. It requires a clean checkpoint, zero online seats, refusal of new turns and successful verification of the prior receipt in a new French browser context. It then verifies the same checkpoint, reopens the original journals, checks the complete prefix and forwards the unchanged signed envelope once. A pending relay offer and an empty signer inbox are different observations. This deterministic interruption tests orderly loss of all seats before admission. Abrupt power failure during consensus, an independent surviving site and unattended operation overnight remain open.

Keep each printed private directory protected. On an error retain outstanding requests, disks and journals. Never delete safety markers or promote a replica to a signer. No password, wallet backup, TEST account inventory, profile or provider address belongs in a public issue.

## Keyless checks

With FIRST and LAST independently pinned to the first and final root CIDs of **one** trial, run the following against its stopped public projection. The new output directory must not exist yet. The narrow audit expects only this trial's grants and Bob payments.

~~~bash
bash audit.sh "$K" "$TRIAL/spool/out" "$FIRST" "$LAST" "$D/copy" > "$D/original.json"
bash audit.sh "$K" "$D/copy" "$FIRST" "$LAST" > "$D/replay.json"
cmp "$D/original.json" "$D/replay.json"
~~~

For the [synthetic LEGACY archive](https://github.com/MontrealAI/CRYPTOGENESIS/blob/50544035a96c7fbf922aba4c979c1c7555290e68/research/genesis_test/join/native/multiuser/live/continuous/mesh/legacy/evidence/history.json.xz) and the privately retained [27-block control](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7754193865), run the following in the full #200 checkout. Archive digests are fixed in histories.py. The isolated Python worker ignores PYTHONPATH. The helper registers the kit's Wasmtime 51.0.0 inside a temporary venv with no network install.

~~~bash
bash histories.sh "$K" "$LEGACY_XZ" "$JOURNEY_ZIP" > "$D/histories.txt"
cmp "$D/histories.txt" evidence/histories.txt
~~~

These are separate closed histories. Native replay checks recorded effects. It cannot establish browser execution parity, continuing freshness, external custody or physical restore. The synthetic claim conveys no actual entitlement. Keep Jobs, arbitrary execution, governance and recognition closed to public writes.

## Observations · 16 December 2026

| Check | Private evidence |
|---|---|
| Overlap at [5066648](https://github.com/MontrealAI/CRYPTOGENESIS/commit/5066648a67d67608af6b24efa1a2e61ac76d8574) | [Trace](evidence/overlap.txt) and [29-object replay](evidence/overlap.json). Three 100 TEST credits. Payments 5, 6, 7 plus 9 each. Six identical retries returned known IDs. Final balances 86, 85, 84. The viewer recovered from 4 to 7 with 11 successful proof reads and no navigation. Three journals and zero outstanding. |
| Quorum loss at [e2022dd](https://github.com/MontrealAI/CRYPTOGENESIS/commit/e2022dd86961b2bba5566af909c8acd24b43558d) | [Trace](evidence/gap.txt) and [17-object replay](evidence/gap.json). Check out that exact commit to use [these hashes](evidence/gap-build.sha256). Zero seats, 503 on new intake, old proof verified in French, one payment on return, final balance 70. |
| Historical controls | [Raw replay summary](evidence/histories.txt). Two settled Jobs. Worker cancellation returned 4 at height 23. A separate timeout refund remains unqualified. Synthetic balances 100, 107, 93 on the LEGACY history. |
| Scope | Linux processes, bundled Chromium 158.0.8127.0, separate contexts, one administrator, self-signed loopback HTTPS. No independent site, public endpoint, real user, Mac or iPhone, physical loss, overnight readback or public write authority. |

The first exploratory seven-block run certified all six transactions. During that run another software-emulated Debian guest on the same development machine exited with status 137 during memory pressure. Its disk was left offline. Editing the launcher while it ran caused a shell parsing failure after the browser assertions. Its exit trap verified the checkpoint, but the run is excluded. The recorded overlap run used unchanged sources through a successful exit. No use of the original failed Ubuntu disk.

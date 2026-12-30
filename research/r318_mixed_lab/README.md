# R3.18 · Mixed constitutional/native execution laboratory

**Status: research only. No commissioning or financial authority.** This isolated, disposable experiment tests the integration boundary between the R3.18 operating ledger and native programmable execution. It neither modifies nor replaces LIGHT, TEST-Y H15, RC9, a protected release, or the constitutional text. It requires the exact private R3.18 review archive; the audit authenticates all 210 clauses, 34 schedules and 163 cases without treating them as accepted.

The previous R3.18 research engine accepts only the isolated operating decision envelope; the stock native ledger requires four or seven Governors in Genesis. The combined lab uses a separate signed instrument, a unique network identity, zero Governors, 1 billion valueless TEST with five constitutional allocations, the original native dual-PQ verifier, and R3.18 decisions alongside native registration, payment and strict v4 Wasm execution. The normal ledger admission behavior remains unchanged; a narrow hook in a **copied, hash-pinned** core is selected only by the experimental subclass. No existing chain is admitted.

The test funds ordinary users through a personal-owner payment and sponsored enrollment, executes two participant transfers and seven fungible token/NFT operations, rejects duplicate payments, direct reserve debits, missing key proof, current/prospective office names, common keys, incomplete certificates and tampered origins. It proves retirement of founding authority when the first four Governors are constituted and resumes native payments after the change. It then replays every block from the same origin.

## Reproduce offline

Use the exact public base commit, Python 3.12, OpenSSL 3.5 with matching libcrypto, libsodium, Node 24, and the hash-pinned dependency inventory at `research/genesis_test/constitutional_testnet/compute/fork-linux-x64.txt`. Install dependencies in a disposable venv from trusted wheels using the existing `--require-hashes --no-deps` procedure. No secrets or credentials are needed.

```sh
umask 077
export CRYPTOGENESIS_BUNDLED_LIBCRYPTO=/usr/lib/x86_64-linux-gnu/libcrypto.so.3
BOX=$(mktemp -d)
python -B research/r318_mixed_lab/prepare.py --review "$REVIEW" --runtime "$BOX/runtime"
python -B "$BOX/runtime/mixed_r318.py" "$BOX/history" "$BOX/runtime/private-source/R3.18-source-commitments.json"
```

Record the origin, final height and terminal pin via a separately trusted route. Use a fresh process to replay:

```sh
python -B "$BOX/runtime/verify.py" "$BOX/history" "$BOX/runtime/private-source/R3.18-source-commitments.json" \
    --origin "$ORIGIN" --height "$HEIGHT" --tip "$TIP"
```

Keep the private review, derived runtime and generated histories outside Git. The shared local experiment uses synthetic identities, calendar and independent-evidence fixtures, not real institutional consent. Native transaction families are deliberately restricted to the coverage under study. The lab does not implement independent validator replacement, full governance-native interoperability, continuous field operation, production financial rules, Osaka admission, custody recovery across separately administered hosts or public browser enrollment. General account rotation and recovery, native fee sponsorship and independent round/witness network transport are not newly qualified by this lab. A direct certificate is not proof of independently operated consensus. All 163 full operational dispositions remain HOLD. No C$ expenditure or infrastructure mutation.

## Français

**Recherche uniquement.** L'essai isolé associe le moteur de gouvernance R3.18 à l'inscription, aux paiements et à l'exécution programmable natifs, avec zéro gouverneur à la Genèse et un milliard de TEST sans valeur. Il vérifie la conservation monétaire, le transfert des pouvoirs à la première instance des gouverneurs et les refus de sécurité, puis rejoue l'historique complet. Aucun réseau existant, document constitutionnel, actif SOV ou logiciel protégé n'est modifié. La garde indépendante, la conformité à la production et l'acceptation opérationnelle restent à démontrer.

## Multi-process loopback transport qualification

The next research exercise uses four distinct validator processes, three distinct checkpoint witness processes, seven independently persisted native Store databases, loopback-only authenticated process transport, authenticated origin and a separate genesis-validator-signed checkpoint roster. The coordinator requests only a specific proposal vote or the current fully certified checkpoint. Each validator independently validates the proposal, persists its exact signed lock before responding, and validates the complete certificate before committing. Each witness independently replays the native certificate and signs the exact origin/roster/height/tip/state commitment. It cannot sign a claim differing from its local head.

Run in the same newly prepared runtime with a different empty history directory:

```sh
python -B "$BOX/runtime/transport_lab.py" run "$BOX/network-history" "$BOX/runtime/private-source/R3.18-source-commitments.json"
```

Verify the signed native history and witness records in a detached process using separately authenticated origin, tip, height and roster pins:

```sh
python -B "$BOX/runtime/transport_lab.py" verify "$BOX/network-history" "$BOX/runtime/private-source/R3.18-source-commitments.json" \
    --origin "$ORIGIN" --tip "$TIP" --height "$HEIGHT" --roster-pin "$ROSTER_PIN"
```

This is **local direct-quorum research**, not an independently administered network or BFT view-change qualification. All seven keys are generated by one disposable common controller for the experiment. The checkpoint roster is separately signed by the enrolled genesis validators, proof-of-possession checked, and pinned on readback; it is not part of the native consensus state, nor is it an independently authorized constitutional reviewer body. Its keys are distinct at enrollment, but permanent consensus-enforced witness-role key reservation and lawful successor admission are not established. Process-local durable locks do not fence cloned signers on other hosts. The experiment has no production signing authority, public listener, independent custody, replacement procedure or operatively adopted Constitution. Keep all generated evidence local; publish only bounded, verified aggregate findings.

## Separately identified account recovery and checkpoint-key reservation profile

A distinct new signed origin adds three checkpoint policy identities to the state commitment, requires dual-PQ proof of possession for each, and reserves their keys in the shared constitutional retired/used-key registry. Ordinary participant recovery is admitted through the native credential transition only: prepare an independent dual-family recovery policy with possession proof; recover with the prepared policy and possession proof of the replacement; invalidate the old spending credentials and consume the prepared recovery policy; verify unchanged ownership and balance and original payment receipt. A current owner may rotate a credential while retaining an unaffected active family for the same role. Former keys and keys bound to Founder, checkpoint and other roles cannot re-enter through this route. Native credential updates cannot mutate the five constitutional allocation accounts or fee account.

```sh
python -B "$BOX/runtime/recovery_profile.py" "$BOX/recovery-history" "$BOX/runtime/private-source/R3.18-source-commitments.json"
python -B "$BOX/runtime/verify_recovery.py" "$BOX/recovery-history" "$BOX/runtime/private-source/R3.18-source-commitments.json" \
    --origin "$RECOVERY_ORIGIN" --height "$RECOVERY_HEIGHT" --tip "$RECOVERY_TIP"
```

This is a separate origin and separately pinned adapter, not a transition or reconstruction of the first mixed origin. It does not prove physical credential loss, independent recovery custody, independent reviewer or witness admission, remote signer fencing, in-field authority or live operation. The previous transport experiment is intentionally preserved separately; integration of its network transport with this stronger credential policy is a next engineering checkpoint, not an accepted result. No real SOV or protected history changes.

## Composed single-origin transport, checkpoint freshness and recovery

A third, separately source-bound disposable origin composes the previous two labs. Four validator processes and three checkpoint processes verify the same native history with consensus-state checkpoint identities and proof of possession, shared cross-role key reservation, durable votes, historical checkpoint signatures, nonce-bound current-head responses, and participant credential recovery on the **same** chain. The distinct adapter binds the prior recovery and transport source pins.

```sh
python -B "$BOX/runtime/composed_lab.py" run "$BOX/composed-history" "$BOX/runtime/private-source/R3.18-source-commitments.json"
python -B "$BOX/runtime/verify_composed.py" "$BOX/composed-history" "$BOX/runtime/private-source/R3.18-source-commitments.json" \
    --origin "$COMPOSED_ORIGIN" --height "$COMPOSED_HEIGHT" --tip "$COMPOSED_TIP" --roster-pin "$COMPOSED_ROSTER_PIN"
```

The detached verifier validates the exact chain and challenge history and refuses five altered fixtures. A fresh challenge establishes two enrolled checkpoint witnesses signed the supplied nonce for the certified head that they saw, not reliable global newest-head knowledge, a guarantee of future availability, trusted wall-clock liveness or independent administration. Challenge and vote persistence remain local common-controller evidence, not remote clone exclusion.

The stock legacy validator membership transition is not admissible as an R3.18 institutional authorization. A lawful, separately source-bound membership transition requires distinct applicable constitutional approval, incoming qualification/consent/possession and independently fenced old-signer exclusion. These remain HOLD, together with production parity and actual field acceptance. This work does not alter any previous origin, protected release, private evidence, monetary allocation or AWS resource.

## Ordinary voluntary Class-C validator handoff (separate origin)

This fourth extension admits only a voluntary one-for-one substitution after ordinary governance exists, under a **source-bound experimental rule** based on R3.18 §§8.2–8.5, 9.1–9.4 and 17.3. It verifies distinct Founder assent, eligible Governor quorum, disinterested reviewer quorum, affected operator approval, outgoing voluntary consent and incoming consent and dual-family possession against the exact certified predecessor. It does not supply real institutional consent or proof of independent control. No founding substitute, compulsory removal or legacy approval bypass is admitted.

```sh
python -B "$BOX/runtime/membership_lab.py" run "$BOX/membership-history" "$BOX/runtime/private-source/R3.18-source-commitments.json"
python -B "$BOX/runtime/verify_membership.py" "$BOX/membership-history" "$BOX/runtime/private-source/R3.18-source-commitments.json" \
    --origin "$MEMBERSHIP_ORIGIN" --tip "$MEMBERSHIP_TIP" --height "$MEMBERSHIP_HEIGHT" --checkpoint-pin "$MEMBERSHIP_CHECKPOINT_PIN"
```

In the completed 10-block laboratory, first ordinary governance constituted at H7; H9 was signed by the predecessor validators v1/v2/v4, substituting v5 for v4; H10 payment finalized with v1/v2/v5. All seven remaining processes cold-restarted, all 10 witness checkpoints replayed, one billion TEST conserved, and handoff accounts preserved. Detached replay verifies both certificates, exact membership bootstrap, revoked keys and both historical durable vote locks. Four altered fixtures and 19 native refusal observations were refused or recorded as expected, including missing approval, stale predecessor, unsupported independence, incoming or retired signer misuse, retired identity/key reuse and legacy-envelope bypass. Common-controller lab only: same-directory locking is not remote signer fencing.

The origin, source/edition, terminal and checkpoint pins must be authenticated independently. The predecessor validator quorum, eligible distinct governing/reviewer capacities, authentic affected consents and valid actual qualification remain necessary. The native roster effects are replicated after the Class-C verifier rather than accepting the legacy transition; that duplicated logic must be reconciled with native production installation before parity can qualify. Independent custody and field approval, cross-host clone exclusion, involuntary replacement, production parity, public admission, adoption and real SOV remain HOLD. Keep all generated histories and private archive material out of Git.

## Deterministic installed composed TEST profile (separate disposable origin)

This research successor derives a unique unsigned installed wheel from the **exact prepared** f36645fb native runtime and the #439 membership/composed sources. It does not reuse RC9 as an alias, grant authority, migrate old histories or admit public participation. It excludes the private R3.18 archive and source documents. The native replacement mutation is factored into an internal helper shared by the existing native authorization path and the separately admitted R3.18 Class-C authority. Both callers must first verify their own exact authorization, policy, consent and possession. The helper cannot authorize an envelope or sign a vote. Four original native membership unit tests passed against the installed derivative.

Prepare the exact runtime and offline dependencies with the existing preparation utility and hash-locked `fork-linux-x64.txt`. Then, from the source checkout:

```sh
cp research/r318_mixed_lab/build_profile.py "$BOX/build_profile.py"
cp research/r318_mixed_lab/verify_installed_profile.py "$BOX/verify_installed_profile.py"
python -B "$BOX/build_profile.py"
python -B "$BOX/build_profile.py" --rebuild-only
# Compare both emitted wheel hashes. Install dependencies from a preverified
# local wheelhouse with --no-index --require-hashes, then install the wheel
# --no-index --no-deps into two separate fresh Python 3.12 environments.
cd /tmp
"$BOX/installed-a/bin/python" -I -B -m r318_installed_cli run "$BOX/installed-history" "$BOX/runtime/private-source/R3.18-source-commitments.json"
"$BOX/installed-b/bin/python" -I -B "$BOX/verify_installed_profile.py" "$BOX/installed-history" "$BOX/runtime/private-source/R3.18-source-commitments.json" --origin "$TRUSTED_ORIGIN" --tip "$TRUSTED_TIP" --height "$TRUSTED_HEIGHT" --checkpoint-pin "$TRUSTED_CHECKPOINT_PIN"
```

The 23-block installed experiment used two reproducible matching wheel builds (SHA-256 1e5bbdabe5f94dec366ed6deb678dee5fb7418fe6729d790042893bcc96278ba; 321 pinned payloads), two fresh offline installs from a 24-wheel hash-locked dependency set, and an independent replay process from the second installation. H4 original payment (888 atoms), H6 recovery, H7 follow-on payment, H8 partial rotation, seven programmable receipts, H20 ordinary Governor governance, H22 predecessor-certified voluntary v4→v5 replacement, H23 successor-certified payment. Seven active processes cold-restarted; all 23 native blocks and witness checkpoints replayed, original payment occurs exactly once, the retired identity/key is refused, and 1B TEST is conserved. The detached reader verified two nonce-bound same-height freshness challenges, two historical durable locks and bootstrap metadata; 25 native refusal observations, 13 network observations and seven detached negative fixtures. Source and private signed evidence are preserved separately; not publication of raw private history.

This is one local common-administration direct-quorum experiment, not the actual native-round networking protocol or field qualification. The deterministic installer is not the production release and does not establish full TESTNET–production parity. Copying a currently valid key still defeats a local directory lock; actual independent nonexportable or revoked-key fencing, current-head authentication under partition, role custody, native round/view-change, qualified public TLS, independent mandate acceptance, field operation and Financial Genesis remain HOLD. No AWS resources, protected release or live blockchain was modified.

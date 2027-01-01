# Separate native TEST origins · 31 December 2026

The decision is **use a checked receipt for a separately authorized service and preserve the two ledgers**. No new bridge, redemption right or asset equivalence. The upstream implementation is [e182f87](https://github.com/MontrealAI/CRYPTOGENESIS/tree/e182f87cda44834c68e74d972fd1a9135703f575). The pre-run [contract](PLAN.md) is SHA-256 108d74c0c00cca39caaf8aff05d301b48b628f48efadb8cf45dae5137668dc85. Public commitments identify the separately retained test seals. Histories are freshly generated, valueless, ephemeral 3-of-4 local fixtures with separate dual-family keys under common lab administration.

## U02 · What crosses the boundary

A donor and a member on origin A and four principals on origin B explicitly sign the same use, source ID, target ID, member policy, amount, price, criterion, deadline and roles. A different independently pinned origin, incomplete source history or different recipient is insufficient. The buyer on B commissions receipt verification for a single named use. Actual money never crosses systems. A grants a participant 13 TEST and bills the donor 3. A payment of 10 with a fee of 3 consumes that balance. A second existing account pays 10 plus 3 from its own funds. The purchased evidence on B binds the exact certified A height-2 block, state, transaction and agreement. It establishes an observable transfer. It cannot establish economic independence or the usefulness of paying to inspect it.

B's ordinary Job commissions lock 42 and 11. The unstarted Job expires at height 5 and its principal is refunded at height 6 with a fee of 3. The paid Job has its own approved review, explicit buyer acceptance and settlement at height 8. Its worker exits at height 9 with a buyer-sponsored transfer of 42. The handoff has no conversion rate, common currency, clawback or atomicity. A's earlier finality survives a missed B deadline. No provision permits taking A's payment back. The source receipt is examined off-chain by the fixture and detached reader. Native B validators enforce the B signatures and funded Job transitions. They do not automatically evaluate A. A missing source receipt must stop submission. After useful work is earned, the inherited sponsor acceptance issue remains subject to J01. The unstarted timeout is inapplicable to earned work.

The recovery path reconstructs the confirmed sponsor registration, participant transfer and B payout by transaction identifier after replacing the local ledger view with a fresh replay. It requires previously selected trusted pins. It never infers that a transaction with a lost acknowledgment failed. Confirmation supports resuming the remaining service without duplicating those effects. The proof files establish resulting payments. A restart itself is a local observation. [Native payment checks](https://github.com/MontrealAI/CRYPTOGENESIS/blob/e182f87cda44834c68e74d972fd1a9135703f575/cryptogenesis/ledger.py#L1288-L1360), [Job authorization](https://github.com/MontrealAI/CRYPTOGENESIS/blob/e182f87cda44834c68e74d972fd1a9135703f575/sovereign_compute/native_jobs.py#L150-L221), [finality replay](https://github.com/MontrealAI/CRYPTOGENESIS/blob/e182f87cda44834c68e74d972fd1a9135703f575/qualification/native_history.py#L74-L153).

## U01 and J04 · Access and independent review

The donor spends 16 for the initial 13. An existing 13-unit holder needs no entry grant. Each can direct 10 to the voluntary exit recipient once. This use presumes a one-time authorized need. Never pay on identity count or assume that one identity per person is established. The separate [sponsored enrollment test](https://github.com/MontrealAI/CRYPTOGENESIS/blob/e182f87cda44834c68e74d972fd1a9135703f575/tests/test_wallet_enrollment.py#L73-L116) passed in 30.115 seconds, including interrupted delivery, restart, sponsor budget, identical pending receipt and certified reconciliation. A separate [SDK vault](https://github.com/MontrealAI/CRYPTOGENESIS/blob/e182f87cda44834c68e74d972fd1a9135703f575/cryptogenesis/wallet_sdk.py#L102-L158) transfer between fresh local directories used 12.824 seconds to create and export and 8.686 to restore and match the public policy. It uses different ephemeral keys from A. These are single observations on a loaded host, with no cross-device, human usability or elapsed-day qualification.

The reviewer opens with 2, the independent supporter with 4. A one-unit gift consumes three additional units in fees before any Job starts. A payout conditional on approval would create a conflict. A prospective reviewer having 3 available avoids the gift and the extra block. If support is necessary, consent, complete independent authority and free liquidity must precede commitment. An advance transfers ownership unconditionally. It cannot lawfully bind the verdict, promise effort or be reclaimed on dissent. It can be lost to nonperformance or induce future dependence. Decline support absent a lawful reason. Do not pay an unconditional service reward. This removes dependence on a *subsequent helper signature* only. It does not resolve sponsor refusal, capture or an unwilling reviewer. Preserve the earlier 207-escrow counterexample and the H37 shortfall.

## F03 · How much fee capacity remains?

The [legacy guard](https://github.com/MontrealAI/CRYPTOGENESIS/blob/e182f87cda44834c68e74d972fd1a9135703f575/research/participant_fees/guard.py#L14-L49) deliberately excludes sponsorship and variable-price receipts. The local successor charges each [certified receipt](https://github.com/MontrealAI/CRYPTOGENESIS/blob/e182f87cda44834c68e74d972fd1a9135703f575/cryptogenesis/certified_fees.py#L6-L30) against its payer. A participant signs only from an authenticated head and the exact genesis profile. Keep maximum signed fees as unresolved exposure. If maximum f is affordable at settled spend S and ceiling L, then S + f ≤ L. Every final charge c satisfies 0 ≤ c ≤ f, so S + c ≤ L. Count the inclusion once and release only f − c. Without inclusion, release a reservation after certified expiry. A principal refund and fee release are different accounting events.

One active authority, a single serial journal per chain and payer and one-block validity are explicit assumptions. At a given height each actual payer has one eligible next nonce. Reserving that nonce inside one immediate SQLite write transaction allows at most one signer request. This serializes only the study's dedicated account, adding no new chain limit. The trusted input after journal loss must include the last possible expiry of any prior unresolved authorization. Close the previous authority, wait for certified expiry or reconcile it against retained approvals. A lost journal, by itself, cannot prove that an executable signed packet does not exist. Without a trusted bound, decline further signing. These code paths count fees only. They require separate policy authorization for actual terms, value and ownership. No new permission for any actor.

[limits.py](limits.py) independently replayed B against a fee budget of 15 for the buyer. Its charges after each of the two commissions were 3 and 6. The expiry refund restored 11 principal and cost another 3. Explicit acceptance reached 12. The worker's sponsored exit raised the buyer's cumulative cost to 15. The off-chain reconstruction used the exact already signed body and two synchronized reservation requests. One reservation succeeded, one was busy, an alternative body with the same payer nonce was refused, and 14 was insufficient. An unresolved prior authorization prevented reuse during the loss scenario. A fresh journal opened at confirmed height 9 still refused the next request against 15. This checks local behavior and actual historical fees. It does not claim the trial guarded B before the original signatures. A separate synthetic receipt check recovered 6 paid from 10 reserved and refused a missing exact post-state. That last check is explicitly synthetic.

## Reproduction

Use Linux x86-64, Python 3.12, OpenSSL 3.5.10 and libsodium. From pinned main, set LAB to the absolute location of this folder and PROOFS to the extracted directory containing the pair directory. Keep the virtual environment and all outputs outside the checkout. The signer-free replay uses ordinary repository certification and a separate script with explicit cash and contract expectations. Retain the authenticated manifest separately. A checksum supplied alongside an untrusted archive does not authenticate the archive.

```sh
set -eu
test "$(git rev-parse HEAD)" = e182f87cda44834c68e74d972fd1a9135703f575
OUT=$(mktemp -d)
python3 -m venv "$OUT/env"
PY="$OUT/env/bin/python"
"$PY" -m pip install --only-binary=:all: --no-deps -r sovereign_compute/prague-requirements.txt
export PYTHONPATH="$PWD"
(cd "$PROOFS" && sha256sum -c "$LAB/history.sha256")
"$PY" -B "$LAB/verify.py" pair "$PROOFS/pair" > "$OUT/pair.json"
cmp "$OUT/pair.json" "$LAB/pair.json"
"$PY" -B "$LAB/limits.py" "$PROOFS" > "$OUT/limits.json"
cmp "$OUT/limits.json" "$LAB/limits.json"
"$PY" -B "$LAB/portability.py"
"$PY" -B -m unittest tests.test_wallet_enrollment.SponsoredEnrollmentTests.test_bounded_retry_reconciles_after_interrupted_delivery_and_certification
"$PY" -B "$LAB/pair.py" "$OUT/new-pair"
"$PY" -B "$LAB/verify.py" pair "$OUT/new-pair"
```

The package source pins versions. It does not pin wheel hashes. Its SHA-256 is cefa04708ca73ab58ff104122cd78756a467b75d65754613b36ac135f75930ed. The first attempted installation in hash-required mode therefore refused. Installation of the versions as published in an isolated disposable environment succeeded. Standard OpenSSL CLI and the repository's normal in-memory OpenSSL backend were used. For the latter on the tested Linux host, CRYPTOGENESIS_BUNDLED_LIBCRYPTO pointed to /lib/x86_64-linux-gnu/libcrypto.so.3 matching the selected OpenSSL 3.5.10 library. Fresh runs change identities, signatures, receipt IDs and timings. Compare economic quantities and outcomes.

## Portée de la preuve

Le réseau B a acheté la vérification d’un paiement sur A. Six rôles ont signé la même entente. Les deux registres d’essai sont demeurés distincts. Sur B, un travail a rapporté 42 TEST et la commande non commencée a donné lieu à un remboursement de 11 TEST. Les frais de 3 TEST liés au remboursement restent à la charge du payeur. Le solde en dépôt est nul. Aucun actif n’a traversé la frontière. La preuve ne démontre ni une exploitation indépendante, ni une vente commerciale, ni la reprise sur deux appareils distincts.

## Metered fee attempts and reproduction

Three initial [Prague attempts](meter_predecessor.py) on distinct ephemeral TEST networks failed during worker execution. The first two reached five certified capability admissions. Each stopped during the next proposal. A third certified an EVM creation at height 6, then stopped during the sponsored height-7 preflight. All three failed the original campaign. The [19 public prefix commitments](negative.sha256) cover three genesis files and 16 seals from those failed campaigns, separately from accepted histories. No timeout was changed. These prefixes do not contain the missing proposed operations. [Failure summary](negative.json). The initial standalone worker import timings of 23.263 and 24.722 seconds exceeded the configured 17-second exchange deadline. A later 7.25-second import using an identical local version set did not eliminate all timeouts. Host conditions vary.

The revised comparison keeps the native implementation, isolated worker deadlines, one-block authority and payer ceiling. It measures a single sponsored V5 action between two fixed-price transfers on a V5 ledger, with the first advancing certified time and the second illustrating a small self-paid alternative. It does not retain the predecessor requirement of three consecutive EVM actions. For a transient worker failure the controller permits up to five local attempts at the same head, using the same authorized transaction without relaxing the verifier. This is a local experimental retry policy, no election or protocol setting. A previous completed block is never re-issued. [Profile and cost](https://github.com/MontrealAI/CRYPTOGENESIS/blob/e182f87cda44834c68e74d972fd1a9135703f575/sovereign_compute/native.py#L593-L603) · [gas readback](https://github.com/MontrealAI/CRYPTOGENESIS/blob/e182f87cda44834c68e74d972fd1a9135703f575/cryptogenesis/certified_fees.py#L6-L30).

```sh
(cd "$PROOFS" && sha256sum -c "$LAB/negative.sha256")
"$PY" -B "$LAB/meter.py" "$OUT/new-meter"
"$PY" -B "$LAB/verify.py" meter "$OUT/new-meter"
```

### Fourth origin · complete campaign HOLD

The revised producer certified through H7. The H5 signer reserved and signed a sponsored proposal valid for H6 and intentionally retained it without inclusion. A fresh journal at H5 could not reuse that authority under the retained H6 expiry horizon. A separate self-paid H6 transfer expired the first commitment. At H6 only one of two concurrent requests held the next reservation. The other and a different same-nonce body could not take it. At H7 the committed worker request carried a 100,006-unit maximum charged to sponsor-1 for the action of sponsor-0. The producer's *subsequent readback* could not complete this block within the unchanged worker deadline in five attempts. Consequently the final H8 alternative was never signed or included. Do not infer an actual charge of 100,006 from the reservation. Controller decisions are producer observations. The prefix identifies included transactions and their stated maximums only until a detached reader validates each post-state.

The H7 readback target in the research collection was extracted using prefix.py from the signed public block after that interruption. It is an integrity target for this archived fixture, with no claim of an independent witness or external checkpoint. The separate reader authenticates all seven native blocks against the supplied origin, then checks each transfer and the actual receipt, payer debit and fee collection by an independent formula. It returns complete=false for a seven-block prefix even when every available block passes.

```sh
(cd "$PROOFS" && sha256sum -c "$LAB/meter.sha256")
"$PY" -B "$LAB/verify.py" meter "$PROOFS/meter"
```

The two paired origins established a bounded receipt service. The ancillary failed EVM campaigns and the revised H7 prefix have separate genesis records and must never be added to the settled A/B totals. Reproduction requires a host where the approved worker and dependencies can execute within the unchanged time bound. A host interruption is not grounds to penalize a participant.

A detached, signerless reader reproduced all seven states after one transient worker timeout. The observed values in `meter-prefix.json` separate the self-paid transfer at H6 (2 charged to sponsor-0) from the deliberately reverted execution at H7 (100,006 reserved, **10 charged to sponsor-1**, 99,996 refunded). The retention of a fee for reverted work and its correct attribution were both verified against balances. The collector received 12. None of the refund is new income. There was no H8 signature. The producer’s temporary keys were discarded at exit.

For the post-restart decision only, `post.py` reads the certified prefix from genesis and reconstructs the actual fee with the repository’s certified fee helper. It checks a proposed two-unit fee against remaining authorization in a new local journal. Its H8 proposal is strictly unsigned and unsubmitted.

```sh
"$PY" -B "$LAB/post.py" "$PROOFS/meter"
```

The detached [post-restart result](post.json) reproduced H7 after two transient worker timeouts. The local guard refused authority with an unresolved signature horizon. At an unencumbered H7 head it refused an 11-unit cumulative cap, accepted 12 and blocked a duplicate. This is a completed reservation decision. It leaves the H8 settlement test open.

Le rejeu sans clé de signature confirme des frais réels de 10 pour le commanditaire sur un maximum réservé de 100 006. Le remboursement de 99 996 rétablit la somme disponible. Ce n’est pas un revenu. Après la reprise, le plafond cumulatif de 11 ne permettait pas d’engager les frais de 2. Celui de 12 le permettait une seule fois. Aucune opération au bloc 8 de cet essai n’a été signée.

### Fifth metered origin · F03 PASS for the local V5 profile

A separate disposable genesis ran **the same revised producer** with the same worker deadline and a fresh ephemeral signing set after host load subsided. The [controller record](meter-controller.json) and [detached replay](meter-complete.json) now cover the complete trial. All eight certified blocks replayed from genesis, with no transient worker failure in this trial. The first five blocks established the native execution profiles inside this isolated fixture. No existing network was changed.

| Height | Actor | Fee payer | Reserved | Paid | Released | Outcome |
|---|---|---|---:|---:|---:|---|
| 6 | sponsor-0 | sponsor-0 | 2 | 2 | 0 | One unit transferred. Previous signed request expired without inclusion |
| 7 | sponsor-0 | sponsor-1 | 100,006 | 10 | 99,996 | Intentional revert, resource costs retained |
| 8 | sponsor-1 | sponsor-1 | 2 | 2 | 0 | One unit transferred under the reduced fee ceiling |
| Total | | | 100,010 | 14 | 99,996 | Gross reservations span different heights and payers |

After the initial journal loss, a live possible signature prevented a replacement. At H6 exactly one of two concurrent requests held the next signer slot. A different same-nonce request also failed. After H7 a new journal reconstructed 10 from certified fees. A second maximum-price execution was too expensive under the original limit. A fee of 2 was refused against a reduced cumulative limit of 11. At 12 it was allowed, signed, certified, and replayed. The payment of 1 came from separately authorized principal. The 12 ceiling is for sponsor-1 alone. The collector received 14 across both payers.

Signer decisions and local concurrency are controller observations. The separate reader verifies the included bodies, quorum, states, receipt, debits and collector, without observing unsigned decisions. This closes the selected single-authority profile only. It does not establish arbitrary multi-signer recovery, independence of external operators, universal worker availability or a deployment. The previous four metered trials remain adverse evidence. Never add these results to the separate paired service balances.

```sh
(cd "$PROOFS/.." && sha256sum -c "$LAB/meter-complete.sha256")
"$PY" -B "$LAB/verify.py" meter "$PROOFS/../meterNext" > "$OUT/meter-complete.json"
cmp "$OUT/meter-complete.json" "$LAB/meter-complete.json"
```

**Résultat du nouvel essai.** Sur une autre chaîne d’essai, le rejeu complet des huit blocs confirme que le compte sponsor-1 a payé 10, puis 2. Après la perte du journal local, le contrôleur a refusé un plafond cumulatif de 11 et accepté celui de 12. Cette fois, le transfert du bloc 8 a bien été signé et confirmé. Les deux payeurs ont assumé 14 de frais au total. Les quatre essais interrompus demeurent au dossier. Le résultat porte uniquement sur le profil testé, sous une autorité de signature exclusive.

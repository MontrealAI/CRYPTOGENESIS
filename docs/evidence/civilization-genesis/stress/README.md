# Valueless native stress observation

Run 02 finalized three exact 3-unit transfers using four disposable, standard dual-PQ native validator processes over mutually authenticated TLS on one host. The first scheduled leader for height 2 was stopped, the remaining three validators finalized in round 1, and the restarted process caught up to the authenticated height-2 tip. Height 3 finalized with four available processes. Ending balances were 91 and 9, conserving the original 100 valueless units. No fee policy was enabled for this fixture.

The prospective timing criteria **failed**. The maximum observed gap between consecutive samples and between samples that reported new finality was 47.641207253 seconds. Both registered ceilings were 45 seconds. The full observation was 53.805829495 seconds. The register for COMMISSIONING-01 remains **BLOCKED**. This run provides a recorder and replay regression for future operator qualification, with separate evidence for native finality and timing. See the [retained run](RUN02.stdout), [plan](run02/plan.json) and [journal](run02/observations.jsonl).

| Check | Observed |
|---|---:|
| Finalized heights | 3 |
| Samples, including baseline and idle tail | 5 |
| Peer certificates returned at heights 1, 2, 3 | 4, 3, 4 |
| Distinct preserved signed proof objects | 5 |
| Original roster size and native signing quorum | 4 and 3 |
| Maximum qualifying observation gap | 45.000 s |
| Height 1 to height 2 sample interval | 47.641 s |
| Observer elapsed time | 53.806 s |
| Terminal verdict and process exit | FAIL and 1 |

## Measurement scope

- The plan was frozen and printed before startup of Run 02. It bound the exact random valueless chain, source revision and five numerical criteria. The scripted workload used predefined exact transfer amounts and stopped the height-2 round-0 leader. No limits were changed after the result.
- Recording began before the temporary native peer network started. Time is measured from the local Linux monotonic clock. The recorder checks the same local boot before persisting each subsequent observation. At each requested height it collects each peer's returned proof over the existing read transport and measures elapsed time at the end of those reads. The timing includes startup for the first sample, transfer processing, durable peer convergence, and observer fetch work. The samples do not pinpoint the moment a certificate first existed or isolate polling, transport, process scheduling or consensus contributions to the observed gap.
- The height-1 to height-2 interval includes height-1 observer replay and journal flush, stopping the original height-2 leader, signing and admission, live collection and verification, and read requests to all four peer identities. The height-2 certificate contains a signed round-0 timeout quorum and round-1 finality. The following 2.616522649-second interval includes height-2 observer replay and journal flush, restart and catch-up, the third transfer and its readback. The capture has no independently measured steady-state interval. See [exact timeline](TIMELINE.json).
- A missing proof means the queried peer did not supply the requested new certificate in that sample. During the deliberately idle tail no height-4 certificate existed. Zero responses in that sample cannot distinguish healthy idle peers from unreachable ones. It consumes the one predeclared allowance for a sample with fewer than quorum peer responses.
- The verifier replays all distinct retained native phase proofs and PQ signatures against the exact genesis, requires consecutive heights and the stable enrolled roster, compares peer commitments, and independently evaluates the duration and gap rules. The native proofs authenticate ledger effects. Monotonic observations and peer-return labels come from the recorder. A verifier needs separately retained plan and journal digests for custody of those claims.
- One sample can credit one new height. This covers bounded sequential native load. Independent witnesses, resource telemetry, continuous client load, operator service supervision, availability under disjoint failures, 72-hour stress and 30-day sustained operation require separate evidence. No public endpoint, historical validator store or live key was used. The runner enclosed disposable TLS and signing files in a temporary directory. It exports only public genesis material, seals and observations.

## Reproduce

Use Python 3.12 and OpenSSL 3.5 with the repository's standard PQ backend. The measured run used Python 3.12.16 and OpenSSL 3.5.9. Prepare a local checkout at source `598302b4f7b965f8a4efb46e7ffeb2928da7e932`, tree `11ab024a4a94dce651962a30bb896d892d09e98e`. From this evidence directory, set `SOURCE` to that checkout's absolute path. The original acceptance register is at `docs/evidence/omega-ascension/acceptance.json` in the pinned source and has SHA-256 `d2f1cf79e84421c7c7253958de7675d2dfc9663dd0b26779999ccc2e23dacd05`.

```bash
test "$(git -C "$SOURCE" rev-parse HEAD)" = 598302b4f7b965f8a4efb46e7ffeb2928da7e932
PYTHONPATH="$SOURCE" python stress_probe.py run02 \
  --plan-sha256 ce7864376491834d28cb6b7c7248bc0c569ae116390c50417ab3cbf5fee2b237 \
  --journal-sha256 d3bd435fa9a9123573da9e1bfd5f6cd5d0b722b567ec334470aba824416835e4
PYTHONPATH="$SOURCE:." python -m unittest discover -p test_stress_probe.py -v
```

The first command that runs Python returns 1 for the authenticated adverse verdict, 2 for damaged or inconsistent evidence, and 0 only for evidence that satisfies the retained plan. Nine tests cover exact replay, retrospective threshold changes, truncation, omission, old certificate substitution, roster changes, clock regression, certificate mutation, and short-run refusal under longer and stricter timing requirements.

For a fresh disposable smoke using the same predeclared numeric plan, choose a new output path. Timing and cryptographic identities depend on the host and fresh roster.

```bash
PYTHONPATH="$SOURCE" timeout --kill-after=10s 190s \
  python run_disposable.py "$PWD/fresh-runtime"
```

The first attempt failed before starting a peer because its fixture omitted mandatory separate governors and validator replacement. The error is retained in `RUN01.stderr`. The fixture was corrected before freeze and run 02. The initial replay test expected a passing stress verdict. That assertion was corrected to check the retained adverse result and the two failed criteria. Both test logs are included.

## Reproduction en français

Vérifiez la révision et exécutez les commandes ci-dessus. Le rejeu valide les certificats natifs, le registre des pairs et les critères temporels fixés avant l’exécution. Le code de sortie 1 confirme le résultat défavorable authentifié. Les trois transferts ont été finalisés, mais l’intervalle observé de 47,641 secondes dépasse le seuil de 45 secondes. Les quatre processus sont placés sous une administration commune. Cet essai ne remplit aucune obligation de durée ni d’indépendance des opérateurs.

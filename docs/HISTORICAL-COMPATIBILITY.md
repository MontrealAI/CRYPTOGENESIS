# Historical archive compatibility

The fixture pack preserves the already signed, valueless public histories produced by two previous qualification runs. Every JSONL stream is an exact member of the original published CI ZIP. The fixture creation changed only the container to deterministic gzip. The original archival reports accompany the five streams. No wallet, validator database, transport credential, or private workspace file was included.

| Release | Qualified commit | Included archives | Source |
| --- | --- | --- | --- |
| GENESIS | `914ed08e01526f2f318e4f7eed0fe412a7250034` | Three histories with five certified blocks each | [Run 46512991844](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/46512991844) · [Public artifact 15423927756](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/46512991844/artifacts/15423927756) |
| REGENESIS | `795be81ea89e6ea37a8a0eba515bff799ac220a0` | Two sequences with twelve certified blocks each | [Run 46516310656](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/46516310656) · [Public artifact 15426247312](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/46516310656/artifacts/15426247312) |

The downloaded ZIP hashes matched the GitHub artifact metadata. Each ZIP's `qualification-output/commit.txt` matched the commit in the table. The [fixture manifest](../tests/fixtures/historical/manifest.json) records the original ZIP hashes, member names, exact archive and report hashes, stored gzip hashes, chain commitments, terminal state roots and expected transition sequence. The original artifacts record project CI provenance. They are valueless test networks and serve as regression fixtures.

```sh
python -m cryptogenesis.historical_compat
python -m cryptogenesis.historical_compat --fixture regenesis-elliptic-curve--lattice
python -m unittest -v tests.test_historical_compat
```

The replay authenticates the original signatures, complete footer, genesis and terminal block under the current verifier. It checks the final state roots and balances and the order of every transfer, retirement, reserve admission, account rotation, and validator rotation. The earlier networks each end at 969/31 test units. Both sequential migration networks end at 973/27. In the latter, all registered account and validator policies retain their historical reserve enrollment, RSA-PSS appears in both the second retirement's approvals and its finality certificate, and it participates in the following block. The pack is about 4.65 MB compressed.

The result establishes that the current verifier can read prior certified histories and reproduce their existing rule semantics. It leaves historical trust provisioning, live deployment upgrades, and validation of new genesis profiles to their separate qualification procedures.

## Mixed implementation versions

Run from the candidate checkout with the previous REGENESIS commit checked out separately. The command checks the previous commit and refuses local source modifications there.

```sh
python -m qualification.mixed_versions \
  --previous-checkout /path/to/regenesis-795be81 \
  --output qualification-output/mixed-versions.json
```

Both versions' public CLI verifiers replay the same five historical archives against the published chain and tip commitments. The live check starts two actual validators from each version on a shared valueless genesis and requires all four nodes to vote on and commit four blocks. The operations are a previous-version transfer, a current-version transfer, current-version retirement of Ed25519, and a previous-version transfer after retirement. Both versions replay the resulting signed archive and the harness checks the converged state and the signatures from both surviving families. It also checks that the current verifier accepts the new opt-in PQ-only and validator-membership genesis formats, and that the previous verifier and validator refuse both formats before opening a validator database.

The four mixed validators run on loopback on one machine. They use the original-compatible ledger and wire protocol for all four live blocks. The test does not qualify a rolling production upgrade or mixed-version participation in the two new genesis formats. The report records both source commits and whether the candidate checkout was clean.

## Compatibilité des archives historiques

Les cinq archives publiques signées proviennent des versions GENESIS et REGENESIS déjà qualifiées. Le vérificateur actuel rejoue 39 blocs certifiés, confirme les soldes d'origine et vérifie l'ordre des retraits, des admissions de réserve et des rotations. Les rapports de qualification d'origine et les empreintes permettent de rattacher chaque archive à son exécution GitHub.

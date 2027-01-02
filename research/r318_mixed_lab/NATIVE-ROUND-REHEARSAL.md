# R3.18 · Peer-driven native round rehearsal

**Research-only, single common administration.** This does not commission a field network, establish independent custody, modify TEST-Y H15 or LIGHT, alter the frozen R3.18 text, authorize production or activate Financial Genesis.

A fresh valueless mixed origin uses the exact authenticated R3.18 review commitment and existing mixed engine. Actual `qualification.distributed_peer.Peer`, `round_transcript._Rules.from_certified_parent`, durable _Signer journal, and `chained_peer.verify_seal` are reused from the pinned public foundation without changing their vote or timeout checks. The derived adapter only supplies the authenticated bound ledger and independently replayed pre-height state, exercises per-height local loopback process cohorts, and retains native block and round certificates. This is **four successive heights of one chain**, not a single continuously operating distributed process cohort or independent field operation.

- H1: lawful owner funding; the initial proposer v1 is absent. Three actual peers progress through a signed timeout quorum and round-1 proposal, prevotes, precommits, native certificate, and commit.
- H2/H3: ordinary sponsored human/agent-labelled TEST identities enroll; four local validator processes validate the same certified prefix and finalize each native transaction.
- H4: an 888-atom TEST payment; initial proposer v4 absent. Three actual peers recover quorum in round 1. A duplicate transfer is refused. All four heights conserve exactly 1 billion TEST.
- At each height, one peer cold restarts, reopens its durable native store and round journal, and recovers the exact prior native block and finality proof. All participating peers independently agree on the committed state and tip. The next height starts from the exact sealed predecessor, not a recreated Genesis.

The detached auditor reconstructs the anchor, verifies each proposal, timeout, prevote, precommit and native certificate under the independent OpenSSL CLI using the original public keys; each one-bit signature mutation is rejected. It also replays actual seals and rejects altered anchors, phases and subquorum certificates. The independent computation is bounded to these recorded test cases, not proof of indefinite liveness or arbitrary future software.

## Reproduce

Follow the exact preparation method in README.md. Use the frozen private review ZIP whose SHA-256 is `45ea0d04b54b3d5b508b0ac07260f0b73d0cc93fd9afdf2530a89aad5738810d`, and the exact public foundation `f36645fb058d0e0ef8cee5a93a5dda06b09229d6`. Use Python 3.12, the existing authenticated locked Linux wheel inputs, OpenSSL 3.5.10 and matching libcrypto. The four unmodified qualification modules are drawn from the exact public foundation, not edited test substitutes.

```sh
BOX=$(mktemp -d)
python3.12 -B research/r318_mixed_lab/prepare.py --review "$REVIEW" --runtime "$BOX/runtime"
mkdir "$BOX/runtime/qualification"
cp qualification/{round_transcript,distributed_peer,distributed_round,chained_peer}.py "$BOX/runtime/qualification/"
cp research/r318_mixed_lab/{native_round_lab,verify_native_round}.py "$BOX/runtime/"
cd "$BOX/runtime"
python3.12 -B native_round_lab.py "$BOX/history" private-source/R3.18-source-commitments.json
python3.12 -B verify_native_round.py "$BOX/history"
```

Retain the signed bound origin, four sealed records, four native state/receipt records, and detached verifier output privately. Do not preserve or publish the disposable wallet files; they are created in temporary cohort directories and removed on exit. The source-only change does not embed private review content or protected operational credentials.

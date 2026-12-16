# SOVEREIGN Ω · Browser quorum rehearsal

**Offline TEST evidence.** This directory contains independent laboratory histories. None belongs to the standing room, the earlier pilot or the original receipt archive. No viewing session, wallet access, hardware outage or public opening is implied.

**Essais hors ligne.** Chaque ligne correspond à une chaîne TEST distincte. Le premier bloc active Compute et ne compte pas dans le total. Les essais interrompus conservent leurs obligations. Les preuves permettent de vérifier les reçus sans droit de signature.

| History | Last certified block retained | Changes after activation | Fees | TEST in escrow | Result |
|---|---:|---:|---:|---:|---|
| [A](a.json) | 11 | 10 | 88 | 40 | Browser context lost after submission. The Job remains open. |
| [B](b.json) | 20 | 19 | 124 | 0 | Browser context lost after settlement and storage growth. |
| [C](c.json) | 22 | 21 | 142 | 0 | Browser context lost on the last planned transfer. Its outcome is unknown. |
| [D](d.json) | 23 | 22 | 151 | 0 | Completed with A, B and E on all 11 blocks after replacement. |

**D is the complete reference for this workload.** Download [the public proof objects](d.tar.xz) and keep the [event index](d.json). D uses three active seats out of four from h5. D here denotes the trial. The seat named seat-d left after h4. A, B and C certified its replacement at h12. E verified the history before entering and C went offline. A, B and E certified Commerce, review, acceptance, settlement, storage growth and six subsequent payments. No validator threshold was lowered.

Two 100 TEST grants, twelve transfers, five Job actions and three governed changes constitute the 22 changes. The 40 TEST deposit remained locked at h10–15. At h16 the worker gained 37 after a fee of 3. Fees total 28 for grants, 108 for transfers and 15 for the Job. Accounts including the fee collector and open escrow reconciled to 10,000 at every height. Scripted roles and approvals are synthetic.

## Verify without the controller

1. Use a trusted checkout of this revision with the [native dependencies](../../README.md) and Python 3.12, including Wasmtime 51.0.0. Preserve the independent first and last manifest CIDs and package SHA-256 values from [the build record](build.json). Copy the archives and reports separately from any wallet or signer.
2. From the **live** directory, run the commands below. These read the compressed objects in place and require no running browser, network, service account or signing material.

```sh
export PYTHONPATH="$PWD/../../../../../..:$PWD/../../web:$PWD/.."
python verify_endurance.py
python verify_endurance.py d
```

Each JSON report lists block hash, signed transaction ID, state root, checkpoint issuance time, certificate voters, manifest CID, receipt object CID and independently recomputed settlement digest. Use the receipt CID to locate the object in the corresponding archive under `blocks/`. The verifier checks byte hashes, all earlier manifests, witness checkpoints at issuance, signatures, transitions and receipt contents. It derives the Job's assignment and review commitments again, checks the fee collector and accounts for commitments at every height. It also checks that old signed transfers cannot be applied again. The original four-queue duplicate observations are controller records. Certificates establish the single effect. An offline replay cannot establish that someone was watching or when a display changed.

## Reproduce the workload in isolation

Use the exact [operator manifest](../operator.json) from [the existing operator build](https://github.com/MontrealAI/CRYPTOGENESIS/tree/35b4536a667aeb3a2eb8b278cb24331fee33b835/research/genesis_test/join/native/multiuser/live). Check all file hashes before running. The role fixture, staged validators and controller share one administrator on one Linux host. The controller uses the project's WebKit 26.5 driver on loopback. Use only an empty temporary working directory. Each invocation creates an unrelated synthetic test. The permanent pointer, public relay and wallet are never contacted.

```sh
umask 077
D=$(mktemp -d)
JOIN_WEBKIT=1 python endurance.py "$KIT" "$D/run" --minimum
```

The workload has distinct amounts and order from the viewing script. It submits a transfer to two seats first, waits three processing steps with no certificate, then adds the other seats. That test observes a bounded pause. It cannot establish arbitrary outage tolerance. At h4 an identical transfer is recognized by four pending queues, then refused at the advanced nonce. The final ledger contains that transaction once. The script never triggers the hosted viewing sequence.

A and B lost their browser target while using the earlier controller variants identified by hash in the record. Both exported a full history on each block. C retains the individual objects and saves the replacement certificate before the incoming seat replays the native seals. No failure is attributed to a specific underlying cause. A missing response cannot justify a resend, erasing a liability, restoring a signer or crediting one history from another.

The separately revised [host](../../host.py) has interval and checkpoint checks for the live operator. The workloads here never invoke it. Full service qualification still requires a separately verified HTTPS run, independent administration, sustainable storage, original signer continuity, real-device recovery and a qualified native runtime.

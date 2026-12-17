# SOVEREIGN Ω ∞ · Shared TEST room / Salle TEST

[Block 1 is read-only / Bloc 1 en lecture seule](standing/retired/README.md) · [Reconstruction](standing/RECOVERY.md)

**Preview only.** No monetary value or promise of continuous operation. The canonical archive remains separate. The first certificate activates Compute on an isolated staged rehearsal and is outside the requested twenty. A hosted session does not qualify a durable community genesis. No emergency authority to reset a history, clone a signer or replace a missing balance.

**Aperçu seulement.** TEST n’a aucune valeur monétaire. Le lien reste le même lorsque la finalité est suspendue. Les reçus se vérifient sans portefeuille. Les validateurs de cet essai dépendent encore du même hôte. Ne comptez pas sur la conservation du solde.

## Assurance boundary

- [Native TEST inventory](../inherit/CAPABILITIES.md) and [prior wallet work](https://github.com/MontrealAI/CRYPTOGENESIS/tree/33f960ee376c87656663011e9f65968208c7106a/research/genesis_test/join/native/multiuser/flagship). The source copies of phone.js, operations.py and index.html are from the latter. The builder checks the original phone2 inputs before composing the observer and participant. The ledger, signatures, state commitments and consensus stay in browser workers. Browser strict execution uses the bounded [conditional decoder](../inherit/journey/branch.py). Unsupported programs must abstain.
- [Room overrides](ROOM.md) specify the actual interface, test and restrictions. Keep ATOMIC, real currency, minting, release controls, public commissioning and production custody out of this kit. Operators, sponsor, workers, governor and reviewer are fixtures. Different keys do not establish independence. No general-purpose contract submission through this room.
- Each validator uses a separate browser context and an exclusive, non-resumable journal. A controller routes round messages. One fixture worker dispatches the simulated economic and governance roles. The participant derives keys locally, with opt-in encrypted backup. Never serve the operator kit, print private inputs or commit the working directory. The public deployment contains neither the controller nor its writing authority.
- The hosted Worker is a bounded HTTPS mailbox and raw CID store. It cannot issue certificates. Polling reads an untrusted hint. Every watch client replays the actual deterministic transition, verifies checkpoints and signatures and recomputes settlement before showing finality. Time shown is checkpoint issuance. A heartbeat reports last observed reachability, never a certificate. No timer creates blocks. There is no WebRTC claim for this path. The separate Helia import exercises local pinning. An R2 object is not an independent IPFS operator.
- /current binds once to a room digest with conditional creation. A second controller cannot use this endpoint to redirect that URL to another history. The entry, raw proofs and session document have no application deletion timer. Write access uses a short rolling lease tied to a fresh controller heartbeat. A fixed URL alone cannot ensure availability. A full shutdown loses these fixture signers and permanently stops this preview history. Do not reactivate them from a stale journal.

## Reproduce on an isolated host

Use the [parent prerequisites](../inherit/README.md), including exact web assets, Python 3.12 and Wasmtime 51.0.0. Work from this directory with a new empty absolute working directory outside the repository, an installed Chromium and the native source tree on PYTHONPATH. Use a separate new test origin and storage namespace for a new test. The example does not target a standing deployment.

```sh
export PYTHONPATH="$PWD/../../../../../..:$PWD/../../web:$PWD/.."
export CHROMIUM=/absolute/path/to/chromium
D=$(mktemp -d)
umask 077
node --test relay.test.mjs
python -c 'import secrets,sys,pathlib;pathlib.Path(sys.argv[1]).write_text(secrets.token_hex(32))' "$D/owner"
BIND=$(sha256sum "$D/owner" | cut -d" " -f1)
# SITE is the empty build checkout with its own .openai/hosting.json and BUCKET binding.
python assemble.py "$D/kit" "$SITE" "$BIND"
python exercise.py "$D/kit" "$D/local"
python reconcile.py "$D/local/trial.json"
```

Deploy only the generated client and server bundles and binding manifest to the authorized origin. Preserve build.json. The service needs HTTPS, static files, an ESM fetch handler, get/head/list/put/delete object operations and atomic create-if-absent semantics. Keep operator authority separate. Compare the public application hashes to the intended build before allowing signatures. No vendor migration or indefinite quota claim.

```sh
python host.py "$D/kit" "$D/flight" "$D/owner" "$ORIGIN" --preflight
# In a separate terminal after DONE, with the same paths and native environment
python reconcile.py "$D/flight/trial.json"
python cold.py "$D/flight/link" "$D/cold"
ROOT=$(python -c 'import json,sys;print(json.load(open(sys.argv[1]))["root"])' "$D/cold/result.json")
node ../inherit/retain.mjs pin "$D/ipfs" "$D/cold/blocks" "$ROOT"
node ../inherit/retain.mjs check "$D/ipfs" "$ROOT"
touch "$D/flight/STOP"
```

The preflight uses a distinct shorter script. Never count it as the viewing sequence. For a first, separately authorized disposable preview use host.py with a new output directory and --standby in place of --preflight. This claims the single standing pointer. Never use that command to recover a chain. No command here authorizes durable community admission.

Share only the HTTPS entry, confirm the viewer can see its certified head, and wait for the viewer’s explicit start signal before creating WATCHING in the running output directory. The script processes real guest submissions separately. Keep resources available, observe the viewer and validator health throughout, and inspect entries.json by track. Each block must carry one new transaction and one verified settlement. A duplicate on all four queues, the stale nonce refusal and the bootstrap never contribute to the twenty. STOP closes access and ends the irreversible disposable rehearsal. The 40-block bound is for this isolated demo. Do not bypass the bound by starting another history.

## Retain and hand over

Copy the exact source, operator and client manifests, public bootstrap, native history, CID blocks and independently reviewed trust anchor to separate read-only media. Verify content digests, certified tip, total holdings plus escrow, retired seats, fee collector and prior receipts on a clean machine before restoring read access. Preserve the origin paths, object keys and conditional write semantics. Wallet backup is separate. Never move signing authority as part of this archive. Stop new approvals on divergence, missing proofs, stale journals or suspected duplicate control. Leave verified receipts readable. Reconcile outstanding obligations on the same chain before any continuation.

The temporary controller has no ongoing appointment. Through #184 obtain named C$0 origin and incident owners, separate exclusive seat custodians with durable anti-rollback journals and independent proof retainers. Require their acceptance, a verified migration, an independent successor rehearsal, a cold off-host proof retrieval, physical iPhone over cellular and an approved outage. No router, Ubuntu, production or financial changes.

For continuous local proof retention in another terminal use `python retain.py "$D/flight" "$D/ipfs" ../inherit/retain.mjs` with the matching Node dependencies. It checks each root after restarting Helia. Retention runs separately from finality. Never describe this as a second operating domain.

Run `python -m unittest test_room -v` and `node --test relay.test.mjs`. For the full signed preflight run `python verify_run.py "$D/flight" pilot`. For the actual viewing session replace the directory with the true room output and use `show`. The verifier checks exact sequence, transaction and CID references, queue duplicates, job escrow across the transition, storage growth and all native commitments. It cannot attest that anyone was physically watching.

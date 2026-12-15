# JOIN-1 · Private rehearsal and operator handoff

**Community opening is on hold. No public URL or commissioned chain.** Use the existing [operating decision](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7751634198) for owner acceptance. Keep operational coordinates and credentials in the protected channel. Record public-safe observations in [#188](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188). This kit includes laboratory roles. Never put its directory behind a public server.

**Ouverture communautaire en attente.** Aucun réseau durable n’est en service. Seuls les TEST sans valeur sont permis. N’utilisez aucun vrai actif. Gardez le fichier de sauvegarde et la phrase secrète séparément. En cas d’incertitude, vérifiez le même identifiant de paiement. Un reçu ne redonne aucun droit de signature.

## What can be inherited now

Reproduce the signed histories and verify a receipt from public data. The synthetic authorities were disposable. Every archive here is read-only. A new run creates unrelated policies and balances. Do not restart from an archive or use any of these wallets as community wallets.

| Responsibility | Lab evidence | Required before opening |
|---|---|---|
| Stable landing page, immutable trusted chain descriptor, app and renewable relay sessions | Loopback only | Named existing C$0 HTTPS origin and relay operator with quota, DNS control, monitoring and takeover |
| Browser quorum | Four active workers, two replacements, one controller | Named custodians of 4 enrolled seats with at least 3 available and separate durable signing journals |
| Checkpoints | 2 signatures from a 3-witness fixture inside the council worker | Named independent witnesses, expiry monitoring and renewal without reseeding |
| Grants and governance | Disposable sponsor and 3-of-4 governors, designated stage proofs | Independent enrollment and custody for each role, reviewer acceptance, grant rate and remaining sponsor budget |
| IPFS retention | Independent directory and process, same machine and owner | Separately administered surviving copy, full raw-block inventory, retention and egress quotas, recurring readback and restore drill |
| Independent observation | None | Physical iPhone over cellular plus desktop on another network, macOS and Ubuntu restore, recorded device and outage observations |

The existing 18-block fixture retained 11,211,838 unique raw bytes including all prefix manifests. That averages about 623 kB per certified block at this workload. At one block per minute, the same average would add about 897 MB per day **per copy**, before filesystem overhead and egress. This is an illustration, not a steady-state forecast. The flat manifests grow by 186 bytes per height on this run. The reader stops after 40 blocks. The initial fixture funds allow at most 85 grants at 100 TEST plus 14 registration fee even before other sponsor spending. No standing free service or durable retention allowance has been verified.

## Reproduce and inspect

1. Authenticate the branch commit, compare evidence/build.json and evidence/anchor.json with the out-of-band record, and build per README. Python needs the native checkout on PYTHONPATH and a venv with the Wasmtime pin visible under isolated Python. Node 24.24.0 and Helia Light 7.2.1 were used without external brokers. Install the pinned direct dependencies in a disposable working copy or a sibling dependency directory. Set RETAIN to the absolute path of the identical retain.mjs in that directory when using the latter.
2. Rebuild the archived block set and check every root, receipt commitment and native comparison. Use new directories for each run. Never dump wallet input, file contents, private endpoints, network candidates or browser storage.
3. Restart the separate store and open both proofs in fresh browser contexts without the network supervisor. The origin proof route returns 503. The verifier fetches the raw manifest, profile, all seals, checkpoints and receipt lists with CID verification. It authenticates the original bootstrap independently of the fragment. For a deployed successor, pin the app and chain descriptor out of band. Serving both from one mutable origin leaves an origin trust dependency.
4. Run the duplicate-seat and unauthorized-binding controls. For the direct-read test, use local Linux WebKit with the repository's loopback-only STUN utility. First deny raw HTTP, then close the peer and restore HTTP. Chromium without eligible ICE candidates uses the relay. This does not qualify Internet NAT traversal, browser vote exchange on independent devices or direct submission.

```sh
npm install --ignore-scripts --no-audit --no-fund --no-save helia@7.2.1 blockstore-fs@4.0.1 datastore-fs@12.0.1 multiformats@14.0.8
python spec.py
python recover.py /tmp/join-read
python audit.py /tmp/join-read
python cold.py /tmp/join-read /tmp/join-pins
python halt.py /tmp/join-read
WEBKIT=1 python direct.py /tmp/join-read
```

## Durable commissioning and shutdown

- Choose a fresh, explicitly valueless genesis only after every governing key has an accountable custodian. Preserve dual PQ authorization, separate stage reviewers, governed replacement, the registry with an application storage reviewer, and the native predecessor rules. Review any missing optional domains before freezing. Authenticate genesis bytes, initial witness policy, first checkpoint, release, chain ID, and grant budget independently. The profile endorsement in the laboratory names the native source. It does not certify a browser release.
- Keep a stable HTTPS front door and fixed public chain descriptor across session renewal. Serve the read-only proof app at /proof/ and raw blocks through independent gateways. A link contains only the CID and transaction ID in its fragment. Reject unknown anchors and any regression from a retained tip. Keep wallet storage on the same origin. Exercise backup restoration before changing distribution. The lab has no persistent landing or session issuer.
- Halt admission if a reviewer, operator, provider or signer loses custody. Record the last certified checkpoint, state root, pending IDs, public intents, grants, receipts and open obligations. Quiesce signers and preserve their exclusive journals privately. No public archive may contain signer material. A Web Lock applies within one browser storage boundary only.
- A successor must demonstrate old signer exclusion and monotonic journal continuity, or a previously authorized replacement under the predecessor quorum. Verify all pending authorizations, certified state, outstanding escrow, exact roster and witness freshness before reconnecting. An expired checkpoint authenticates historical inclusion at issuance only. When authority cannot be established, remain read-only. Do not recreate a genesis, replay a backup as a new signer, reduce thresholds or infer permission from a browser profile.
- Test loss of the entire original host. Require a fresh payment, an authorized subsequent capability change, exactly one payout of a pre-outage Job and verification of both old and new receipts by a cold reader. Keep original and recovered trace hashes. A pending payment stays lookup-only after attempted submission. A missing identifier in an earlier backup cannot prove that a transfer never occurred.
- Opening also requires a general matching contract engine, bounded historical sync beyond the 40-block fixture, continued quorum after owner disappearance and measured capacity at C$0. If resources are unavailable, transfer the reproducible software and public proof set to accepted existing operators using their already-funded infrastructure. Leave admission closed until the measured takeover succeeds. No Ubuntu exposure, router changes, protected releases or real assets.

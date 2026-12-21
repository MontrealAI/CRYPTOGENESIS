# Community TEST 00001 — independent reproduction runbook

**Status:** valueless TEST only. This runbook is not authorization to launch infrastructure, access the Founder’s nodes, initialize Genesis, sign a payment, or open the network publicly.

Start with §1 and §2 on a disposable Ubuntu 24.04 x86-64 system. A team with no access to the Founder’s machines can reproduce the published build and its inactive installation. Repeating the private field commissioning additionally requires a custodian-authenticated handoff; reproducing it does not mean generating a replacement Genesis or copying an operating signer.

## 1. Identify and verify the exact release

| Input | Authoritative value |
|---|---|
| Validator implementation | Original v3.3.3; exact protected original source `f1451c5747db481977bc0b1bf2aac89130108ad7`; original modules stay byte-identical |
| Publisher integration | [`b1fe8530f7eef851bd5a357429ed060aa12da6da`](https://github.com/MontrealAI/CRYPTOGENESIS/commit/b1fe8530f7eef851bd5a357429ed060aa12da6da) |
| Protected workflow | [Run 50643947967](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/50643947967) and its [pinned workflow source](https://github.com/MontrealAI/CRYPTOGENESIS/blob/b1fe8530f7eef851bd5a357429ed060aa12da6da/.github/workflows/v333-public-input-qualification.yml) |
| Release | [`community-00001-test-b1fe8530f7ee`](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/community-00001-test-b1fe8530f7ee) |
| Outer `community-00001-TEST.tar` | `69f116de1b1074b375feb47b5bb2b069e3a868fdca39e30756b659be6fcaf2ef` |
| Inner `sovereign-validator-TEST.tar.gz` | `a46cd79931027cbcff6e66806cf6071e1d745dd64dcdc06fb74480bd5df6ec33` |
| Installed `MANIFEST.json` | `37f2353edfda06836a31ecbe85010a95e59892dd131a18ef1edb5b5642a15626` |

Run with Bash, GNU tar, SHA-256 tools, and the GitHub CLI ([attestation verification reference](https://cli.github.com/manual/gh_attestation_verify)). Use your own GitHub account if authentication is needed. Do not use anyone else’s credentials.

```bash
set -euo pipefail
umask 077
work="$(mktemp -d)"
cd "$work"
repo=MontrealAI/CRYPTOGENESIS
release=community-00001-test-b1fe8530f7ee
source=b1fe8530f7eef851bd5a357429ed060aa12da6da
gh release download "$release" --repo "$repo" --pattern community-00001-TEST.tar --pattern sovereign-validator-TEST.tar.gz
sha256sum -c <<'SHA256'
69f116de1b1074b375feb47b5bb2b069e3a868fdca39e30756b659be6fcaf2ef  community-00001-TEST.tar
a46cd79931027cbcff6e66806cf6071e1d745dd64dcdc06fb74480bd5df6ec33  sovereign-validator-TEST.tar.gz
SHA256
for archive in community-00001-TEST.tar sovereign-validator-TEST.tar.gz; do
  gh attestation verify "$archive" --repo "$repo" \
    --signer-workflow "$repo/.github/workflows/v333-public-input-qualification.yml" \
    --source-digest "$source" --source-ref refs/heads/test/v333-operational-publisher \
    --deny-self-hosted-runners
done
tar -xOf community-00001-TEST.tar sovereign-validator-TEST.tar.gz |
  cmp - sovereign-validator-TEST.tar.gz
```

Fail on any mismatch. Do not substitute a workflow artifact download wrapper for the release archive, accept a different signer, or satisfy provenance with a checksum alone.

## 2. Reproduce the build and inactive verification

1. Open the pinned workflow source above, not the current default branch. Reproduce its two build legs on independent clean workers using the specified interpreter, native libraries, toolchain and dependency pins. The Community assembly entry point is [`assemble_community.py` at the publisher revision](https://github.com/MontrealAI/CRYPTOGENESIS/blob/b1fe8530f7eef851bd5a357429ed060aa12da6da/research/genesis_test/community_software/assemble_community.py). Follow the workflow’s checkout layout and environment. Do not replace the build inputs with current package versions.
2. Compare the complete archives from build A and B, then compare the release hashes above. The historical workflow is evidence of its run, not evidence of your new build. Record your own SHA-256 results and worker provenance.
3. In the verified private working directory from §1, check the bundled runtime. Do not start network services or enter keys:

```bash
tar -xzf sovereign-validator-TEST.tar.gz --no-same-owner
cd SOVEREIGN-Validator-TEST
manifest=37f2353edfda06836a31ecbe85010a95e59892dd131a18ef1edb5b5642a15626
printf '%s  MANIFEST.json\n' "$manifest" | sha256sum -c -
env -i PATH=/usr/bin:/bin ./python/bin/python3.12 -ISB verify.py "$manifest"
```

Record the exit code, inventory verification and inactive check. A local rehearsal on disposable identities is not evidence that the operating validators restarted.

## 3. Reproduce commissioning without touching the real chain

Use four separately enrolled disposable validator roles, a signer-free gateway, and separate witness roles. Label a simulation or disposable chain honestly. In the Founder-operated topology, four hosts under one account are **one administrative domain**, not four independent custodians.

| Phase | Required observation; stop if it fails |
|---|---|
| Install and recover | Manifest verified per host. Distinct encrypted state volume and original identity per seat; duplicate signer refused. Restore the prior certified tip from each state volume, not an older archive with a similar name. |
| Witness continuity | Verify independently retained prior certificate and exact genesis, chain ID, height, tip and state commitment. Obtain a fresh 2-of-3 witness checkpoint anchored to that same floor. Freshness alone cannot resolve a conflicting floor. |
| Safety and route | Verify the exact five already-authorized targets, account plan, pricing coverage, disjoint validator and gateway STOP targets, guest deadlines and independent AWS shutdown/cleanup readback. Reserve time for shutdown to be observed, not just requested. Only the gateway serves HTTPS; the two exact origins have normal public certificate validation, restricted reachability and no signer. Remove any temporary certificate-validation ingress before serving the application. |
| Admit one payment | Only after all four validator restores agree with the expected floor and have no pending payment, forward one reviewed intent through an authenticated one-use mailbox. Acknowledge transport separately from finality. If a response is lost or admission is ambiguous, reconcile the native chain by exact transaction ID; do not submit again blindly. |
| Verify and close | Verify the 3-of-4 native certificate separately from the 2-of-3 witness checkpoint. Replay native state, verify amount/fee/conservation, and require readback from all four stores. On the physical iPhone cellular path verify actual Safari trust and on-device native finality. Stop all five and read back their stopped states and the removed temporary access. Reconcile costs after usage appears. |

Required negative cases: changed/missing checkpoint, wrong seat or disk, duplicate signer, wrong TLS origin, wrong authorized payment bytes, duplicate or late delivery, and late/missing STOP. Keep the actual outcome for each; do not replace a failure with a later pass.

## 4. Handoff for the real private trial

The durable evidence stops at certified block 1 until a new native certificate is independently verified. Use the [decision register #184](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7899846430) and the [engineering register #188](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7899847717) together. The private approval is for one valueless payment, existing five hosts, C$0, and a maximum 20-minute window with independent shutdown and verified cleanup. The Founder removed the aggregate 256 MiB traffic ceiling for that trial only. Any public opening or further payment needs its own authority.

An independent execution team needs these inputs from the authorized custodian, not from a public issue:

- The authenticated private commissioning code archive, complete file manifest, exact immutable archive digest, and instructions for obtaining the expected digest independently. Keep an escrowed backup in a separately controlled private store.
- The approved Genesis and role-review packet; current retained height-one seal plus later persisted witness packet; per-host authenticated identity and volume bindings; and authorized role-specific access. Obtain pins separately from the copy they authenticate.
- A fresh witness renewal and the one authorized signed intent produced on the Founder’s system, via the established private handoff. Do not move vaults, signing keys or recovery credentials to the gateway, GitHub or CI.
- Exact window, current allowlist, both origin and certificate readbacks, private return channels, rollback/STOP contacts and cleanup receipts. Keep operational IPs, URLs bearing access data, credentials, signed payment files and private receipts out of the public repo and Actions logs.

The [staged R7 evidence](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7899847717) verified 36 files and selected the later persisted checkpoint. The [subsequent controls checkpoint](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7900562281) is local-only; neither proves a live restart or phone settlement. If these private artifacts are unavailable, §1–§3 remain repeatable. **Do not claim the Founder’s private field run is reproducible from this public runbook alone.**

## 5. Record a reproducible result

Publish a redacted record in #188. Put changes of operating authority in #184. Record repository and exact source/tag, artifact hashes, test environment and start/end UTC, independent reproduction vs operator report, what was not run, final verdict, and a disposition for each failed check. For a live authorized run add certified height and native/witness verification, persistent readbacks, AWS stop/cleanup, and cost reconciliation. Keep known-good source commits and inputs by immutable digest; privately archive exact artifact bytes before CI retention expires. Test the backups by independently re-reading them, not only by recording their names.

## Résumé de reprise (FR)

Une équipe indépendante peut vérifier les deux archives (§1), reconstruire leur contenu en suivant le workflow épinglé (§2) et refaire les essais sur une chaîne jetable (§3), sans clé du fondateur ni compte AWS partagé. La reprise de la chaîne privée exige la remise authentifiée des éléments du §4. Réutiliser le bon point de contrôle certifié, ne pas créer une nouvelle genèse. En cas de soumission ambiguë, vérifier le résultat sur la chaîne avant toute autre action. Consigner les décisions dans #184, les preuves expurgées dans #188 et conserver les données privées hors de GitHub. Ce document ne permet ni l’ouverture publique ni un nouveau paiement.

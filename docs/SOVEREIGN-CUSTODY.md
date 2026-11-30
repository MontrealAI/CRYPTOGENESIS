# Custody rehearsal and OCI deployment approval

## Rehearse the loss of custody

```sh
python -m cryptogenesis.custody_drill --output runs/custody/report.json \
  --archive runs/custody/ledger.jsonl
```

The rehearsal generates disposable credentials in a private temporary workspace. Four validator processes each receive that validator's wallet and a role-specific transport token. The local coordinator has transport credentials and no wallet. Spending, recovery and replacement keys are generated independently and held in one-family files. The test funds a second account, enrolls prepared recovery credentials, moves the original spending files out of the recovery operator's working directory, and finalizes an Ed25519 retirement. One surviving recovery key is unavailable until restored from its encrypted backup. The one-key recovery must fail first. The restored key completes authorization alongside the other surviving recovery key and separate replacement-key proofs. All validators then finalize a transfer under the replacement policy, and the verifier independently replays the complete certificate history.

Only the report and optional public ledger export are retained. Both destinations must be new. The report distinguishes retired-family rejection, old-key rejection, consumed recovery, wrong-passphrase refusal and successful transfer after recovery. The initial allocation is 100 test units. The expected final balances are 83 and 17 at height five.

This is a one-host exercise of filesystem roles, wallet ceremony, transport paths and software signing. Accounts, validators, backups and the local controller share one kernel. The controller launches the role processes during the rehearsal. The validator keys still authorize both consensus and governance under the current protocol. Production separation of those authorities requires a distinct reviewed policy and signer interface.

## Approve a content-addressed OCI image

The standalone verifier applies a chosen deployment account's current threshold to the exact SHA-256 manifest and its verified OCI config and layers. It protects an artifact deployment decision outside blockchain consensus. A signer accepts one family wallet at a time. The deployment account can have zero units and grants no access to other accounts or the network's governance.

```sh
python -m cryptogenesis.oci_approval exercise --output runs/custody/oci-evidence.json
```

The exercise writes a valid local OCI Image Layout and signs its manifest with separate family keys. It creates a real certified retirement, rejects an earlier deployment approval, and approves the same image again under both surviving families. A changed layer, wrong platform, wrong environment and insufficient family threshold each fail. The supported layout is a selected single-platform manifest directly referenced by an OCI Image Layout 1.0 index. Local SHA-256 blobs use their descriptor size and digest. Uncompressed and gzip layers also verify the uncompressed root filesystem digest with bounded expansion. The command requires an explicit platform and treats the manifest digest as an immutable identifier. It does not resolve tags, fetch references, execute layers or install an image.

For an existing image layout, independently establish the manifest digest, platform, target project and environment, deployment account, and approved chain ID and terminal tip. Copy the exact public archive to each signer and the deployment gate. The signed deployment envelope is tied to that exact head, including the account policy and epoch. An unrelated finalized block advances the head, so obtain a fresh approval for the new head.

```sh
python -m cryptogenesis.oci_approval prepare --layout image --manifest "$MANIFEST" \
  --platform linux/amd64 --project cryptogenesis/validator --environment valueless-testnet \
  --approver deployment-account --archive ledger.jsonl --expected-chain-id "$CHAIN" \
  --expected-tip "$TIP" --output intent.json
```

For each independent signer, replace `prepare` with `sign` and add `--intent intent.json --algorithm NAME --wallet WALLET`. Give each signer's fragment a different `--output` path. On the combining host, replace `prepare` with `combine` and pass one `--fragment FILE` argument per signature. Use a fresh `--output approval.json` path.

```sh
python -m cryptogenesis.oci_approval verify --layout image --manifest "$MANIFEST" \
  --platform linux/amd64 --project cryptogenesis/validator --environment valueless-testnet \
  --approver deployment-account --archive ledger.jsonl --expected-chain-id "$CHAIN" \
  --expected-tip "$TIP" --approval approval.json
```

A deployment pipeline runs the verifier directly and proceeds only on exit zero. The machine-readable receipt includes the exact selected digest and environment. An unsigned JSON copy of the receipt is insufficient evidence by itself. Present a read-only layout to the approval process and configure the downstream runtime to pull or open the same immutable digest and recheck content integrity. A separate supply-chain policy still covers build provenance, package review, runtime constraints and rollout authorization. The gate performs no deployment. The formats follow the [OCI Image Layout and Image Manifest specifications](https://specs.opencontainers.org/image-spec/).

## Hardware qualification gate

The rehearsal records presence of common PKCS#11, TPM and security-key utilities and of a TPM device node. A utility or device node provides inventory only. Hardware qualification requires a supported provider and actual non-exportable signing keys for each required family, tested exact protocol transcripts, independent custody for the signing devices, recovery ceremony and an external review of least privilege. The current OpenSSL backend uses software PEM keys. The encrypted backups use the authenticated local backup workflow described in [offline account custody](CUSTODY.md).

## Exploitation en français

Le scénario local fait fonctionner quatre validateurs distincts. Une politique de récupération est inscrite avant le retrait d'Ed25519. La récupération échoue lorsque seulement une clé intacte est disponible. Après restauration de la deuxième clé depuis une sauvegarde chiffrée, le compte conserve son identité et ses actifs de test, transfère des unités avec les nouvelles clés, puis son historique certifié est vérifié indépendamment. Le scénario fonctionne sur un seul hôte et ne qualifie pas le matériel de signature.

La commande `oci_approval verify` vérifie un manifeste OCI et ses couches, ainsi que l'approbation du compte de déploiement pour l'environnement et le point de validation indiqués. Après une modification de l'état certifié, une approbation fraîche est exigée. Le pipeline doit utiliser l'empreinte immuable exacte vérifiée. Aucun déploiement n'est exécuté par ce module.

## Governance custody boundary

Each participating validator may split its eligible family keys across operators and produce governance approvals offline. Governance requests and block votes bind distinct signed messages. The incumbent validator policy supplies both authorizations in this release. Capturing that validator’s signing threshold therefore affects its vote and its governance approval. A separately enrolled governance key set with independent rotation remains a production gate. Account spending and prepared account recovery retain their separately enrolled policies.

La gouvernance et le vote d’un validateur utilisent des messages distincts et la même politique de clés. Les opérateurs peuvent répartir ces clés et signer hors ligne. Une politique de clés de gouvernance inscrite séparément reste à qualifier.

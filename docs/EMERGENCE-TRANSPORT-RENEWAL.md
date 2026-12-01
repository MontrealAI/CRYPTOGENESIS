# EMERGENCE · Native peer certificate renewal

The operator can replace one mTLS leaf at a time without changing the independently pinned genesis, original topology, CA, endpoint addresses, or DNS identities. Each phase authorizes one exact old and new DER leaf fingerprint at one role. Three of four or five of seven separately enrolled approvers must each sign with ML-DSA-65 and SLH-DSA-SHA2-128f. Their approval keys are distinct from each other and the ledger roles. The peer applies the same native signature and finality checks before, during, and after the transport update.

During an approved overlap both enrolled leaves are valid for the affected role. The CA, expected DNS name and presented leaf remain mandatory on the server side. Client admission checks the exact pinned allowlist. Static original peers can remain in service while operators install the overlap and still present their original leaves. Once the affected peer presents its new leaf, static original clients require the updated authorization. During retirement the updated peers accept only the new leaf for that role. Each stage is a separately signed statement with an exact predecessor and a bounded issuance window.

Use a fresh key, verify the replacement certificate's name and both TLS uses, and prepare the continued availability of the approved CA. Confirm that enough independently administered peers have installed the overlap before switching the affected role. Confirm native finality and new-leaf peer connectivity before approving retirement. Restart one role at a time with the staged configuration. Old transport contexts remain in memory while a process is running. Certificate renewal therefore takes effect on restart.

The operator journal publishes the whole verified chain of approvals with an atomic private-file update. Startup requires the independently retained exact current revision supplied outside the rollback domain of the role directory. A valid older on-disk journal with a newer independent head fails closed. Recover the journal from retained signed artifacts under the independently agreed head. An old journal and an old trusted head restored together are outside this protection. Install an independently agreed head alongside every rollout stage. The current journal allows eight events with one active overlap. Availability remains conditional on approved operators, their keys, the CA and both leaf lifetimes.

## Approve and install a phase

Prepare the independently anchored authority file with format `cryptogenesis.peer-transport-authority.v1`, the exact `chain_id`, the `topology_sha256` and `ca_sha256` byte digests, the `quorum`, and `approvers` keyed by independent role. Each role maps the two specified algorithm names to canonical ledger-compatible public key strings. Pin the authority file bytes separately. Each approver retains their own ordinary OpenSSL dual-PQ wallet outside validator custody.

```sh
renewal() {
  python -m cryptogenesis.transport_renewal --authority "$AUTHORITY" \
    --authority-pin "$AUTHORITY_PIN" --chain-id "$GENESIS_PIN" \
    --topology "$TOPOLOGY" --topology-pin "$TOPOLOGY_PIN" --ca "$CA" "$@"
}

renewal propose --state "$STATE/$ROLE" --current-head "$CURRENT_HEAD" \
  --peer "$RENEWED_ROLE" --leaf "$NEW_CERT" --phase overlap --output overlap-statement.json
renewal approve --statement overlap-statement.json --name "$APPROVER" \
  --wallet "$APPROVER_WALLET" --output my-overlap-approval.json
renewal assemble --statement overlap-statement.json --approval first.json \
  --approval second.json --approval third.json --output overlap.json
renewal install --state "$STATE/$ROLE" --current-head "$CURRENT_HEAD" \
  --next-head "$APPROVED_OVERLAP_HEAD" --bundle overlap.json
```

The first `CURRENT_HEAD` equals the exact base topology pin. The proposal command prints the statement digest for independent agreement. Continue with `--phase retire` after the new certified path is observed. Repeat the offline approvals and install steps for the retirement. Start each updated role with its ordinary independently pinned operator launch command plus `--transport-authority "$AUTHORITY" --transport-authority-sha256 "$AUTHORITY_PIN" --transport-head "$INSTALLED_HEAD"`. Use the correct local CA, certificate and leaf key. Once the role retains a renewal journal, the old launch command refuses to bypass it. [Operator prerequisites](CONTINUUM-ASCENSION.md#operator-boundary)

## Reproduce the signed campaign

```sh
python -m qualification.transport_renewal_campaign --validators 4 \
  --sqisign-archive runs/pq-submissions/sqisign.zip \
  --faest-archive runs/pq-submissions/faest.zip --output runs/transport-renewal
```

Verify the public `transport-events.json` with the `renewal verify --journal FILE --head SHA` command under the independently obtained authority, CA, chain and base topology pins. Verify `ledger.jsonl` and its round seals with the existing [live history verifier](ASCENSION-LIVE-ADMISSION.md). Signed authorization receipts and live connection observations have distinct scopes. The latter show tested TLS connectivity and process restarts. The transport still relies on the classical mTLS CA and provider. Qualification is a single-host valueless campaign and does not establish independent CA operation, hardware custody, or cross-provider deployment.

## Français

Deux décisions signées règlent le chevauchement puis le retrait du certificat d’un pair. Le quorum d’approbation utilise des clés ML-DSA et SLH-DSA distinctes de celles du registre. Le pair exige l’empreinte indépendante de la révision active au redémarrage. Une restauration locale ancienne échoue si cette empreinte reste protégée séparément. Les essais portent sur des appareils simulés par des processus sur un seul hôte.

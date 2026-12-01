# Independently retained checkpoint acceptance

The protected history journal checks signed ancestry, expiry and monotone height. An intact backup of the entire journal can still satisfy those checks while its old checkpoint remains fresh. The independent pin floor adds a fresh challenge and a separate quorum of custodians that each retain their own verified history. The client accepts only a checkpoint that a quorum of custodians has already retained.

Each response binds the fresh challenge, chain, independently pinned custodian policy, pinned initial checkpoint-witness policy, custodian identity, exact retained anchor and signing time. The command verifies real ML-DSA-65 and SLH-DSA-SHA2-128f signatures from every supplied custodian. It fully audits the candidate history from genesis, checks the original witness policy and authorized policy renewals, and verifies the ancestry of observed anchors. The custodians cannot authorize a ledger transfer or choose a head without valid certified history and checkpoint witness approvals. Their public keys must be distinct from every ledger and checkpoint-witness key observed in the audit.

## Prepare the independent roles

1. Obtain the genesis identity and initial checkpoint-witness policy digest through the existing [witness ceremony](HISTORY.md). Use separate clients and storage for the custodians. Keep their trust journals, signing devices and backups under separate administration.
2. On each custodian machine, generate the private custodian wallet and its public enrollment. Transfer the public file over an authenticated channel.

   ```sh
   python -m cryptogenesis.pin_floor init --authority custodian-1 \
     --wallet PRIVATE_CUSTODIAN_WALLET.json --public-output custodian-1.public.json
   ```

3. Agree to a separate pin policy using the custodian public records. Four custodians and a threshold of three can operate with one unavailable custodian. Keep the resulting policy digest in the trusted recovery procedure outside the client backup set. Review administrative and custody dependencies with the [deployment preflight](SOVEREIGN-DEPLOYMENT-PREFLIGHT.md).

   ```sh
   python -m cryptogenesis.history policy-create --chain-id "$CHAIN_ID" \
     --version 1 --quorum 3 --minimum-height "$MINIMUM_HEIGHT" --maximum-age-seconds 120 \
     --public-witness custodian-1.public.json --public-witness custodian-2.public.json \
     --public-witness custodian-3.public.json --public-witness custodian-4.public.json \
     --output pin-policy.json
   python -m cryptogenesis.history policy-digest pin-policy.json
   ```

4. Each custodian independently bootstraps and advances their own protected history from witness-signed archives. Advance using the same signed checkpoint bundle whenever these custodians are to certify that head to a client. Witness rotation continues to require the existing joint handover. A change to the independently pinned custodian roster requires its own trusted recovery ceremony.

## Read or recover after restoring a client backup

Create a fresh challenge locally **after** the restore. Keep the authoritative challenge file in a new private runtime directory outside the client's restore set. Send a copy to the independent custodians using their approved channels. Each custodian responds using its own protected state and the archive ending at its retained checkpoint.

```sh
python -m cryptogenesis.pin_floor challenge \
  --pin-policy pin-policy.json --pin-policy-digest "$PIN_POLICY_DIGEST" \
  --initial-history-policy-digest "$INITIAL_WITNESS_POLICY_DIGEST" \
  --lifetime 120 --output private-runtime/challenge.json

python -m cryptogenesis.pin_floor respond CUSTODIAN_ARCHIVE.jsonl \
  --state CUSTODIAN_TRUST --challenge INCOMING_CHALLENGE.json \
  --pin-policy pin-policy.json --pin-policy-digest "$PIN_POLICY_DIGEST" \
  --initial-history-policy-digest "$INITIAL_WITNESS_POLICY_DIGEST" \
  --authority custodian-1 --wallet PRIVATE_CUSTODIAN_WALLET.json \
  --output custodian-1.response.json

python -m cryptogenesis.pin_floor verify CANDIDATE_ARCHIVE.jsonl \
  --state CLIENT_TRUST --challenge private-runtime/challenge.json \
  --pin-policy pin-policy.json --pin-policy-digest "$PIN_POLICY_DIGEST" \
  --initial-history-policy-digest "$INITIAL_WITNESS_POLICY_DIGEST" \
  --response custodian-1.response.json --response custodian-2.response.json \
  --response custodian-3.response.json
```

The `verify` receipt gives the exact checkpoint, validating time, challenge digest and custodians that retained the checkpoint. Use a new challenge for a subsequent decision. The operation is read-only for the accepted ledger and trust pointer. Health and authorization of each transport channel remain operator responsibilities.

For a restored state that needs to advance, obtain the full successor archive and witness-signed checkpoint. Collect fresh responses from custodians that have independently retained that exact checkpoint.

```sh
python -m cryptogenesis.pin_floor recover SUCCESSOR_ARCHIVE.jsonl \
  --state CLIENT_TRUST --checkpoint SUCCESSOR_CHECKPOINT.json \
  --challenge private-runtime/challenge.json \
  --pin-policy pin-policy.json --pin-policy-digest "$PIN_POLICY_DIGEST" \
  --initial-history-policy-digest "$INITIAL_WITNESS_POLICY_DIGEST" \
  --response custodian-1.response.json --response custodian-2.response.json \
  --response custodian-3.response.json --output private-runtime/recovery-receipt.json
```

`recover` supports advancement under the retained witness policy or one jointly approved renewal with `--policy` and `--renewal`. It audits the proposed witness chain and archive with the fresh custodian floors under the protected-state lock. It checks the clock before and after staging signed evidence and authorizes pointer publication only while both checkpoint and challenge are fresh. A rejection keeps the previously published pointer. An interruption after the evidence write can leave a content-addressed record that the old pointer does not reference. If a command is interrupted, inspect the protected pointer on reopening and use a fresh challenge for any new authorization. Retain the signed checkpoint, challenge, custodian responses and recovery receipt for independent review. This command secures the witnessed-history client's pointer on private, cooperative storage. Validator signing journals and physical backup recovery require separate operating evidence.

## Strength and limits

Two quorums of size q in a fixed roster of n have at least 2q − n custodians in common. If at most f custodians are compromised or have lost their retained state and 2q − n exceeds f, an honest member of the overlapping quorum has already committed the head the client previously accepted. Its new response prevents accepting a lower or conflicting head. A correctly restored client, including its entire protected local directory, can then recover by replaying the authentic successor. The challenge is generated by a trusted live client process and expires against a trusted clock. The operation also assumes sound signature implementations, independent credential storage, and a retained initial witness-policy pin.

Remote custody separation requires deployment evidence. Restoration of enough custodian journals, loss of trusted challenge generation, or substitution of independently supplied pins can defeat the stated protection. A successful response quorum records past receipt of an accepted checkpoint during the short challenge window. It cannot rule out the existence of a later block. A physical monotonic store, protected time and restorable independent custody still need separate infrastructure evidence. The conventional comparator is an independently obtained current terminal pin followed by full archive replay. The additional property here is a nonce-bound quorum receipt from independently retained histories. [The Update Framework rollback checks](https://theupdateframework.github.io/specification/latest/) · [IETF attestation freshness considerations](https://www.rfc-editor.org/rfc/rfc9334.html#name-freshness)

## Reproduce

```sh
python -m unittest -v tests.test_pin_floor tests.test_history_renewal
```

The fixture uses four local custodian journals and real dual-PQ signatures. It verifies a restored client that the incumbent would still accept, rejects it with a fresh overlapping quorum, and accepts the client after certified recovery. Guarded recovery rejects an insufficient exact-head set and a renewal without its joint approval before publishing state. The freshness control lets a challenge expire after staging evidence and confirms that the pointer survives. The CLI process-interruption tests terminate immediately before and after durable pointer publication. Reopening verifies the old or the new pointer, respectively. These are tests on one filesystem. Power-loss guarantees depend on the deployed storage.

## Exploitation en français

Le client obtient un nouvel aléa après restauration et l'envoie à des gardiens d'empreintes qui conservent chacun leur propre historique vérifié. Une preuve valide exige un quorum qui retient exactement le point de contrôle accepté par le client, de vraies signatures ML-DSA-65 et SLH-DSA-SHA2-128f et le rejeu des certificats depuis la genèse. La commande \`recover\` vérifie la fraîcheur du point de contrôle et du défi, puis installe le pointeur sous verrou après l'accord du quorum. Elle préserve le pointeur antérieur en cas de refus.

Les politiques des gardiens et des témoins sont épinglées séparément. Les essais couvrent la rotation conjointe des témoins et l'interruption du processus de part et d'autre de la publication durable. La protection dépend d'un recouvrement de quorum honnête, d'une horloge fiable et de garde indépendante. L'exploitation permanente sur des hôtes distincts, le stockage matériel protégé contre la restauration et l'évaluation externe requièrent des preuves supplémentaires.

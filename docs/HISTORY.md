# Independently witnessed history

A joining operator obtains the witness policy digest and chain identity through an independently authenticated channel. The operator also needs a trusted clock and a minimum acceptable height that reflects the deployment's expected progress. Returning operators retain the anchor from their last successful full replay in protected local storage. Treat an archive, its downloaded checkpoint, and a policy file delivered alongside both as untrusted inputs until the policy matches the independently obtained pin.

The witness statement binds the genesis commitment, last certified height and block ID, exact ledger state root, witness policy digest and version, issuance time, and expiration time. An approval needs two distinct registered signature families per witness in the supplied demo policy. The policy itself names the required majority of separate witness identities. Each witness authorizes exactly the same domain-separated statement. The full verifier rejects expired, future-dated, too-low, and unpinned statements. It also rejects rollback through a retained anchor and checks both retained and current state roots during replay. The archive must end exactly at the witnessed block. The verifier checks every original ledger transition and the archive completion record.

The witness key material must be held independently of network validator, account, and prepared-recovery keys. Full replay rejects those public key overlaps in committed states and credential-change transactions. The operator must assess independent people, hardware, organizations, and trusted data sources separately. Local demonstration clocks, witness hosts, and policy distribution share one environment. Verification depends on a recent independent policy pin and an honest signing threshold. A compromised signing threshold can attest to invalid claims. A protected, previously verified anchor rejects alternative prefixes at and before its recorded height. After that point, a verifier relies on the fresh witness policy and the certified ledger history.

For individual operator review, a trusted terminal block ID provides the simplest archival pin. REGENESIS adds threshold authorization, an expiry window, and a policy version, following robustness properties also used by signed update systems. CometBFT's light client offers a header-only alternative under its own trusted-header and time-limited validator assumptions. REGENESIS uses full replay and an independent witnessed terminal head for this qualification. [TUF specification](https://theupdateframework.github.io/specification/latest/) · [CometBFT light client specification](https://github.com/cometbft/cometbft/blob/main/spec/light-client/README.md)

## Reproduce the demonstration

Run the existing GENESIS demo or a REGENESIS run, then use the resulting public archive as the input. The command generates fresh local demonstration witnesses and writes public verification records only.

```sh
make catastrophe RUN_DIR=runs/history-source
python -m cryptogenesis.history demo runs/history-source/elliptic-curve/public/ledger.jsonl \
  --output runs/witness-demo
```

To replay the same fixture, use the generated digest as the test pin and use the recorded issuance time if the fixture has expired. In deployment, obtain the pin independently and use trusted current time for the expiry check.

```sh
python -m cryptogenesis.history verify runs/history-source/elliptic-curve/public/ledger.jsonl \
  --checkpoint runs/witness-demo/checkpoint.json \
  --policy runs/witness-demo/policy.json \
  --policy-digest "$(cat runs/witness-demo/demo-policy-digest.txt)" \
  --anchor-out runs/my-retained-anchor.json
```

Additional checks include `--minimum-height` from a separate progress source and `--previous` for a previously authenticated local anchor. Save each successful anchor separately before updating the protected pointer to it. A current policy with a higher version and independently distributed digest can rotate algorithms, signing keys, and witness identities. The verifier checks the old checkpoint against the actual archive during the transition and rejects a lower version or a different policy at the same version. The pinned policy lives outside consensus. Chain governance cannot alter it without the operator's separately authorized policy distribution process.

## Operate independent witnesses

1. Each witness runs `python -m cryptogenesis.history witness-init --witness NAME --wallet PRIVATE.json --public-output PUBLIC.json` under separate custody and sends its public record over an authenticated channel. The reference wallet is local software custody.
2. The operator uses `policy-create --chain-id CHAIN --version N --quorum Q --minimum-height H --maximum-age-seconds S --public-witness PUBLIC.json --public-witness OTHER.json --output POLICY.json`, checks the approved witness public records, and distributes the policy digest independently of the checkpoint transport. Supply all selected witnesses and choose a quorum for their actual trust and availability model.
3. Every witness uses `sign ARCHIVE --expected-tip TIP --policy POLICY.json --policy-digest PIN --witness NAME --wallet PRIVATE.json --issued-at T --valid-until U --output APPROVAL.json`. Use the same issuance and expiry window for all witnesses. Each signing operator determines the intended terminal tip independently before authorizing it.
4. Collect approvals with `assemble APPROVAL.json OTHER.json --output CHECKPOINT.json`. Assembly checks statement agreement and distinct identities. Witness thresholds and signatures are enforced by `verify`.
5. Verify the entire downloaded history before accepting its end as a bootstrapping reference. Compare the running node's reported chain ID, tip, and height through an authenticated operator channel before enabling accounts or external clients. This is a read-only preflight. Validator synchronization continues under the node's configured policy.

## External custody-data consumer

Export a full public state snapshot with `verify --snapshot-out SNAPSHOT.json`, then use `verify-snapshot SNAPSHOT.json --checkpoint CHECKPOINT.json --policy POLICY.json --policy-digest PIN` on a separate consumer. The consumer can verify the canonical account and balance data against the witnessed state root and trusted policy without a local node or complete ledger archive. This proves the data matches the witnessed commitment. The archive verifier independently checks the transitions and proves continuation from a lower retained checkpoint. If a lower anchor is supplied, the snapshot consumer requires that full replay first.

## Qualification boundary

The protocol offers authenticated archival bootstrap under an independently maintained witness policy. Operators supply the recent policy pin and trusted clock, coordinate independent custody, and enforce the preflight before exposing the node. The verifier supports the existing bounded archive size and requires history from genesis. External consumers can use snapshots for committed data. Validator archival checks replay every transition.

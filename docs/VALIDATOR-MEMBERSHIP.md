# Qualified validator replacement

The opted-in, valueless membership mode replaces one validator at a time. It keeps the active count at four or seven and preserves the outgoing seat's eligible signature families and threshold. A standalone replacement block requires the old set's governance approvals, proof from each incoming key, and the old set's block certificate. Subsequent blocks and governance use the new roster. Previous identities and their retired public credentials cannot be reused.

The loopback coordinator accepts a joining role only after authenticated archive installation. The new role has its own private directory. Its SQLite store commits the public history and a signer identity together, then replays that history at startup. An outgoing process that receives its removal certificate stops voting and serves its historical blocks through the removal height. Its read-only status survives restart with its private key unavailable.

This receipt-based activation requires independently confirmed chain and terminal block commitments. It depends on retained validator storage and honest quorum intersection. A disconnected outgoing process cannot learn the transition until it receives the certificate. Its old identity cannot count in a successor certificate verified against the new set. Preserve the active checkpoint and signer storage. Replacement does not recover a missing old-set quorum.

## Run the loopback ceremony

Start a new opted-in network on protected local paths. The second command runs in its own terminal.

```sh
python -m cryptogenesis.membership initialize-loopback \
  --directory runs/membership --validators 4
python -m cryptogenesis network --directory runs/membership
```

Use `--validators 7 --pq-only` to start the seven-validator valueless profile with ML-DSA and SLH-DSA. Finalize a test transfer, then export a public archive.

```sh
python -m cryptogenesis transfer --directory runs/membership \
  --sender alice --recipient bob --amount 11
python -m cryptogenesis.multihost snapshot --directory runs/membership \
  --output runs/pre-replacement.jsonl
```

Provide the verified pre-transition chain ID and terminal tip through the offline governance procedure. On the replacement operator's separate private directory, create the incoming keys and transfer only the resulting `public-request.json` into the governance workflow.

```sh
python -m cryptogenesis.membership prepare --directory runs/replacement \
  --archive runs/pre-replacement.jsonl \
  --expected-chain-id "$CHAIN_ID" --expected-tip "$OLD_TIP" \
  --outgoing validator-4 --incoming fresh-member
```

Inspect the request and confirm its reported request ID through the existing offline ceremony. Use `python -m cryptogenesis.governance sign` with `--purpose approve` for an incumbent, and `--purpose proof --validator fresh-member` for each incoming credential. Each signer independently checks the history pins and request ID. Collect the fragments with `python -m cryptogenesis.governance combine`, then submit the resulting envelope.

```sh
python -m cryptogenesis submit --directory runs/membership \
  --transaction runs/signed-replacement.json
python -m cryptogenesis.multihost snapshot --directory runs/membership \
  --output runs/post-replacement.jsonl
python -m cryptogenesis.membership install --directory runs/replacement \
  --archive runs/post-replacement.jsonl \
  --expected-chain-id "$CHAIN_ID" --expected-tip "$NEW_TIP"
python -m cryptogenesis.membership attach-loopback --directory runs/replacement \
  --network runs/membership --archive runs/post-replacement.jsonl \
  --expected-chain-id "$CHAIN_ID" --expected-tip "$NEW_TIP"
```

The loopback attachment retains the authenticated checkpoint and stages the incoming endpoint configuration. Restart the local `network` command to start the additional role. Existing process supervisors can start the role directly via `LocalNetwork.start_validator`. The restarted outgoing role remains available through its last certified history.

## Qualification and limits

`python -m unittest tests.test_membership_network -v` exercises real four- and seven-validator process cohorts, detached readiness proofs, early activation refusal, independent archive pin checks, old-key-free historical restart, and successor finalization that requires the replacement. It also checks successor governance with the new roster.

The scope is fixed-count single-seat replacement. Authenticated archive installation is portable to an independently administered signer. Live roster reconfiguration of the existing independently operated SSH transport and mature BFT adaptive membership remains a separate qualification. These results do not establish deployment over independent host failure domains.

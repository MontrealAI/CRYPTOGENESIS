# Community TEST 00001 · public funding from certified height 5

This operator component has no HTTP listener. Public service remains closed.
The [H5 recovery record](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-8016564288) and [native settlement](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-8016369994) are the starting point. Never run the spent private H45 sequence.

The Founder authorized up to 100 distinct new wallets, 25 valueless TEST each plus the native 14 TEST registration fee. Starting sponsor balance 9,571. Nonces 2 through 101 inclusive. Maximum debit 3,900. Reserve 5,671. Total supply 10,000. No SOV, no additional issuance. Payments cannot replenish the quota. Abuse prevention, native finality and C$0 are conditions of activation.

## Offline reproduction

Use the stock authenticated interpreter and libraries from the [recovery guide](../browser_visitor_field/H5-RECOVERY.md). In this directory with the private proof archive and the same measured baseline run

```sh
"$PYTHON" -ISB -c 'import sys;sys.path[:0]=[sys.argv.pop(1),sys.argv.pop(1),sys.argv.pop(1)];exec(compile(open(sys.argv.pop(1),"rb").read(),"check","exec"))' "$BASELINE" "$PWD" "$PWD/../browser_visitor_field" check_h5_scope.py Community-00001-H5-Proof.tgz
```

The scope digest is `815d895bbc14e2651fa2a6bb8c549d2fbdb3a094c911742e2d3d697a61e27d81`. The live-history freshness check passed during the historical approval window. Later checks must refuse expired history. The no-write-to-chain harness uses a temporary local database, rejects all signing and dispatch and checks capacity arithmetic including exhaustion. It also checks changed terms, malformed input, oversized operations and contention. No live grant was made.

## Operator boundary

Use CommunityH5Admission only in the trusted operator process, with the pinned scope from scope_for and the independent digest above. The original disposable class remains separate. Use exactly one durable journal and one serialized signer. Preserve the journal and all ambiguous operation records on recovery. A missing prior row or an unknown receipt requires reconciliation, never an automatic resend. Never accept policy, signer callbacks or operation limits from a visitor. Do not replace dependencies in the sealed private installation.

Before live exposure independently authenticate the four retained stores, current enrolled witness authority and provider stop/cleanup coverage. Maintain an atomic verified view across signing, journal commit and dispatch. Enforce the same spending conditions inside the custody boundary. Bind the 25 TEST browser offer to the actual public service and verify the ordinary-network EN/FR flow. Require admission controls ahead of expensive verification and an independent cost ceiling. A wallet is not a unique person. Per-wallet deduplication and bounded concurrency alone cannot prevent one party from creating many wallets. No public IP logging, private administration, signing keys or recovery input at the gateway.

## Financement public

Le service public reste fermé. Plafond autorisé de 100 nouveaux portefeuilles distincts, à raison de 25 TEST et de 14 TEST de frais chacun. Débit maximal de 3 900 TEST, réserve minimale de 5 671 TEST. Les essais hors ligne ne donnent aucune autorisation de signature. Conserver le journal, vérifier la finalité native et ne jamais renvoyer une opération incertaine.

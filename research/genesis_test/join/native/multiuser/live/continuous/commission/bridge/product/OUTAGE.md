# Private TEST · Proving payments after source withdrawal

Do not activate listeners or stop an installed service from this guide. Obtain
an approved route, named operators and an outage window first. A signer-free
gateway withdrawal does not establish validator-host survival.

## Field sequence

1. Record exact software hashes and the same independently authenticated chain
   pins on the original NODE A, independent replacement B and a separate
   observer C. Use different physical hosts and network connections. A second
   process on A is insufficient. Keep TEST keys out of gateway and observer
   roles. Confirm survivor quorum and persistent signer custody before any
   validator outage. Abort if safe continuation is uncertain.
2. Validate the current chain and one earlier receipt locally. Reserve a quiet
   interval for this narrow TEST profile with three remaining block slots,
   one grant, two transfers, sufficient sponsor capacity and no other writes.
   Do not reset or raise a ceiling here. Verify B can supply the prefix. On C
   record the full verified floor and original receipt ID independently of A.
3. During the approved interval the operator withdraws A. From the participant
   network and B record failed access to A and continuing reachability of B.
   Verify absence of alternate paths to A. Log trusted UTC times, the exact
   role removed, redacted operator references and the surviving quorum. Use a
   separate witness for the outage. Record the agreed cut on B and C after
   withdrawal. Abort on a changed boundary or pending transaction.
4. Only now have the physical witness create a fresh self-custodial TEST wallet
   in a clean browser. Before submission capture a digest of its public policy
   independently on the witness device. Never transmit recovery material.
   Confirm the intended recipient and two positive amounts totaling at most
   82 TEST. Record that wallet creation followed withdrawal. A policy absent
   from the archive alone cannot prove that chronology.
5. On C create PaymentWitness with the independently captured cut, prior
   transaction ID, new policy digest, recipient and amounts. Use an exclusive
   NativeArchive follower. Claim 100 TEST and submit the two payments through
   B, waiting for native verification between actions. Keep A offline. Capture
   the three transaction IDs independently in the wallet, in order. Reconcile
   any lost acknowledgement with the original ID before a new action.
6. For each append, call observe() on the archive owner thread before accepting
   the next row. A failed observation invalidates this evidence run. Do not
   rewind the ledger or resubmit the transaction. Save the independently
   verified final floor. Stop the follower, close the archive, reopen the same
   path with independently validated pins and floor, and call confirm_reopen().
   Compare the report with the participant's local verification and a second
   independently recovered observer. Check A remains offline until the final
   receipt has been verified. Restore service only per the approved runbook.
7. Keep the raw packet private. Record only approved hashes and redacted
   references in #188. Never infer time, physical separation, host outage or
   live operation from the local report. These require external field evidence.

## Observer API

Use the same native checkout as HEADS.md. The caller retains custody of the
single writer and coordinates the three appends. This code has no network,
transaction submission or process-control capability.

```python
from payment_witness import PaymentWitness

audit = PaymentWitness(observer, cut=agreed_floor, prior=old_txid,
                       policy=public_policy_sha256, recipient=target,
                       amounts=(first_amount, second_amount))
# On the owner thread immediately after each of the three native commits
# call audit.observe() once. Then close and independently reopen.
report = audit.confirm_reopen(reopened_observer, [grant_id, first_id, second_id])
```

The digest is SHA-256 over the native canonical public policy bytes. This
profile expects the existing sponsor, fees account, grant of 100, grant fee
14 and two ordinary transfers with fee 9. A different profile or intervening
block requires separate verification. Failure does not imply ledger failure.

## Reproduce without activation

Run the existing HEADS.md check-heads.mjs command with this checkout's
check-heads.py. The test intentionally uses known historical data. It stops
the first in-memory peer, removes a disposable source database at height 5,
checks heights 6–8 and continues through height 13. Both field flags stay false.

## Français

Utiliser des machines et des connexions indépendantes. Vérifier le quorum
avant toute interruption autorisée. Après le retrait constaté de A, créer un
nouveau portefeuille TEST et conserver séparément l’empreinte publique de sa
politique. Sur B, obtenir 100 TEST et effectuer deux paiements. Sur C, vérifier
les trois opérations, les frais, les soldes et l’ancien reçu après réouverture.
Garder A hors ligne jusqu’à la vérification finale. Le rejeu historique ne
prouve ni l’arrêt physique ni la création de nouveaux paiements.

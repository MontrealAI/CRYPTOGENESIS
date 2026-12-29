# Participant fee reconciliation · disposable TEST only

An opt-in experiment for a dedicated agent account using the existing
[participant SDK](../../qualification/prague/participants/README.md).
Keep the cap, authenticated head, vault and journal inside the trusted signer.
The requester can supply only the parsed operation.

The question is whether certified Compute charges remain visible after a
fresh local journal is opened. The existing reservation journal knows about
attempts made through that database. The additional check walks the complete
verified native history to a separately selected head, including fees for
reverted operations and older receipts outside the live window. A missing
prefix or a different tip fails closed. This test uses gross signed fees on unsponsored,
fixed-fee Compute operations. It refuses sponsored participation and the
metered state profile, whose signed fee can exceed the charge after refunds.
Concurrent reservations require the full list-backed retained archive. Compact
disk-backed replay is limited to one reader. It does not price other transaction types, downstream assets or
ETH. Use a dedicated account.

The two ceilings apply independently. Adding the two totals would double-count
charges already in the journal. One new O(history size) scan is the cost per
reservation. The original signer still serializes pending requests, checks the
mandate and uses its normal wallet and authorization rules. No additional
service, appointment, protocol change or field permission is introduced.

## Run

Use the participant lab's pinned Python 3.12 and npm dependencies, Linux
x86-64, OpenSSL 3.5, libsodium, libseccomp and Node 24. Prepare the dependency
link described there. From the repository root run the following.

```bash
python -m unittest -v research.participant_fees.test_guard
work=$(mktemp -d)
python -m research.participant_fees.rehearse "$work/public"
```

Retain the final SHA-256 separately. A signer-free process can verify the six
certified blocks and the corresponding payments, nominal fees and supply.

```bash
python -m research.participant_fees.rehearse "$work/public" --pin "$PIN"
```

The expected sequence includes two runtime admissions, an escrow funded with
seven disposable units, one rule and two payments to its owner for three and
four. The first signer closes after its packet settles. The second restores the
encrypted vault with an empty journal. A ceiling one unit below the cumulative
cost must refuse before journal creation. The exact cap must allow the second
payment. Each pair of concurrent requests must return the same packet. These
local observations come from the runner. The public seals prove the included
transactions and outcomes only. Authenticate the pin independently before
trusting any external archive.

## Boundaries

This experiment uses a single operator, one machine and a quiescent history
during each reservation. It does not prove exclusive control of a copied key.
Keep the original journal with the vault and exclude the prior signer before any
real recovery. A journal can contain unresolved requests that have not appeared
in the history. Resolve them before proceeding. A stale head and a stale pin
together cannot establish freshness. An independent source must supply a
current trusted head. A separate signer that does not use this check is outside
the experiment. The ceiling remains a local policy.

## Portée en français

Essai local en TEST sans valeur. Le contrôle additionne les frais Compute
certifiés du compte de l’agent depuis l’origine, y compris ceux des opérations
annulées après inclusion. Un historique incomplet empêche toute nouvelle
réservation. Les deux plafonds s’appliquent séparément pour éviter de compter
deux fois les mêmes frais. La seconde restauration n’a lieu qu’après règlement
de la première opération. Elle ne démontre ni l’exclusion d’une clé copiée ni
une reprise sur une machine indépendante. Conserver le journal privé, vérifier
les demandes en attente et authentifier le point de contrôle séparément.

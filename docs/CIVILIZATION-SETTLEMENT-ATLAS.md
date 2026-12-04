# CIVILIZATION Ω Settlement Atlas

The installed Python experiment compares three transport policies for the same simulated offered work, four regional budgets, and exact shared request and acknowledgement bytes. The two controls give priority to requests or acknowledgements. The proposed reservation sets aside one third of available bytes for acknowledgements, then uses available residual space. The registered test requires service improvement against the stronger control on separately frozen one-week scenarios.

The [prospective plan](../qualification/superiority/settlement-atlas-plan.json) spans 1,000 to 100 trillion participants plus two larger exact-integer representation checks. It includes 50%, 80%, 90% and 99% modeled machine participation with rates of 1, 10, 100 and 1,000 intentions per second. It holds each matched case's capacity and timing constant across policies. Closed links suspend delivery and transmission. Accepted source capacity stays encumbered through the recorded acknowledgement. The terminal receipt keeps pending work, local and remote refusals, unacknowledged effects and consumed bytes separately.

The measured-floor sensitivity takes five effects from the slower of the two observed 2,400 ms seven-validator whole-worker runs and converts the observed average to a 600-second integer budgeting unit. Each modeled lane hypothetically receives that conservative unit. This calculation has no physical scale extrapolation, and the experiment makes no claim about the upper capacity of that native profile. The other two resource profiles use declared hypothetical service and transport capacities at different outage and demand conditions. All results concern a pooled model under the stated assumptions. Costs exclude real provisioning, replication contention, consensus, cryptographic work, energy and independent operators.

Run from the exact source checkout with Python 3.12 or later. Obtain the public signed-run measurement report separately and authenticate its identity using the plan's SHA-256 before use. The command checks the exact bytes again.

```sh
python -m unittest tests.test_settlement_atlas -v
python -m qualification.superiority.settlement_atlas \
  --native-report /path/to/r09-native-batching-report.json --output new-settlement-atlas.json
python -m qualification.superiority.settlement_atlas \
  --native-report /path/to/r09-native-batching-report.json --verify new-settlement-atlas.json
```

## Français

L’Atlas compare trois politiques de transport sous le même budget d’octets et la même charge offerte. Les confirmations et les requêtes partagent la capacité du lien. Une interruption suspend les livraisons, et l’opération admise reste comptabilisée jusqu’à sa confirmation. Le fichier conserve les refus, les effets en attente et les budgets consommés. Les calculs sont exacts jusqu’aux cas de représentation au-delà de 100 000 milliards de participants. La sensibilité issue des mesures natives utilise les cinq effets certifiés de l’essai local le plus lent de la fenêtre de 2 400 ms. Ces hypothèses n’établissent aucun débit opérationnel à l’échelle de la civilisation.

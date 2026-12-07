# SOVEREIGN Ω bounded TEST validator expansion

## English

The `valueless-bounded-validator-expansion-v1` profile is selected in a new sustained-round TEST genesis. A membership transaction adds one seat at its exact certified parent. The transaction carries governor quorum approval and proofs from both enrolled signature families of the incoming seat. The old validator quorum certifies the membership change before the new seat can vote. Subsequent rounds derive their quorum from the new certified roster and epoch.

The current source qualification covers growth from seven to thirteen seats, a certified payment with four current seats offline, a queued payment that settles after quorum returns, a seat replacement, and keyless restoration of the eleven certified blocks. The tested peers share one host. The profile rejects SOV, financial authority and validator economics. Open admission, automatic production sizing and independently operated regional expansion require separately qualified admission and custody policies.

```sh
python -m qualification.validation_transcendence run "$LAB/roster"
python -m qualification.validation_transcendence replay "$LAB/roster" \
  --trusted-checkpoint "$TRUSTED_CHECKPOINT" --restore "$LAB/observer"
```

Use an independently retained checkpoint for an external replay. The [portable Linux validator](SOVEREIGN-VALIDATOR-PORTABLE.md) can also replay the certified history with the bundled runtime.

## Français

Le profil `valueless-bounded-validator-expansion-v1` est choisi dans une nouvelle genèse TEST à tours continus. Une transaction d’admission ajoute un siège au point certifié exact qui la précède. Elle contient l’approbation du quorum de gouvernance et les preuves des deux familles de signatures du siège entrant. Le quorum sortant certifie le changement avant que le nouveau siège puisse voter. Les tours suivants calculent leur quorum à partir de la nouvelle liste certifiée et de son époque.

La qualification couvre le passage de sept à treize sièges, un paiement certifié avec quatre sièges hors ligne, le règlement d’un paiement en attente après rétablissement du quorum, le remplacement d’un siège et la restauration sans clés des onze blocs certifiés. Les pairs testés partagent un seul hôte. Le profil refuse SOV, l’autorité financière et la rémunération des validateurs. L’admission ouverte, le dimensionnement automatique en production et l’expansion entre exploitants indépendants exigent des politiques d’admission et de garde qualifiées séparément.

Utilisez un point de contrôle conservé par un canal indépendant pour une relecture externe. La [trousse Linux portable](SOVEREIGN-VALIDATOR-PORTABLE.md) peut aussi relire l’historique certifié avec les dépendances incluses.

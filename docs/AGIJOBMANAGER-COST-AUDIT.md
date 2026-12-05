# AGIJobManager checkpoint cost audit / Audit des coûts aux points de contrôle

## English

The audit uses the public h67 native and h70 Geth Osaka overlap archive. Obtain its SHA-256 from a trusted channel before running the audit.

```sh
python -m qualification.agijobmanager_cost_comparison \
  agijobmanager-local-overlap-public.tar.gz NEW_OUTPUT --sha256 "$TRUSTED_ARCHIVE_SHA256"
```

The audit checks the retained source and recovery receipts, identifies each signed operation, and reconciles fees for successful and refused actions. It reports exposure as the sum of mock-token units at the observed post-operation checkpoints. Native TEST atomic fees and development wei retain separate denominations. Signed envelope bytes measure serialized input size. The reports need additional observations to establish bandwidth, elapsed-time capital costs or complete operating costs.

`plan.json` fixes 24 development windows and 128 disjoint evaluation windows before the timing loop. Each arm uses the same 24 verified input rows. The reader checks integer prefix sums against a conventional in-memory scan and an indexed, warmed SQLite cumulative table. `verified.json` retains one-time setup costs and all 11 timing samples for each route. The measured audit query covers a read-only computation under common administration. Distributed service, applicable security assumptions and commercial cost need their own matched evidence.

## Français

L’audit utilise l’archive publique des mandats qui se chevauchent, à la hauteur h67 sur le réseau natif et h70 sur Geth Osaka. Obtenez son empreinte SHA-256 par un canal de confiance avant d’exécuter la commande ci-dessus.

L’audit rapproche les reçus de reprise et identifie les opérations signées. Il sépare les frais des opérations réussies et refusées. Il exprime l’exposition comme la somme des unités du jeton d’essai aux points de contrôle après chaque opération. Les frais restent libellés en unités atomiques TEST ou en wei de développement, selon le réseau. La taille d’une enveloppe mesure sa représentation sérialisée. La bande passante, le coût de l’immobilisation des fonds dans le temps et les coûts d’exploitation complets exigent des observations supplémentaires.

`plan.json` fixe 24 fenêtres de développement et 128 fenêtres d’évaluation distinctes avant le chronométrage. Les trois méthodes utilisent les mêmes 24 lignes vérifiées. L’audit compare des sommes préfixes entières à un parcours conventionnel en mémoire et à une table cumulative SQLite préchauffée et indexée. `verified.json` conserve les coûts d’initialisation et les 11 mesures de chaque méthode. L’essai porte sur le calcul de l’audit en lecture seule sous administration commune. Les services distribués, la sécurité et les coûts commerciaux exigent leurs propres preuves comparables.

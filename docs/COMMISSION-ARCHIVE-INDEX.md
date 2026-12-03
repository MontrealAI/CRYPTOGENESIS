# Commission archive verification

[Français](#français)

On a valueless native network that enrolled the commission archive, an operator can rebuild a durable proof service from certified blocks. An independent client can verify historical inclusion and absence against the archive root. The original sparse tree hash, opening terms, work identities, reviewed receipts and duplicate-content rules apply throughout. The database holds public material and needs no signer.

Obtain a trusted native checkpoint separately from the archive supplier. The checkpoint supplies the chain ID, height, terminal block ID and native state root. This example replays all signatures and derives archive roots at intervals of up to 32 blocks. Use a fresh output directory.

```sh
python -m cryptogenesis.commission_archive checkpoints ./history --pins witness.json --output ./checkpoints
for point in ./checkpoints/*.json; do
  python -m cryptogenesis.commission_archive sync ./history --checkpoint "$point" --database commissions.sqlite
done
```

A retry of the same checkpoint is idempotent. Each update takes a write lock, verifies parent continuity and commits its derived archive root atomically. More witnesses can extend the same database. To recover from loss or corruption, rebuild a fresh database from certified history. For independently run replicas, retain each operator's pinned checkpoint and compare terminal roots.

For a lookup, use the root from the independently verified checkpoint for that height and the exact record identity. The same commands cover a missing receipt and return an authenticated absence. Valid record kinds are `job`, `work`, `receipt` and `content`.

```sh
python -m cryptogenesis.commission_archive lookup --database commissions.sqlite --kind receipt --identity public-study-meter --root "$ARCHIVE_ROOT" > receipt.json
python -m cryptogenesis.commission_archive verify-lookup receipt.json --kind receipt --identity public-study-meter --root "$ARCHIVE_ROOT"
```

The proof service retains leaves and binary forks on disk. Validators still check compressed paths and native authority. The index does not move SOV, authorize commissions, change the active-work storage reservation or establish independent review of a claimed contribution. The successor transaction assembler accepts `assemble --archive-index commissions.sqlite` for chain-checked reward preparation.

## Auditing returned escrow

A valueless genesis may enroll `sov-valueless-frontier-institution-v2` under `frontier_institution`. Both genesis reserve and sponsored commissions then keep their funded order in the active reservation until an award or a return. Expiry makes a refund eligible. The escrow remains committed until an eligible signed transaction actually credits its original source.

Use the Python helpers `frontier_institution.cancel(chain, job, reason_sha256, index=index)` and `frontier_institution.refund(chain, job, index=index)` to prepare unsigned payloads with a proof from the current certified archive. Cancellation still requires the governors’ quorum and the commissioned worker’s consent. A refund request may be submitted by a signed ordinary account after expiry or when the preceding milestone has been refunded. The caller cannot select the destination.

The same `lookup --kind receipt` and `verify-lookup` commands above authenticate both outcomes. Read `reward_height` for an award. A return contains `return_height`, `resolution`, the signed parent, requester and the original economic terms. For cancellation it also includes the governors who approved it and the committed reason. The signed history distinguishes expiry from a refunded prerequisite. Each identity has one terminal leaf. Validate the receipt against a separately trusted archive root even after the active order is pruned. Under the original institution v1, audit returns by replaying certified history.

Reproduce the end-to-end valueless test from the source checkout with the Compute dependencies installed.

```sh
python -m unittest discover -s tests -p test_monetary_institution.py -v
```

### Existing v1 histories

**Release decision. A v1 institution continues under v1.** Its genesis fixes the institution profile and the hash of that genesis identifies the chain. The existing `advance_profile` stages admit Compute and commerce. The `admit_capability` registry requires an active authority slot and the corresponding reviewer policy enrolled at genesis. The constitution classifies economic implementation as eligible for ordinary review, but the v1 registry has no institution slot or reviewer for native escrow-return admission. Its verification seat evaluates software outside finality. A new mandatory witness changes which native transactions validators accept. The constitutional amendment procedure for admitting additional authority is still unimplemented. [Ledger](../cryptogenesis/ledger.py) · [Registry](../cryptogenesis/evolution_registry.py) · [Constitution](../cryptogenesis/evolution_constitution.py) · [Profile stages](MONETARY-CONTINUITY.md)

To establish a v1 handoff baseline, retain the original genesis, certified seals, separately authenticated terminal pins and the derived archive root. Replay the source and audit the escrow by funding source at each checkpoint.

```sh
python -m cryptogenesis.monetary_audit ./history/genesis.json ./history/seals \
  --pins ./trusted/witness.json > v1-supply-and-escrow.json
```

The v1 archive authenticates orders and awards. Historical cancellations and refunds are evidenced by their certified transactions. An expired order may disappear from v1 active storage while its Job still holds principal. A future migration must reconstruct each outstanding signed order, including its original worker, amount, criteria, expiry and funding source, and match it to the exact native Job. An absent receipt at the old root cannot distinguish an unpaid order from a refund. Any subsequently authorized transition requires the predecessor’s admitted authority, a pinned activation block and state root, reconciled Jobs and custody, and a reproducible boundary between earlier replay evidence and new receipts. An ambiguous obligation or missing authority keeps the predecessor in force.

## Français

Sur un réseau d’essai sans valeur ayant inscrit les archives de commissions, on peut reconstruire un index sur disque à partir des blocs certifiés. Le vérificateur peut contrôler la présence ou l’absence d’un mandat contre la racine authentifiée. Aucune clé de signature n’est requise. Les droits de dépense, les conditions d’acceptation et les limites de la réserve restent ceux du protocole natif.

Obtenez le point de contrôle auprès d’une source de confiance distincte. Il comprend l’identité de la chaîne, la hauteur et les engagements du bloc terminal et de l’état. Les deux premières commandes ci-dessus vérifient la finalité et produisent des points de contrôle espacés d’au plus 32 blocs, puis construisent la base. Chaque mise à jour vérifie le bloc parent et la racine avant de valider la transaction sur disque. La reprise au même point est idempotente. Après perte ou corruption de la base, reconstruisez-la dans un nouveau fichier à partir de l’historique certifié.

Utilisez la racine obtenue auprès du vérificateur pour la variable `ARCHIVE_ROOT`. Les deux dernières commandes exportent et vérifient un reçu. Les recherches prennent en charge les mandats, les identités du travail, les reçus et les empreintes de contenu. L’index conserve les feuilles et les bifurcations de l’arbre sur disque. La capacité des mandats simultanés et l’évaluation indépendante des contributions relèvent de qualifications distinctes.

### Vérifier les retours de séquestre

Un réseau d’essai peut inscrire `sov-valueless-frontier-institution-v2` dès sa genèse. Un mandat de la dotation initiale ou du fonds parrainé reste comptabilisé tant que le séquestre détient le principal, y compris après l’échéance. Une annulation exige le quorum des gouverneurs et le consentement du travailleur. Après l’échéance ou le remboursement du jalon précédent, un compte ordinaire peut présenter une demande signée. Le principal retourne à sa source. Les deux fonctions Python indiquées ci-dessus préparent les données à signer à partir de l’index certifié.

Les commandes `lookup --kind receipt` et `verify-lookup` authentifient le résultat même après le retrait du mandat de l’état actif. Un paiement porte le champ `reward_height`. Un retour porte `return_height`, `resolution`, le parent signé, le demandeur et les conditions d’origine. Une annulation enregistre aussi les approbateurs et l’empreinte du motif. L’historique signé permet de distinguer l’expiration du remboursement d’un jalon préalable. Vérifiez la racine par un canal de confiance indépendant. Pour l’ancien profil v1, rejouez l’historique certifié afin de vérifier les remboursements. La commande de test ci-dessus reproduit ce parcours avec des unités sans valeur.

### Continuité des historiques v1

**Décision de mise en service. Une institution v1 conserve ses règles v1.** Le choix du profil figure dans la genèse et son empreinte identifie la chaîne. Les étapes `advance_profile` admettent le calcul et le commerce. Le registre `admit_capability` exige une compétence active et le vérificateur inscrit dès la genèse. La constitution classe l’implémentation économique parmi les changements ordinaires admissibles à l’examen. Toutefois, le registre v1 ne possède aucune compétence autorisant la modification des règles natives de restitution du séquestre. Son vérificateur logiciel intervient hors finalité. La procédure d’amendement permettant d’inscrire une autorité supplémentaire reste à mettre en œuvre.

Conservez la genèse originale, les blocs certifiés, un point de contrôle authentifié séparément et la racine des archives. La commande ci-dessus reconstitue le bilan à chaque hauteur. Les transactions certifiées prouvent les remboursements historiques. Un mandat v1 expiré peut quitter l’état actif tandis que son séquestre conserve le principal. Une éventuelle transition devra rapprocher chaque mandat signé et son financement du Job natif correspondant. L’absence d’un reçu à l’ancienne racine peut correspondre à un mandat impayé ou remboursé. Toute activation future doit identifier l’autorité admise par le régime précédent, le point de contrôle d’activation, la correspondance des engagements et la frontière entre anciennes preuves par relecture et nouveaux reçus. Toute ambiguïté maintient le régime précédent en vigueur.

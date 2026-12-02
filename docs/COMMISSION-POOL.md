# Native-funded procurement rounds · Marchés financés en unités natives

[English](#english) · [Français](#français)

## English

A sponsor can fund an entire public, prospective procurement roster in one native Prague creation transaction. Each named order has a beneficiary, a 32-byte acceptance-specification digest and a positive integer amount. Its position, terms and amount enter a Merkle-sum tree. Contract creation requires exactly the root sum in existing native units. Native signatures authorize the sponsor and both reviewers. The sponsor and both reviewers must be different. The roster preparation tool also checks that all payees hold separate native aliases from this panel. Verify addresses against the certified native account registry before funding.

The first reviewer records a result digest. The second reviewer verifies the same result and formula for that order, then authorizes its transfer. Either reviewer can clear a pending verdict. The contract pays a settled position once. The sponsor can recover the outstanding balance at or after the committed certified block height. A partition can delay that height. Reviewers can withhold service. The key policies, the roster, the evidence content and the ownership affiliations require separate evaluation. Preserving the complete roster gives recipients the data needed to reconstruct their individual proofs. An offline digest alone does not assure public availability.

The separate valueless campaign generates 4,097 distinct prospective test orders, verifies every inclusion proof, settles the first and last orders and recovers the remaining 4,095 units. It exercises changed terms, unauthorized or unmatched reviews, duplicate settlement, underfunding and expiry. SQLite processes the same signed instructions using durable transactions, explicit authorization and indexed records. The command reports measured costs for both approaches. One organization controls the test roles. The synthetic arithmetic results supply no evidence of customer demand or commercial work. The original native Frontier Reserve has no connection or spending authority in this contract. Anyone relying on legal rights, real funds or genuinely independent acceptance needs separate commissioning.

The roster builder checks unique specification digests within this pool. Native execution enforces a single payout per committed position and separates the sponsor, two reviewer addresses and payee. The native Frontier Reserve separately archives work and accepted content identities. A payment in this application does not register a cross-pool exclusion in that reserve. A sponsor requiring ecosystem-wide exclusivity must verify existing receipts and obtain the appropriate agreement and authority before funding.

### Run and verify

Install the repository's pinned Prague dependencies on Linux. Run the first command from the exact clean Git revision being evaluated. Save the reported chain ID, final height, tip and root independently before replay. A verifier can then use the public genesis, seal directory and roster without the signing keys. The campaign records observations from physical execution and a reproducible controlled workload. Its first pass signs transactions and writes certificates. The SQLite timing includes validation of the existing signatures, database writes and matching outcomes.

```sh
python -m qualification.commission_pool_campaign run /tmp/procurement-round
python -m qualification.commission_pool_campaign verify /tmp/procurement-round --pins /trusted/procurement-pins.json
python -m qualification.commission_pool /tmp/procurement-round/roster.jsonl inspect
python -m unittest discover -s tests -p test_commission_pool.py
```

Use the profile's usual unsigned native wallet flow. Each line of the roster JSONL file contains exactly `payee`, `spec` and `amount`. A signer checks the role, destination, amount, trusted code commitment, gas budget, certified head and independently retained result before signing.

```sh
python -m qualification.commission_pool orders.jsonl fund --sponsor "$SPONSOR_ALIAS" --first "$FIRST_ALIAS" --second "$SECOND_ALIAS" --expiry "$CERTIFIED_HEIGHT"
python -m qualification.commission_pool orders.jsonl review --to "$VERIFIED_POOL" --index "$ORDER" --evidence "$RESULT_DIGEST"
node qualification/prague/build.cjs /path/to/pinned/node_modules commission
git diff --exit-code -- qualification/prague/commission-pool.json
```

Each proof has 13 siblings. A pool accepts 1–8,192 positions and at most 32 pending first reviews at once. Review and payment use bounded proof work, a temporary verdict and a 256-position paid bitmap word. The current native profile supports up to 96 storage slots per contract and 16 EVM accounts in its complete world. Creating more pools consumes these shared resources. Expiry closes a round and retains its state. Cross-pool duplicate work, reviewer collusion and reviewer independence require external controls. These are application procurement commitments. Individual native Frontier commission records, reserve permissions and the native monetary constitution use their existing paths.

## Français

Un commanditaire peut financer d’un seul coup un registre prospectif de commandes sur la machine virtuelle Prague admise par la chaîne native. Chaque commande fixe le bénéficiaire, l’empreinte des critères de réception et un montant positif. Un arbre de Merkle engage les positions, les conditions et les sommes. Le déploiement exige le montant total exact en unités existantes. Le commanditaire et les deux évaluateurs utilisent trois comptes natifs distincts. L’outil de préparation vérifie que chaque bénéficiaire est distinct de ces trois rôles. Vérifiez les alias dans le registre de comptes certifié avant tout financement.

Le premier évaluateur consigne l’empreinte du résultat. Le second approuve la même empreinte, pour la même commande, ce qui exécute le paiement. Chaque évaluateur peut annuler un avis en suspens. Le contrat paie chaque position une seule fois. À la hauteur de bloc certifiée prévue, le commanditaire peut récupérer le solde impayé. Une partition peut retarder cette échéance. Les évaluateurs peuvent cesser de participer. Conservez le registre complet, les résultats et les références de confiance indépendamment. L’empreinte d’un fichier ne garantit pas sa disponibilité.

La campagne sans valeur finance 4 097 commandes de calcul distinctes, vérifie chaque preuve, paie la première et la dernière commande et restitue les 4 095 unités restantes. Elle vérifie le refus des conditions modifiées, des autorisations insuffisantes, du double paiement et du remboursement prématuré. La comparaison SQLite utilise les mêmes instructions signées et des transactions durables. Le compte rendu contient les temps et coûts observés. Une même organisation administre les clés de cet exercice. Les résultats synthétiques n’établissent aucune demande commerciale. Le contrat ne dispose d’aucune autorité sur la Réserve FRONTIER native.

Les commandes ci-dessus génèrent le registre, reconstruisent l’historique depuis des références conservées séparément, préparent des messages non signés et reproduisent le bytecode avec Solidity 0.8.30. Pour chaque signature, contrôlez le rôle, les preuves, le montant, le code, le destinataire, la limite de gaz et le point de contrôle. Le fichier JSONL contient un bénéficiaire `payee`, une empreinte `spec` et un montant `amount` par ligne.

La preuve compte 13 niveaux. Un contrat accepte de 1 à 8 192 positions et 32 examens en suspens à la fois. Le profil actuel accorde 96 emplacements de stockage par contrat et 16 comptes EVM pour l’ensemble du système. Chaque nouveau contrat consomme une partie de ces ressources et les états clos restent conservés. L’indépendance organisationnelle, la collusion, les doublons entre contrats et les droits juridiquement opposables nécessitent des contrôles distincts. La constitution monétaire et les contrôles de dépenses de la Réserve native continuent de s’appliquer à leurs mécanismes respectifs.

Le constructeur du registre exige des empreintes de spécification uniques pour ce fonds. Le contrat autorise un seul paiement par position et distingue le commanditaire, les deux adresses d’évaluation et le bénéficiaire. La réserve native conserve séparément les identités du travail et du contenu accepté. Pour exiger une exclusivité entre plusieurs fonds, le commanditaire doit vérifier les reçus existants et obtenir les accords et autorisations nécessaires.

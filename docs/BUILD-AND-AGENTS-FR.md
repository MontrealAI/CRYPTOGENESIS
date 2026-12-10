# Développer des applications et autoriser des agents

[Démarrage avec GENESIS ∞](GENESIS-PARTICIPATION-FR.md) · [English](BUILD-AND-AGENTS-EN.md) · [Interfaces lisibles par machine](agent-interfaces.v1.json) · [Guide d’exploitation TEST historique](START-HERE-FR.md)

<a id="developers"></a>

## Créer une première intégration

Sous Linux, partez de l’archive source authentifiée de GENESIS ∞ v1.0.0 ou d’une copie de travail épinglée à la [révision publiée](GENESIS-PARTICIPATION-FR.md#verify). Associez chaque exemple à la révision qui fournit ses interfaces et ses données d’essai. Utilisez CPython 3.12 ou ultérieur et des fournisseurs validés par `doctor`. Pour les historiques Compute, utilisez aussi les versions épinglées de Wasmtime et des bibliothèques de témoins, Bubblewrap, libseccomp et un hôte autorisant le profil d’isolation qualifié. L’installation de l’option Compute nécessite un index approuvé ou un dépôt local de paquets vérifiés. Le portefeuille de base n’exige pas ces compléments.

```sh
python3 -m venv .dev
. .dev/bin/activate
python -m pip install '.[compute,witness]'
python -m cryptogenesis doctor
python -m unittest -v tests.test_public_protocol_continuity tests.test_public_evolution_commands
sovereign-omega-asset --help
sovereign-agent --help
```

| Répertoire ou interface | Usage |
|---|---|
| `cryptogenesis/` | Autorisations natives, rejeu, SDK du portefeuille, interfaces publiques. Pour préparer un transfert, vérifiez chaîne, compteur, frais, échéance, destinataire et politique de signature active. |
| `sovereign_compute/` | SDK Compute, profil Wasm, contrats, actifs Ω, marché, commandes de services et mandats circonscrits. L’adaptateur Prague a ses propres versions et son périmètre qualifié. |
| `qualification/`, `tests/`, `evidence/` | Producteurs exécutables, tests canoniques et jeux d’essai publics. L’archive source comprend les données des exemples. |
| `deploy/`, `pyproject.toml` | Installation, services, compléments Python exacts et points d’entrée en ligne de commande. |
| `cryptogenesis.wallet_sdk`, passerelle HTTPS | Préparez et simulez sur une tête vérifiée; le portefeuille examine et signe ses rôles. Consultez `GET /v1/head` et `GET /v1/transactions/{id}`, puis vérifiez indépendamment les certificats. La soumission native attend une enveloppe signée. [SDK et référence HTTP](SOVEREIGN-WALLET-SDK.md) |

Choisissez un nouveau nom de répertoire pour le scénario complet. Le producteur inscrit un service d’inventaire sous licence, un acheteur, des réviseurs, un délégué aux pouvoirs limités et un successeur conservé. Le titulaire signant directement et la facture classique signée servent de comparateurs pour le même travail. Le lecteur vérifie chaque page de découverte ainsi que le droit d’exploitation de l’acheteur. Il ne prend aucune clé et n’envoie aucune transaction.

```sh
python -m qualification.public_commerce run runs/stock > stock-result.json
python docs/example-agent-query.py runs/stock --pins runs/stock/pins.json
```

Le rapport doit compter 34 lignes synthétiques, une file de 14 articles en déficit et zéro reçu de client tiers. Le lecteur renvoie `verified: true`, la hauteur 55, le contrat 1 et son droit d’exploitation actif. Il parcourt quatre pages, dont des pages examinant des emplacements libres, avant le curseur terminal. L’absence d’une description scellée ou d’une page, ou une empreinte finale différente, invalide la lecture. Les engagements produits lors de votre propre essai permettent le rejeu local. Pour un tiers, obtenez les engagements voulus indépendamment et relancez le vérificateur :

```sh
python -m qualification.public_commerce verify runs/stock --pins "$TRUSTED_STOCK_PINS"
```

Une licence signée accorde une permission précise sur un réseau et à une hauteur donnés. Le titre juridique et la livraison physique demandent des justificatifs distincts. [Actif et licence](OMEGA-ASSETS.md#français) · [Étude économique et comparateurs](MONETARY-RESEARCH-FR.md) · [Contribuer au projet](https://github.com/MontrealAI/CRYPTOGENESIS/blob/sovereign-testnet-v0.1.0-rc.1/CONTRIBUTING.md)

<a id="agents"></a>

## Lire l’état, proposer un travail et reprendre une tâche

Commencez par le [répertoire d’interfaces lisible par machine](agent-interfaces.v1.json). Il précise les commandes, les champs JSON et l’autorité nécessaire pour chaque opération. Essayez d’abord [le lecteur sans clé](example-agent-query.py). Il charge `chain_id`, `height`, `tip` et `root` depuis les engagements conservés, rejoue l’historique signé, vérifie chaque page avec le curseur attendu puis contrôle la licence du compte. Une correspondance dans le catalogue repère une capacité. Consultez séparément la décision `can_operate`.

| Étape | Autorisation et résultat |
|---|---|
| Découvrir | `discover-page` prend le compte, l’objectif, l’unité et les descriptions scellées des titulaires. Vérifiez chaque page avec `verify-discovery-page` jusqu’à `next: null`. Conservez les mêmes critères et engagements. |
| Confier un mandat | La commande précise le livrable, le prestataire, le réviseur, l’arbitre, l’échéance et le financement. Figez les critères avant le travail. L’acceptation certifiée débloque le règlement convenu. Un dépôt non signé ou une autoévaluation positive ne déclenche aucun paiement. |
| Fixer les limites | Le titulaire prépare `mandate-grant` avec portée, échéance, plafond par opération et plafond total, avec limites facultatives d’usage ou d’étape. Relisez à la tête courante et signez explicitement le mandat exact. Chaque action reste soumise à la signature du délégué inscrit et à l’admission native. |
| Proposer puis soumettre | Utilisez `mandate-act` pour l’action autorisée. Avant signature, contrôlez acteur, portée, bénéficiaire, prix, frais, dépenses cumulées et échéance. Transmettez uniquement la proposition non signée à la boîte de révision locale. Tenez les phrases secrètes hors de tout processus de recherche. |
| Reprendre ou révoquer | Conservez le journal d’étapes privé. Synchronisez, consultez `mandate-status` ou `mandate-stages`, identifiez les étapes déjà certifiées, puis préparez `mandate-next`. Le titulaire peut signer `mandate-revoke`. Après certification, tout nouvel usage est refusé; frais, factures et travaux antérieurs restent dans l’historique. |
| Évaluer | Recalculez le résultat et reliez les preuves au mandat exact et à ses critères. Des clés distinctes dans un essai local démontrent la séparation des rôles dans le protocole. L’indépendance administrative et la demande de clients externes exigent d’autres preuves. |

Le code successeur ajoute deux commandes en lecture seule pour reprendre un travail interrompu. Un producteur exécute `mandate-proof` avec `{"grant": "<identifiant>"}` après avoir revérifié les certificats natifs. Obtenez l’identifiant de chaîne, la hauteur, l’empreinte du bloc final et la racine d’état auprès d’une source de confiance distincte. Transmettez la preuve dans `{"grant": "<identifiant>", "proof": <objet-preuve>, "max_blocks": 8, "after": 0}` à `mandate-resume` avec les chemins habituels `--history`, `--pins`, `--input` et un journal privé `--journal`. Relancez la commande dans un nouveau processus tant que le résultat indique `catching-up`. Chaque appel lit au plus le nombre choisi de certificats, de 1 à 32. Le client authentifie les blocs en remontant depuis l’empreinte retenue, reconstitue ensuite les étapes dans l’ordre chronologique et vérifie leur cumul par rapport au mandat certifié. Le résultat final fournit la progression et au plus 32 reçus. Pour lire la page suivante, donnez à `after` le numéro de la dernière étape reçue. Conservez le journal local sous contrôle privé. La commande `mandate-status` permet toujours de vérifier indépendamment toute la finalité. [Coordonner plusieurs mandats natifs sous un plafond global signé](MISSION-COMPOSITION.md#français)

Les schémas natifs et l’aide correspondent à la version installée. Un parent modifié, un mandat expiré, un fournisseur absent ou une limite atteinte impose de renouveler les preuves ou d’arrêter. L’agent n’a pas de droit implicite sur la gouvernance, l’émission, les clés de trésorerie ou d’autres portefeuilles. [Preuves économiques et agents](PUBLIC-TESTNET-MATRIX.md#français) · [Formats du portefeuille](SOVEREIGN-WALLET-SDK.md) · [Évaluation productive indépendante](PRODUCTIVE-FRONTIER.md)

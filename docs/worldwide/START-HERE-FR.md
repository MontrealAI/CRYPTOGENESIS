# Centre de déploiement international

**Choisissez une version immuable sans valeur financière.** Consultez les [installations observées](RELEASE-AND-SUPPORT-MATRIX-FR.md#published-releases) et [authentifiez l’étiquette que votre autorité a retenue](VALIDATOR-OPERATOR-GUIDE-FR.md#select-release). L’exemple RC.5 daté permet une comparaison historique.

**La sauvegarde planifiée RC.6 d’origine a échoué dans le profil systemd testé sous Ubuntu 24.04.5.** La minuterie horaire a lancé le service, qui a quitté avec le code 1 avant de créer un instantané. La procédure propre à la version décrit la reprise manuelle sans clé et le complément local vérifié pour RC.6. La mise en service physique et la reprise automatique sur un site exigent encore une sauvegarde planifiée réussie et une restauration indépendante sur place. [Procédure par version et preuves](DISASTER-RECOVERY-FR.md#scheduled-backups)

<a id="objectives"></a>

## Que voulez-vous faire ?

<!-- routes -->
- [Explorer le registre sans fonds](START-HERE-FR.md#explore)
- [Installer et utiliser un portefeuille](START-HERE-FR.md#wallet)
- [Authentifier une version publiée](VALIDATOR-OPERATOR-GUIDE-FR.md#select-release)
- [Exploiter un observateur sans clé de signature](WITNESS-AND-ARCHIVE-GUIDE-FR.md#observer)
- [Exploiter un validateur inscrit](VALIDATOR-OPERATOR-GUIDE-FR.md#validator)
- [Mettre en service un groupe international de validateurs](WORLDWIDE-DEPLOYMENT-FR.md#international)
- [Vérifier l’historique de propriété et de règlement](WITNESS-AND-ARCHIVE-GUIDE-FR.md#history)
- [Déployer une application programmable](START-HERE-FR.md#application)
- [Intégrer une chaîne existante](START-HERE-FR.md#blockchain)
- [Qualifier la migration cryptographique d’une institution financière](START-HERE-FR.md#institution)
- [Exploiter un nœud de recherche défensive](WORLDWIDE-DEPLOYMENT-FR.md#research)
- [Se rétablir après une panne](DISASTER-RECOVERY-FR.md#recovery)
- [Mettre en service un profil financier](PRODUCTION-COMMISSIONING-FR.md#financial)
<!-- /routes -->

**Comprendre.** Un portefeuille signe une instruction. Les validateurs la vérifient et certifient sa position dans l’historique. Les témoins signent un point de contrôle qui lie cet historique à un état. Le lecteur obtient une empreinte de confiance par un autre canal et vérifie les preuves. L’archiviste conserve les données publiques nécessaires au rejeu.

**Installer et vérifier.** Utilisez votre étiquette autorisée et les empreintes conservées séparément. L’[installation RC.5 de référence](VALIDATOR-OPERATOR-GUIDE-FR.md#release) donne un exemple reproductible du 3 décembre 2026. **Exploiter et rétablir.** Choisissez un [profil autorisé](RELEASE-AND-SUPPORT-MATRIX-FR.md#profiles), convenez des [hypothèses de confiance](PRODUCTION-COMMISSIONING-FR.md#security) et répétez [la restauration](DISASTER-RECOVERY-FR.md#recovery).

Pour un changement de clés, suivez la [procédure d’évolution cryptographique](CRYPTOGRAPHIC-EVOLUTION-FR.md#crypto-evolution). Pour la garde partagée, une divergence de têtes ou une interruption de service, consultez le [guide de sécurité et de gestion d’incident](SECURITY-AND-THREAT-MODEL-FR.md#threat-model).

<a id="explore"></a>

## Explorer et comprendre les incitatifs

L’[explorateur public](https://montrealai.github.io/CRYPTOGENESIS/) présente un instantané archivé. Pour un premier transfert local, utilisez un nouveau répertoire privé et deux terminaux. Le guide couvre la création des comptes d’essai, la soumission du transfert et la vérification du reçu certifié. [Première transaction locale](../START-HERE-FR.md#quick-start)

Bitcoin rémunère les mineurs qui contribuent à la production de blocs par une preuve de travail. La Preuve de capture de la frontière suit une procédure d’achat distincte. Un commanditaire finance un droit défini, un évaluateur vérifie les preuves remises et le registre peut certifier un paiement ou un remboursement. Une tentative infructueuse d’amélioration a ainsi entraîné le remboursement de sa récompense d’essai. Une contribution ne confère aucune voix de consensus. [Preuves et catégories de récompenses](../PROOF-OF-FRONTIER-CAPTURE-FR.md)

<a id="wallet"></a>

## Utiliser un portefeuille

Authentifiez le paquet de votre plateforme au moyen du manifeste signé de l’étiquette choisie. Confirmez le système d’exploitation, l’architecture et les prérequis d’exécution propres à cette version. Suivez le guide de cette plateforme. Une fois le paquet Python installé, `sovereign-wallet --launch` ouvre une session locale. Importez le profil réseau inscrit et confirmez son empreinte par un autre canal. Créez un coffre chiffré et conservez séparément sa sauvegarde et sa phrase secrète. Confirmez le destinataire, le montant, les frais, l’expiration et la chaîne. Exigez une inclusion certifiée après soumission. [Installation et récupération](../WALLET-FR.md) · [Limites par plateforme](RELEASE-AND-SUPPORT-MATRIX-FR.md#platforms)

<a id="application"></a>

## Déployer une application à ressources comptabilisées

Utilisez une chaîne d’essai temporaire, un compte autorisé pour le déploiement et les versions de moteurs admises par la version. Choisissez le profil natif, EVM ou WebAssembly qui admet les opérations requises. Compilez l’exemple, examinez ses limites et son identité, déployez-le, invoquez-le, puis rejouez le reçu et vérifiez l’état et les frais. [Procédure de développement](../BUILD-AND-AGENTS-FR.md#developers) · [Profils d’exécution](../UNIVERSAL-PROGRAMMABILITY-FR.md)

<a id="blockchain"></a>

## Intégrer une chaîne existante

Commencez par un inventaire public ou synthétique autorisé et une reconstruction en lecture seule à partir d’empreintes conservées séparément. Le propriétaire de la chaîne détermine le point d’intégration, l’autorité de changement, les conditions de retour et l’évaluateur. La conservation des autorisations historiques précède toute migration d’essai. [Procédure d’intégration de chaîne](../BLOCKCHAIN-INTEGRATION-FR.md)

Le kit hors ligne contient les exemples publics et le module Python minimal sous `sources/`. Depuis ce répertoire, exécutez ce contrôle en lecture seule. Il retourne `matched_exports: 1` pour l’exemple public. Suivez la procédure liée pour un export de restauration obtenu séparément.

```bash
python3 -m cryptogenesis.blockchain_integration bitcoin-mainnet examples/blockchain-integration/bitcoin-mainnet.json
```

<a id="institution"></a>

## Qualifier une migration institutionnelle

Travaillez dans l’environnement de l’institution. Nommez le responsable du système, le dépositaire des preuves et l’autorité d’approbation. Évaluez les dépendances de signature et de certificats, les obligations d’archives, les fournisseurs, l’ordre de migration, les essais de bascule et le rétablissement. Conservez les entrées sensibles sur place et communiquez uniquement un reçu public révisé. [Procédure institutionnelle](../FINANCIAL-INSTITUTION-INTEGRATION-FR.md) · [Évaluation portable](../CRYPTOGENESIS-GLOBAL-FR.md)

Depuis `sources/portable/cryptogenesis_assess/` dans le kit, exercez le spécimen public ci-dessous. Le rapport consigne les priorités déclarées et les preuves manquantes. L’institution doit fournir ses propres preuves de performance et d’approbation.

```bash
python3 cryptogenesis_assess.py assess examples/inventory.json --policy examples/policy.json --evidence-dir examples/evidence --as-of 2026-12-03
```

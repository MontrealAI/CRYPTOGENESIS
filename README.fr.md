# 🌌♾️ CRYPTOGENESIS Ω

**Beyond Quantum Resistance. Toward Superintelligent Cryptographic Resilience.**

*Au-delà de la résistance quantique. Vers une résilience cryptographique superintelligente.*

[English](README.md) · **Français**

## La mission

Construire une infrastructure blockchain capable de s'adapter lorsque les hypothèses cryptographiques changent : préserver la propriété légitime, remplacer les protections vulnérables et rétablir la redondance de protection.

L'ambition est une infrastructure de survie cryptographique pour l'ère de la superintelligence. Le travail d'ingénierie commence par des hypothèses explicites, des expériences reproductibles et des résultats vérifiables de manière indépendante.

**Anticiper la percée. Évoluer plus vite que la menace. Protéger l'avenir.**

## Réseau d'essai local GENESIS

Quatre processus validateurs produisent des certificats de quorum et conservent un registre sur l'interface de bouclage. La politique de signature active protège chaque opération, proposition de bloc et vote des validateurs. GENESIS démarre avec Ed25519, ML-DSA-44 et SLH-DSA-SHA2-128s. L'autorisation de propriété exige deux familles distinctes. La création d'un compte et l'inscription de nouvelles clés exigent une preuve de possession de chaque nouvelle clé.

Prérequis techniques : Python 3.11+, OpenSSL 3.5+, libsodium, Git et Make.

```sh
make bootstrap
make test
make testnet
```

Ouvrez [la console locale](http://127.0.0.1:8080) et sélectionnez « Français ». Créez un portefeuille, recevez 100 unités d'essai sans valeur, faites un transfert vers `bob`, consultez le bloc, puis préparez et testez la récupération. La console lance des chaînes jetables distinctes pour l'expérience de survie. Les observations du réseau actif et les résultats expérimentaux sont affichés séparément. Arrêtez les services avec Ctrl+C.

```sh
make catastrophe
make verify
make benchmark
make research
make integration
make release
```

`make catastrophe` consigne les certificats publics et les observations des trois expériences dans `.genesis/survival.json`. `make verify` authentifie les certificats depuis la genèse et recalcule l'état. Relancez l'expérience pour reproduire les refus et le rattrapage d'un validateur. La recherche s'exécute hors ligne dans un cycle borné. `make integration` montre comment appliquer la politique à des approbations Git. À partir d'une copie Git propre, `make release` produit une archive associée au commit et sa somme SHA-256. Pour la qualification conteneurisée, construisez l'image avec `docker build -t cryptogenesis-genesis .`, puis exécutez `docker run --rm --network none cryptogenesis-genesis make bootstrap test catastrophe verify research integration`.

Le répertoire `.genesis/` contient des secrets locaux d'essai. Gardez-le privé. Conservez le stockage de chaque validateur avec ses clés. N'exécutez jamais deux processus qui partagent une clé de validateur et ne restaurez pas d'ancien état de sa base. Un nouveau répertoire crée un réseau distinct avec ses propres clés. Les membres et le proposant sont fixes. Le réseau s'arrête lorsque le proposant ou le quorum ne peut progresser de façon sûre. La récupération préparée exige deux clés de récupération intactes. Après le retrait d'une famille, deux familles restantes permettent de poursuivre l'exploitation. Il reste à qualifier une défense indépendante de remplacement et à établir l'aptitude au réseau principal.

Consultez le [bilan et le guide d'exploitation](docs/RELEASE.fr.md), le [protocole et les hypothèses](docs/PROTOCOL.fr.md), et l'[inventaire des dépendances](docs/DEPENDENCIES.md).

## Priorités de conception

- **Diversité cryptographique :** évaluer des familles de signatures distinctes et des règles d'autorisation tolérant la défaillance modélisée d'une famille.
- **Agilité cryptographique :** permettre le remplacement des algorithmes, des clés et des politiques de sécurité par des transitions explicites et authentifiées.
- **Migration préparée :** établir les moyens de récupération et les règles de propriété avant que les signatures d'autorisation existantes deviennent falsifiables.
- **Mises à niveau vérifiées :** exiger une évaluation reproductible, un examen indépendant et une décision de gouvernance autorisée avant toute activation.
- **Recherche assistée par l'IA :** utiliser l'IA pour examiner les faiblesses et proposer des améliorations, sans accès illimité aux clés privées ni pouvoir autonome sur la production.

## Premier objectif : survivre, migrer, rétablir

Dans un modèle de menace publié, simuler la compromission complète d'une famille de signatures.

L'expérience devra démontrer que :

1. Un attaquant capable de falsifier les signatures de cette famille ne peut autoriser un transfert ou une modification de politique illégitime.
2. Les propriétaires légitimes peuvent migrer grâce aux règles d'autorisation restantes.
3. La migration rejette le rejeu, la rétrogradation de sécurité et la substitution des clés de récupération.
4. Le système retire la famille compromise et rétablit la redondance de protection prévue.
5. Des scénarios d'échec révèlent les configurations où la protection de la propriété ou la disponibilité de la migration ne tient plus.

GENESIS vérifie la survie et la migration. Le rétablissement de la redondance reste à démontrer. Le protocole précise les hypothèses de protection des clés, d'implémentation et de consensus.

## Premières étapes

- [x] Définir le modèle de menace, les règles d'autorisation et la machine à états de migration.
- [x] Construire un registre exécutable minimal et un simulateur de compromission isolé.
- [x] Publier des résultats reproductibles, les contre-exemples et les limites.
- [x] Étendre l'expérience au consensus distribué et aux mises à niveau du réseau.
- [ ] Faire réaliser un examen indépendant avant d'envisager un déploiement avec des actifs réels.

**Construire maintenant. Vérifier sans relâche. Évoluer continuellement.**

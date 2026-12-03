# Utiliser une allocation pendant la déconnexion d’un domaine

[English](STELLAR-DOMAIN-ESCROW.md)

Pendant une interruption de communication simulée, un domaine distant a enregistré deux décisions. Après le rétablissement du lien, cinq blocs natifs certifiés ont attesté trois dépôts, un paiement de 17 unités d’essai et un remboursement autorisé de 5 unités. Le troisième lot est resté ouvert avec 11 unités de principal et 2 unités de provision pour frais après quatre années simulées sans décision. La masse monétaire est restée à 260 000 unités à chaque transition. L’expérience a utilisé un hôte Linux, des clés jetables et des comptes sans valeur financière. [Historique signé, empreintes de confiance et reçu de vérification](evidence/stellar-domain-escrow/)

## Les trois niveaux de finalité

Chaque lot définit d’avance son origine, sa destination, son commanditaire, son bénéficiaire, son montant, sa provision pour frais, son compte séquestre exclusif et sa version de protocole. L’origine vérifie le financement certifié, enregistre l’autorisation dans son journal SQLite et la signe avec ses deux clés d’attestation. La destination rejoue les certificats natifs, vérifie les signatures et inscrit son acceptation. Pendant une coupure, elle peut enregistrer un seul choix irrévocable, l’utilisation locale (USE) ou la restitution (RETURN). Une nouvelle livraison produit la décision déjà enregistrée. L’origine peut la prendre en compte après avoir reçu et authentifié le message.

| État | Affectation du principal | Condition de progression |
|---|---|---|
| Financé | Compte séquestre natif, principal non attribué | La destination accepte l’autorisation de l’origine et le financement certifié |
| Attribué | Même compte, droit exclusif au domaine distant | La destination valide USE ou RETURN |
| Utilisé localement | Même compte, somme due au bénéficiaire désigné | Les deux gardiens signent le paiement, les validateurs le certifient |
| Restitué localement | Même compte, somme due au commanditaire initial | Les deux gardiens signent le remboursement, les validateurs le certifient |
| Payé ou remboursé | Compte natif du destinataire final | Séquestre vide et ancien nonce consommé |
| Destination injoignable | Compte et affectation courants | Maintien de l’engagement jusqu’à réception d’une preuve authentique |

Le bilan natif compte chaque dépôt dans son compte séquestre. Le bilan économique répartit ce même solde entre une seule catégorie de principal et la provision pour frais de clôture. Additionner ces deux bilans compterait deux fois le dépôt. Chaque décision porte sur la totalité d’un lot. Plusieurs lots peuvent avancer séparément.

| Lot | Financement et frais natifs | Décision conservée à destination | Résultat certifié |
|---|---:|---|---|
| A, `sponsor-0` / `worker-0` | Dépôt de 19 + 2 de frais | USE 17 | Le bloc 4 verse 17 à `worker-0` et 2 au compte de perception |
| B, `sponsor-0` / `worker-1` | Dépôt de 7 + 2 de frais | RETURN 5 | Le bloc 5 rend 5 à `sponsor-0` et verse 2 au compte de perception |
| C, `sponsor-1` / `worker-2` | Dépôt de 13 + 2 de frais | Autorisation acceptée, décision en attente | `vault-c` conserve 11 de principal et 2 de provision |

Au dernier bloc, les comptes hors séquestre détenaient 259 987 unités. Le compte de perception avait gagné 10, les variations nettes des deux commanditaires étaient de −25 et −15, et celle de `worker-0` était de +17. Le reçu fournit les soldes individuels, les deux bilans et les cinq identifiants de transaction. [Relecture indépendante](evidence/stellar-domain-escrow/cold-readback.json)

## Autorité, migration et reprise

Chaque domaine possède deux clés d’attestation distinctes. Pour chaque compte séquestre, l’origine détient la clé ML-DSA-65 et la destination détient la clé SLH-DSA-SHA2-128f. Les deux familles sont exigées pour débiter le compte natif. Le registre vérifie les signatures, le nonce, les montants et les frais. Les logiciels de signature des deux domaines vérifient l’autorisation initiale, la décision finale et le bénéficiaire. Trois identités de validation jetables sur quatre ont certifié les tours natifs du protocole existant.

Trois des quatre gouverneurs inscrits ont signé une activation propre aux domaines. Le nouveau format applicatif exige un engagement explicite envers la version activée. L’origine a activé la version 2 en premier. La destination a refusé le premier envoi en version 2, a continué de traiter les lots de version 1 et a accepté le même paquet de version 2 après réception de l’approbation. Des fonds restaient engagés pendant ce changement. L’expérience portait sur l’évolution du format applicatif avec les règles de consensus et les algorithmes déjà inscrits. [Critères prospectifs](../qualification/stellar-domain-escrow-plan.json) · [Code des domaines](../qualification/stellar_domain_escrow.py)

Deux processus distincts utilisaient des répertoires de clés séparés et des transactions SQLite synchrones. Le processus de destination a reçu SIGKILL après l’écriture durable de USE et avant l’envoi de la réponse. Celui de l’origine a subi le même arrêt après l’inscription de RETURN. Chacun a rouvert sa propre base. Le lecteur a reconstruit les états depuis les messages signés puis les a comparés aux deux images SQLite. Une ancienne copie de lecture a échoué face à l’empreinte courante conservée séparément. Une restauration simultanée d’anciennes clés, d’un ancien journal et de son ancienne preuve de fraîcheur reste hors du modèle qualifié. Les deux domaines partagent ici un administrateur et un hôte.

## Transport et coûts observés

Chaque paquet d’autorisation contient le message signé et un à trois blocs natifs certifiés. Les réponses contiennent la décision signée. Une file SQLite persistante conserve les octets par empreinte et jusqu’à 64 envois en attente. Les journaux de l’émetteur permettent une retransmission après perte et l’application accepte les doublons. L’expérience programme les nouvelles tentatives. Un service déployé devrait qualifier la retransmission autonome, l’authentification des pairs, les quotas et l’exploitation par des autorités distinctes.

| Une exécution locale | Observation |
|---|---:|
| Production complète, génération des clés et interruptions | 4,660 s |
| Relecture publique à froid, dépôt source / paquet Python installé | 1,010 s / 1,893 s |
| Du signal SIGKILL à la vérification du journal, destination / origine | 316,33 ms / 371,46 ms |
| Fermeture et réouverture de la file isolée | 3,48 ms, 4 entrées et 2 759 928 octets logiques |
| Journaux durables, origine / destination | 192 512 / 163 840 octets |
| Paquets complets d’autorisation A / B / C | 359 177 / 689 930 / 1 020 891 octets |
| Paquets de décision USE / RETURN | 27 748 / 27 751 octets |
| File finale | 64 nouvelles tentatives, 65 337 024 octets logiques, 2 097 152 octets sur disque après dédoublonnage |
| Cinq certificats natifs canoniques / archive ZIP | 1 653 777 / 1 616 753 octets |
| Service SQLite centralisé et connecté, trois décisions | 0,347 ms, 12 288 octets, mêmes dispositions finales |

Le service centralisé garantit un choix unique pour chacun des trois lots dans une base tenue par une autorité joignable. Son coût est faible pour cette charge. Le protocole réparti finance aussi les séquestres natifs, vérifie plusieurs autorités, permet la décision locale pendant la coupure et rejoue l’historique signé. Ces responsabilités différentes expliquent les périmètres de mesure. Chaque durée provient d’un essai unique sur un hôte partagé. [Mesures et périmètre](evidence/stellar-domain-escrow/measurements.json)

L’émulateur calcule le délai en secondes par `ceil(distance / 299792458) + gigue`, puis attend le prochain contact. Une route de 384 400 000 m a un minimum arrondi de deux secondes, contre 751 secondes pour une route de 225 000 000 000 m. Les horloges différaient de 36 heures. Deux paquets ont été perdus. Certains ont été dupliqués ou livrés dans un ordre différent de celui de leur émission. La première coupure a duré 7 200 secondes simulées. Une seconde a permis les deux décisions locales hors ligne. La dernière a ajouté 126 144 000 secondes. La file a refusé sa 65e entrée. Les distances, horloges, pertes et contacts étaient simulés. Les octets en file, les signatures, les journaux sur disque et les arrêts de processus étaient réels. Le débit physique, les trajectoires orbitales et une exploitation extraterrestre restent à qualifier.

BPv7 définit un format standard de faisceau et son acheminement. La RFC 9713 met à jour le registre des enregistrements administratifs et la RFC 9758, l’adressage des points d’extrémité IPN. BPSec spécifie l’intégrité et la confidentialité des faisceaux, avec HMAC-SHA2 et AES-GCM dans les contextes par défaut. Une adaptation pourrait transporter le paquet applicatif signé comme charge opaque. La file locale emploie son propre encodage. L’interopérabilité BPv7, la gestion des clés et un déploiement DTN requièrent un essai distinct. [RFC 9171](https://www.rfc-editor.org/info/rfc9171/) · [RFC 9713](https://www.rfc-editor.org/info/rfc9713/) · [RFC 9758](https://www.rfc-editor.org/info/rfc9758/) · [RFC 9172](https://www.rfc-editor.org/info/rfc9172/) · [RFC 9173](https://www.rfc-editor.org/info/rfc9173/)

## Contrôles défavorables et limites

Le lecteur reproduit les 18 refus enregistrés, dont une origine non autorisée, un financement substitué, une approbation insuffisante, une activation prématurée, des décisions opposées, un journal ancien, une signature unilatérale, un bénéficiaire modifié, une file pleine et un remboursement sur simple délai. Les deux débits de clôture ont été resoumis pendant la validité de leur signature, après consommation de leur nonce natif. Des vérifications supplémentaires présentent chaque famille de signature seule pour les deux débits, puis un dépôt natif authentique destiné à un autre lot. Une autre implémentation a vérifié les 132 événements observés, les dix transitions économiques et les cinq engagements de transaction. Les signatures et la finalité native authentifient les résultats monétaires. L’empreinte du journal d’exécution préserve les mesures de temps et de signaux rapportées par le producteur. [Conformité indépendante et modèle borné](STELLAR-SETTLEMENT-MODEL-FR.md)

Le séquestre Prague existant permet à l’appelant de choisir le destinataire d’un retrait. Les Jobs natifs permettent le remboursement de travaux échus sous certaines conditions. Pour un droit déjà utilisé à distance dont l’origine attend encore la notification, l’expérience emploie des virements natifs existants et un compte séquestre conjoint exclusif. Un service centralisé convient si tous les acteurs peuvent le joindre. Le présent protocole traite une origine, une destination et des lots fixes préfinancés. La délégation hiérarchique, la compensation entre plusieurs domaines, le fractionnement, la garde par des autorités distantes indépendantes, la succession ou la fermeture d’un domaine et les cosignataires malveillants demeurent à qualifier. La perte définitive de la destination laisse l’obligation ouverte. L’essai était sans valeur financière et sans paiement de travail physique. [Contrat de séquestre natif](../qualification/prague/NativeCommerce.sol) · [Jobs natifs](../sovereign_compute/native_jobs.py)

## Reproduire

Utilisez Python 3.12 ou ultérieur, la dépendance Compute fixée à `wasmtime==51.0.0`, libsodium et une bibliothèque partagée OpenSSL 3.5 ou ultérieure qui fournit les deux familles postquantiques. Ces commandes POSIX emploient le chemin Linux observé. Adaptez-le à votre hôte. Prenez les empreintes de confiance et le reçu dans la révision du dépôt que vous avez vérifiée, indépendamment de l’archive. Les critères ont été arrêtés avant l’implémentation au commit `bdc9641bc3a317ec79b7c5103510e2c1c2e12623`. L’expérience archivée provient de `ae5d545bee21252937edf42cbe92ed00aa8cbf03`. Le lecteur et le jeu d’essai ont été vérifiés à `08421712b180d1145dc7183f2c7c3c320acd67ad`.

```sh
python -m pip install -r sovereign_compute/requirements.txt
evidence=docs/evidence/stellar-domain-escrow
(cd "$evidence" && sha256sum -c manifest.sha256)
trial=$(mktemp -d)
python -m zipfile -e "$evidence/history.zip" "$trial/public"
crypto=/lib/x86_64-linux-gnu/libcrypto.so.3
python -m qualification.stellar_domain_campaign verify "$trial/public" \
  --source ae5d545bee21252937edf42cbe92ed00aa8cbf03 \
  --head "$evidence/head.json" --authority-pin "$evidence/authority-pin.json" \
  --trace-pin "$evidence/trace-pin.json" --libcrypto "$crypto"
CRYPTOGENESIS_LIBCRYPTO="$crypto" python -m unittest tests.test_stellar_domain_escrow
```

Depuis un dépôt dont les fichiers correspondent au commit courant, exécutez la commande suivante pour produire une nouvelle expérience. Elle crée de nouvelles clés jetables et un autre bloc terminal. Conservez séparément les trois empreintes choisies pour sa reprise ultérieure. Le paquet Python installé peut relire le dossier public sans copie du dépôt Git.

```sh
python -m qualification.stellar_domain_campaign certify "$trial/new" --libcrypto "$crypto"
```

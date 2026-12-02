# Capacité native des comptes sous gouvernance

[English](NATIVE-ACCOUNT-STATE.md)

Les historiques d’essai sans valeur financière à rondes soutenues peuvent activer un arbre natif des comptes par le registre d’évolution inscrit à la genèse. Un quorum de gouverneurs et le réviseur du stockage, dont les clés sont inscrites séparément, autorisent chaque réservation. Les validateurs certifient ensuite la transition par rapport à la hauteur, au bloc et à la racine d’état précédents. Les augmentations ultérieures suivent les mêmes règles.

## État et autorisations

| Opération | Règle du protocole |
| --- | --- |
| Activer | Admettre le composant `account-state` avec l’implémentation `radix-native-accounts-v1`. Le descripteur certifié `storage` en est le prédécesseur. La réservation couvre tous les comptes existants. |
| Augmenter | Désigner le descripteur actif exact de `account-state` et signer une réservation de comptes strictement supérieure. Le bloc suivant engage la nouvelle réservation et préserve les comptes et obligations existants. |
| Inscrire | Une intention `sponsor_accounts` finance de un à sept comptes distincts, dans l’ordre. Chaque titulaire prouve la possession des clés des deux familles de signature inscrites pour le lot exact et son identité de compte. Le commanditaire signe un numéro de séquence et les frais applicables à chaque compte. Le lot occupe un bloc entier et son enveloppe tient dans 256 Kio. |
| Dépenser ou récupérer | Les opérations existantes conservent leurs politiques de propriété, numéros de séquence et preuves. Les identifiants attribués par Compute restent stables. Un index dérivé vérifie la séparation des clés de dépense et de récupération. |
| Observer | Un portefeuille vérifie un compte à partir d’une racine d’état certifiée conservée séparément. Un observateur sans clé restaure un manifeste attesté par les témoins et ses objets adressés par empreinte, puis reprend à cette tête. |

L’arbre place les identités de compte ASCII par SHA-256 et engage chaque nœud par une paire SHA-384 et SHA3-384 avec séparation de domaine. Un compartiment contient jusqu’à 16 enregistrements. Une mise à jour ordinaire réécrit les chemins touchés et chaque nœud conserve le solde agrégé de ses descendants. Les validateurs rapprochent toujours les avoirs des comptes, contrats et séquestres de l’allocation de genèse. Les blocs historiques gardent leurs engagements et règles de validation d’origine.

La réservation régit l’admission. Les exploitants dimensionnent la mémoire, le disque, le transport et la fenêtre de reprise avant chaque augmentation. Chaque validateur maintient toujours l’état natif localement. Les magasins de signature conservent les verrous de vote persistants et l’historique certifié. Les témoins gardent leurs propres empreintes de politique et points de contrôle. La passerelle HTTP publique garde sa limite de 128 Kio et peut donc accepter moins d’inscriptions par requête que l’interface des pairs mutuellement authentifiés.

## Reproduire

Utiliser une copie Git propre, Python 3.12+, OpenSSL 3.5+ et libsodium. Installer les dépendances épinglées de Compute. L’essai suivant emploie quatre pairs mTLS et certifie la migration, les inscriptions, les augmentations et un règlement. Il redémarre un validateur et exerce la reprise d’un point de contrôle sans clé avec des témoins jetables aux clés distinctes.

```sh
python -m pip install -r sovereign_compute/requirements.txt
python -m qualification.native_account_expansion certify runs/account-peer --initial 21 --next-capacity 24 --live
python -m qualification.native_account_expansion verify runs/account-peer --head /chemin/vers/tete-pair-conservee.json --witness-output runs/account-witness-rehearsal
```

Conserver `head.json` par un canal distinct des fichiers en cours de vérification. Pour l’essai complet, omettre `--live`, `--initial` et `--next-capacity` lors de la certification. L’essai remplit successivement des réservations de 32 768, 32 769 et 32 776 comptes et maintient une obligation Compute financée pendant les trois transitions. Il écrit des segments compressés bornés de certificats natifs, la genèse, les objets de l’instantané adressés par empreinte et une preuve de portefeuille. Prévoir plusieurs gigaoctets pour l’historique public et la reprise ainsi qu’un temps de rejeu à froid plus long. La vérification utilise la même commande avec la tête conservée pour cet essai.

Le profil de quorum direct de l’essai complet exige le validateur prévu et un quorum natif. Il ne prévoit aucun changement de ronde. Les essais mTLS et de restauration par témoins emploient des clés jetables distinctes sur un seul hôte. L’exploitation soutenue et l’indépendance des hôtes exigent leurs propres dossiers de mise en service. L’activation financière suit son profil de publication autorisé séparément.

[Services Ubuntu et reprise](UBUNTU-TESTNET-SERVICES-FR.md) · [Preuves de capacité historiques](STELLAR-SCALE-FR.md)

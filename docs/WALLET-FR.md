# Portefeuille SOVEREIGN Ω

Le portefeuille de bureau ouvre une session dans votre navigateur local. Les clés privées restent dans un coffre chiffré sur votre appareil. Le portefeuille vérifie les preuves du consensus natif à partir de témoins dont vous avez confirmé l’empreinte.

[Téléchargements du réseau d’essai](https://github.com/MontrealAI/CRYPTOGENESIS/releases) · [Portée et vérification de la version](../CHANGELOG.md#français) · [Explorateur en lecture seule](https://montrealai.github.io/CRYPTOGENESIS/fr.html)

Pour cette version candidate, partez du code source et des paquets d’évaluation indiqués sur la page de publication. Le réseau utilise des unités d’essai sans valeur. Une fois le téléchargement authentifié, suivez les instructions propres à votre plateforme.

## Installer et connecter

1. Obtenez le paquet du portefeuille et ses informations de version signées auprès d’un distributeur de confiance. Comparez l’empreinte du paquet avec celle reçue par un canal distinct. Si vous détenez déjà l’empreinte des responsables de version, utilisez la procédure de mise à jour ci-dessous.
2. Sur Linux, installez Python 3.12 ou une version ultérieure avec pip, OpenSSL 3.5 ou une version ultérieure et libsodium. Extrayez le paquet que vous avez vérifié. Lancez `./install-wallet` depuis le dossier extrait. Le programme installe le portefeuille pour votre compte sans télécharger de dépendances.
3. Ouvrez **Portefeuille SOVEREIGN Ω** dans le menu de vos applications. Le lanceur ouvre la session dans votre navigateur local. Gardez le lien de session privé.
4. Dans **Réseau**, importez le profil réseau, saisissez son empreinte obtenue séparément et indiquez l’adresse HTTPS du relais. Enregistrez le profil et lancez la synchronisation. Le portefeuille affiche la dernière hauteur vérifiée et indique s’il s’agit d’un réseau de recherche sans valeur ou d’un profil financier.

Votre distributeur ou opérateur fournit le profil public. Vous pouvez changer de relais en conservant la même empreinte de confiance. La synchronisation vérifie les points de contrôle et les blocs. Seule une preuve de consensus confirme une inclusion.

Si le réseau permet le parrainage des frais de transfert, indiquez le compte du parrain dans **Envoyer**. La fenêtre de vérification présente le payeur, les frais natifs exacts et le débit de l’expéditeur. Exportez la demande non signée pour que le parrain puisse la vérifier dans son portefeuille, sélectionner **Autoriser les frais du réseau** et renvoyer les fragments signés. L’expéditeur autorise le transfert séparément. Les deux autorisations expirent à la hauteur affichée. Un changement de nonce ou de clés exige une nouvelle vérification.

## Ouvrir ou suivre un compte

- Dans **Coffre → Ouvrir un compte**, choisissez un identifiant et une phrase secrète d’au moins 16 caractères. Téléchargez la fiche de réception et remettez-la à un titulaire de compte actif pour qu’il parraine l’inscription. Relisez la demande commune et signez chacun avec vos propres clés. Le compte devient actif une fois l’inscription certifiée.
- Pour suivre un compte sans détenir ses clés, entrez son identifiant dans la **Vue d’ensemble** et choisissez **Suivre en lecture seule**. Les données sont vérifiées à partir de l’historique public.
- Vous pouvez créer un coffre ou restaurer une sauvegarde chiffrée hors ligne. Conservez vos phrases secrètes séparément de vos sauvegardes.

## Envoyer, recevoir et vérifier

1. Dans **Recevoir**, affichez l’adresse vérifiée et le code QR du compte actif. Vous pouvez copier l’adresse ou enregistrer l’image. Pour un compte qui attend son inscription, utilisez la fiche de parrainage.
2. Dans **Envoyer**, collez un identifiant ou une adresse, ou importez l’image d’un code QR. Confirmez le réseau et le destinataire. Entrez le montant en unités natives selon la précision du réseau.
3. Relisez le montant, les frais, le débit total, l’échéance et l’empreinte du réseau. Choisissez le coffre puis **Approuver et signer**. Pour un parrainage, une rotation ou une récupération, recueillez également les preuves demandées. Le titulaire des nouvelles clés peut signer sur son propre portefeuille.
4. Assemblez puis transmettez la transaction. Si la connexion est interrompue, **Activité → Transactions signées en attente** garde la transaction exacte pour un nouvel envoi explicite. Retirer la copie locale n’annule aucune opération déjà transmise.
5. Synchronisez et vérifiez l’inclusion à l’aide de l’identifiant de la transaction ou depuis l’activité. Choisissez **Vérifier les blocs précédents** pour remonter à partir du point de contrôle. Le portefeuille indique le premier bloc vérifié. Si votre relais a élagué les blocs précédents, choisissez un relais d’archives de confiance pour le même réseau dans **Réseau**.

Dans **Envoyer → Importer une proposition de transfert**, ouvrez un fichier fourni par une application comme le Snap MetaMask. Le portefeuille prépare le transfert à partir des données vérifiées du réseau. Comparez le montant et le destinataire avec une source de confiance distincte avant de signer.

La version compilée à partir du code source accepte aussi une image de code QR dans ce panneau. Une application compatible encode le même document JSON non signé. Vérifiez le compte, le destinataire, le montant et les frais avant de donner votre accord.

## Sauvegarder, renouveler et récupérer

1. Téléchargez la sauvegarde chiffrée de chaque coffre à conserver. Gardez deux copies sur des supports distincts et conservez la phrase secrète à part. Ouvrez la sauvegarde uniquement dans votre portefeuille local.
2. Dans la version compilée à partir du code source, choisissez **Vérifier la sauvegarde** avant de changer d’appareil. Pour comparer les clés aux politiques de dépense et de récupération certifiées, sélectionnez votre compte dans **Vue d’ensemble**, puis synchronisez. Le résultat indique le compte et le bloc utilisé pour la comparaison. Le fichier et sa phrase secrète peuvent aussi être vérifiés hors connexion.
3. Pour restaurer, sélectionnez la sauvegarde, entrez sa phrase secrète et choisissez un nouveau nom local. Conservez l’original jusqu’à la vérification du coffre restauré. Après un renouvellement ou une récupération, vérifiez une nouvelle sauvegarde selon la politique certifiée.
4. Pour renouveler les clés, créez d’abord un nouveau coffre. Choisissez **Renouveler les clés de dépense**, comparez l’empreinte des nouvelles clés et signez avec les deux coffres. Une fois l’opération certifiée, la nouvelle politique s’applique.
5. Pour vous préparer à une perte de clés, créez un coffre de récupération distinct, sauvegardez-le séparément et inscrivez une politique de récupération. Le renouvellement et la récupération consomment la politique précédente. Inscrivez-en une nouvelle après chaque opération.
6. En cas de perte, choisissez **Récupérer l’accès**, autorisez avec les clés de récupération préparées et prouvez la possession de nouvelles clés. Attendez la confirmation du nouvel état certifié.

## Mises à jour et plateformes

Lors d’une mise à jour, conservez le profil signé des responsables de version et le fichier local de protection contre le retour à une ancienne version. Utilisez `sovereign-wallet-update` pour vérifier le quorum, la date de validité et l’empreinte exacte du paquet. Extrayez et installez ensuite le paquet vérifié. Les coffres et profils réseau restent dans votre répertoire utilisateur.

Linux est la version de bureau prise en charge. Le paquet d’évaluation macOS vise macOS 14 ou ultérieur. Sur un poste de recherche avec Homebrew, installez `python@3.13`, `openssl@3` et `libsodium`. Extrayez le fichier ZIP vérifié et placez `SOVEREIGN Wallet.app` dans le dossier Applications. Consultez les résultats d’essais de la révision exacte pour connaître les plateformes testées. Le paquet non signé sert à l’évaluation contrôlée. Une distribution publique nécessite une application signée et notariée, ainsi qu’une politique de version confirmée séparément.

Pour un fichier ZIP macOS, lancez `'<chemin-vers-app>/Contents/MacOS/sovereign-wallet' --verify-update` avec les mêmes paramètres de vérification et un fichier privé de protection propre à macOS. Fermez l’ancienne instance et remplacez l’application après vérification. Vos coffres et votre profil restent dans `~/Library/Application Support/SovereignWallet`.

Pour Windows x64, vérifiez le fichier ZIP exact, extrayez-le puis ouvrez **Install-Wallet.cmd**. Lancez **SOVEREIGN Wallet** depuis le menu Démarrer. L’installation se fait pour votre compte avec l’environnement d’exécution inclus. Consultez les résultats d’essais de la révision exacte pour connaître la couverture Windows. Fermez le portefeuille avant d’installer une mise à jour. Exécutez la commande installée `python/python.exe -IB launch.py --verify-update` avec les mêmes paramètres de vérification et un fichier de protection propre à Windows. Installez la mise à jour vérifiée avec **Install-Wallet.cmd**. Les coffres et profils réseau restent dans `%LOCALAPPDATA%\SovereignWallet`, séparément du logiciel installé. La signature d’une version publique pour Windows suit son propre processus d’approbation.

Les essais Chromium à une taille d’écran de téléphone couvrent l’interface bilingue. iOS et Android nécessitent chacun un paquet, des essais sur appareil et une intégration de la garde des clés. [Guide anglais](WALLET-EN.md) · [SDK et appareils](SOVEREIGN-WALLET-SDK.md)

Sous Linux, indiquez le chemin absolu de l’interpréteur dans `SOVEREIGN_PYTHON` pour utiliser votre environnement Python administré. Conservez cet environnement tant que le lanceur en dépend.

Pour Compute strict, installez la version de Wasmtime fixée dans `sovereign_compute/requirements.txt` dans cet environnement et les dépendances système d’isolation. Dans le dossier vérifié, exécutez `SOVEREIGN_REQUIRE_COMPUTE=1 SOVEREIGN_PYTHON=/chemin/absolu/venv/bin/python ./install-wallet`. Le programme contrôle le processus isolé avant de publier le lanceur. En cas d’échec, le lanceur précédent reste accessible.

## Offre historique et preuves de solde

Dans la **Vue d’ensemble**, sélectionnez un compte inscrit, puis choisissez **Exporter la preuve de solde** sur un réseau vérifié utilisant le protocole de tours soutenus. La page exportée contient aussi les données publiques de comptes voisins. Un vérificateur peut reconstruire le solde exact en unités de base avec le SDK et les identifiants de chaîne et de bloc, la hauteur et la racine d’état obtenus indépendamment.

La commande ci-dessous génère l’explorateur historique. L’opérateur doit déjà disposer d’une politique de témoins locale et à jour. L’exportation vérifie les certificats de tours natifs depuis la genèse jusqu’au point de contrôle attesté. Elle répartit les unités entre soldes des comptes, soldes des contrats et séquestre des mandats. L’inventaire des applications présente séparément les quantités de jetons.

```sh
python -m cryptogenesis.public_explorer genesis.json --seals seals --trust-state witness-state --output explorer
```

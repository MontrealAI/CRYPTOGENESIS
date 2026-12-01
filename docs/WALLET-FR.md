# Portefeuille SOVEREIGN Ω

Le portefeuille s’installe sur votre poste Linux et s’ouvre dans votre navigateur local. Les clés privées restent dans un coffre chiffré sur votre appareil. Le portefeuille vérifie les preuves du consensus natif à partir de témoins dont vous avez confirmé l’empreinte.

## Installer et connecter

1. Obtenez le paquet du portefeuille et ses informations de version signées auprès d’un distributeur de confiance. Comparez l’empreinte du paquet avec celle reçue par un canal distinct. Si vous détenez déjà l’empreinte des responsables de version, utilisez la procédure de mise à jour ci-dessous.
2. Installez Python 3.12 ou une version ultérieure avec pip, OpenSSL 3.5 ou une version ultérieure et libsodium. Extrayez le paquet que vous avez vérifié. Lancez `./install-wallet` depuis le dossier extrait. Le programme installe le portefeuille pour votre compte, sans télécharger de dépendances.
3. Ouvrez **Portefeuille SOVEREIGN Ω** dans le menu de vos applications. Le lanceur ouvre la session dans votre navigateur local. Gardez le lien de session privé.
4. Dans **Réseau**, importez le profil réseau, saisissez son empreinte obtenue séparément et indiquez l’adresse HTTPS du relais. Enregistrez le profil et lancez la synchronisation. Le portefeuille affiche la dernière hauteur vérifiée et indique s’il s’agit d’un réseau de recherche sans valeur ou d’un profil financier.

Votre distributeur ou opérateur fournit le profil public. Vous pouvez changer de relais en conservant la même empreinte de confiance. La synchronisation vérifie les points de contrôle et les blocs. Seule une preuve de consensus confirme une inclusion.

## Ouvrir ou suivre un compte

- Dans **Coffre → Ouvrir un compte**, choisissez un identifiant et une phrase secrète d’au moins 16 caractères. Téléchargez la fiche de réception et remettez-la à un titulaire de compte actif pour qu’il parraine l’inscription. Relisez la demande commune et signez chacun avec vos propres clés. Le compte devient actif une fois l’inscription certifiée.
- Pour suivre un compte sans détenir ses clés, entrez son identifiant dans la **Vue d’ensemble** et choisissez **Suivre en lecture seule**. Les données sont vérifiées à partir de l’historique public.
- Vous pouvez créer un coffre ou restaurer une sauvegarde chiffrée hors ligne. Conservez vos phrases secrètes séparément de vos sauvegardes.

## Envoyer, recevoir et vérifier

1. Dans **Recevoir**, affichez l’adresse vérifiée et le code QR du compte actif. Vous pouvez copier l’adresse ou enregistrer l’image. Pour un compte qui attend son inscription, utilisez la fiche de parrainage.
2. Dans **Envoyer**, collez un identifiant ou une adresse, ou importez l’image d’un code QR. Confirmez le réseau et le destinataire. Entrez le montant en unités natives selon la précision du réseau.
3. Relisez le montant, les frais, le débit total, l’échéance et l’empreinte du réseau. Choisissez le coffre puis **Approuver et signer**. Pour un parrainage, une rotation ou une récupération, recueillez également les preuves demandées. Le titulaire des nouvelles clés peut signer sur son propre portefeuille.
4. Assemblez puis transmettez la transaction. Si la connexion est interrompue, **Activité → Transactions signées en attente** garde la transaction exacte pour un nouvel envoi explicite. Retirer la copie locale n’annule aucune opération déjà transmise.
5. Synchronisez et vérifiez l’inclusion à l’aide de l’identifiant de la transaction ou depuis l’activité. L’historique conservé démarre après le point de contrôle utilisé pour l’initialisation. Pour une opération antérieure, un opérateur peut fournir une archive complète à vérifier séparément.

## Sauvegarder, renouveler et récupérer

1. Téléchargez la sauvegarde chiffrée de chaque coffre à conserver. Gardez-en deux copies. Testez une restauration avant de supprimer un coffre d’origine.
2. Pour restaurer, importez la sauvegarde, choisissez un nom local et entrez sa phrase secrète. Vérifiez la restauration en relisant et en autorisant une opération avec le coffre restauré.
3. Pour renouveler les clés, créez d’abord un nouveau coffre. Choisissez **Renouveler les clés de dépense**, comparez l’empreinte des nouvelles clés et signez avec les deux coffres. Une fois l’opération certifiée, la nouvelle politique s’applique.
4. Pour vous préparer à une perte de clés, créez un coffre de récupération distinct, sauvegardez-le séparément et inscrivez une politique de récupération. Le renouvellement et la récupération consomment la politique précédente. Inscrivez-en une nouvelle après chaque opération.
5. En cas de perte, choisissez **Récupérer l’accès**, autorisez avec les clés de récupération préparées et prouvez la possession de nouvelles clés. Attendez la confirmation du nouvel état certifié.

## Mises à jour et plateformes

Lors d’une mise à jour, conservez le profil signé des responsables de version et le fichier local de protection contre le retour à une ancienne version. Utilisez `sovereign-wallet-update` pour vérifier le quorum, la date de validité et l’empreinte exacte du paquet. Extrayez et installez ensuite le paquet vérifié. Les coffres et profils réseau restent dans votre répertoire utilisateur.

Le paquet de bureau pris en charge est destiné à Linux avec les dépendances indiquées. L’affichage mobile bilingue a été vérifié dans Chromium à une taille d’écran de téléphone. Une application mobile native nécessite son propre paquet, une intégration de la garde des clés et des essais sur appareil. [Guide anglais](WALLET-EN.md) · [SDK et appareils](SOVEREIGN-WALLET-SDK.md)

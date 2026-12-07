# SOVEREIGN Wallet in the browser

## English

The browser wallet is a self-contained HTML file for the sustained dual-PQ TEST network. The public relay is a separate HTML file that handles public account proofs and signed payments. Choose any compatible gateway. Keep the wallet file on the device that holds your recovery words.

1. Obtain a trusted verifier and the release policy commitment through independent channels. In **Verify a software release**, select the matching policy, quorum approval, platform and downloaded file. Keep the resulting receipt with your next update. The signer quorum authorizes the same exact bytes from any HTTPS mirror or offline media.
2. Open the verified wallet file locally. Select the network profile and supply its independently authenticated commitment. Choose **Create wallet** or **Recover wallet**. Save your 24 recovery words and your optional secret, if used. The wallet keeps its keys in the open session.
3. For a new identity, download the registration card. A funded account on the same network can prepare the registration. Use the sponsor's witnessed account proof and unsigned registration to review and export a proof of your keys. The sponsor combines it with its own authorization using the native wallet. A registered wallet can load a checkpoint with its account and the recipient account.
4. In the public relay, select your gateway and verify the same network profile. Download witnessed account proofs. Transfer the public file to the offline wallet, review the recipient, amount and fee, then sign the payment. Submit only the signed transaction file from the relay. A gateway's acceptance report is provisional until the native history verifier establishes certified inclusion.

The signing page makes zero network requests. Stock browsers apply their ordinary security settings. The native desktop apps and their existing encrypted-backup format remain available. Apple and Windows publisher credentials apply to distribution of the corresponding native installers. The local browser and offline release paths use the independently pinned native quorum.

## Français

Le portefeuille dans le navigateur est un fichier HTML autonome pour le réseau SOVEREIGN TEST à double signature postquantique. Le relais public est un fichier distinct destiné aux preuves publiques et aux paiements signés. Vous pouvez choisir toute passerelle compatible. Gardez le portefeuille sur l’appareil qui détient vos mots.

1. Obtenez un vérificateur de confiance et l’empreinte de la politique de publication par des voies indépendantes. Dans **Vérifier une version du logiciel**, sélectionnez la politique, l’approbation du quorum, la plateforme et le fichier téléchargé. Conservez le reçu pour la prochaine mise à jour. Le quorum authentifie les mêmes octets sur chaque miroir HTTPS et sur tout support hors ligne.
2. Ouvrez le fichier de portefeuille vérifié sur votre appareil. Importez le profil du réseau et fournissez son empreinte authentifiée indépendamment. Choisissez **Créer un portefeuille** ou **Récupérer un portefeuille**. Conservez les 24 mots et votre secret facultatif, s’il y a lieu. Les clés restent dans la session ouverte.
3. Pour une nouvelle identité, téléchargez la fiche d’inscription. Un compte approvisionné sur le même réseau peut préparer l’inscription. Utilisez sa preuve de compte attestée et l’inscription non signée pour vérifier et exporter la preuve de vos clés. Le parrain combine cette preuve avec son autorisation dans le portefeuille natif. Un portefeuille inscrit peut charger un point de contrôle couvrant son compte et le compte destinataire.
4. Dans le relais public, sélectionnez votre passerelle et vérifiez le même profil de réseau. Téléchargez les preuves de compte attestées. Transférez le fichier public au portefeuille hors ligne, vérifiez le destinataire, le montant et les frais, puis signez le paiement. Soumettez uniquement le fichier de transaction signé depuis le relais. Le signal d’acceptation de la passerelle est provisoire jusqu’à la vérification de l’inclusion certifiée par le vérificateur d’historique natif.

La page de signature ne fait aucune requête réseau. Les réglages de sécurité habituels du navigateur s’appliquent. Les applications natives et leur format de sauvegarde chiffrée restent disponibles. Les certificats Apple et Windows servent à la distribution des programmes d’installation correspondants. Le portefeuille local et la vérification hors ligne utilisent le quorum de publication natif épinglé indépendamment.

## Build and qualify

From a clean source checkout, run `npm ci --ignore-scripts`, `npm test` and `npm run build` in `wallet-adapters/browser`. The build emits two commit-named HTML files and SHA-256 checksums under `dist`. A public gateway operator can enable the read-only browser checkpoint route and public transaction relay with `cryptogenesis.submission serve --browser-access`. A current witness bundle must match the gateway's certified account state.

The browser verifies the independently pinned TEST network profile, the two-family witness quorum, checkpoint freshness, the authenticated account proofs and the signed release bytes. It uses the checkpoint attestation model. Full native archive replay remains available through the existing verifier. The browser retains the local checkpoint and release floors for the open session. Bring the public release receipt into a new verifier session to retain the release floor.

The browser implementation uses the pinned Noble post-quantum library and the existing native signature context. Key-generation vector matches and native signature interoperability are qualification evidence. Independent browser custody and cryptographic review, published release authority enrollment, independent mirror operation and pristine-system acceptance are required for real-value admission. [Provider security record](https://github.com/paulmillr/noble-post-quantum#security) · [Native desktop wallet](WALLET-DESKTOP.md)

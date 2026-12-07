# SOVEREIGN Wallet in the browser

## English

The browser wallet is a self-contained HTML file for the sustained dual-PQ TEST network. The public relay is a separate HTML file that handles public account proofs and signed payments. Choose any compatible gateway. Keep the wallet file on the device that holds your recovery words.

1. Obtain a trusted verifier and the release policy commitment through independent channels. In **Verify a software release**, select the matching policy, quorum approval, platform and downloaded file. Keep the resulting receipt with your next update. The signer quorum authorizes the same exact bytes from any HTTPS mirror or offline media.
2. Open the verified wallet file locally and choose **Create wallet** or **Recover wallet**. Enter or save your 24 recovery words and your optional secret, if used. The wallet keeps its keys in the open session. A network-specific download includes the approved public network profile. In the portable build, import your network profile and its independently authenticated commitment first.
3. For a new identity, download the registration card. A funded account on the same network can prepare the registration. Use the sponsor's witnessed account proof and unsigned registration to review and export a proof of your keys. The sponsor combines it with its own authorization using the native wallet. A registered wallet can load a checkpoint with its account and the recipient account.
4. In the public relay, select your gateway and verify the same network profile. Download witnessed account proofs. Transfer the public file to the offline wallet, review the recipient, amount and fee, then sign the payment. Submit only the signed transaction file from the relay. A gateway's acceptance report is provisional until the native history verifier establishes certified inclusion.

The signing page makes zero network requests. Stock browsers apply their ordinary security settings. The native desktop apps and their existing encrypted-backup format remain available. Apple and Windows publisher credentials apply to distribution of the corresponding native installers. The local browser and offline release paths use the independently pinned native quorum.

## Français

Le portefeuille dans le navigateur est un fichier HTML autonome pour le réseau SOVEREIGN TEST à double signature postquantique. Le relais public est un fichier distinct destiné aux preuves publiques et aux paiements signés. Vous pouvez choisir toute passerelle compatible. Gardez le portefeuille sur l’appareil qui détient vos mots.

1. Obtenez un vérificateur de confiance et l’empreinte de la politique de publication par des voies indépendantes. Dans **Vérifier une version du logiciel**, sélectionnez la politique, l’approbation du quorum, la plateforme et le fichier téléchargé. Conservez le reçu pour la prochaine mise à jour. Le quorum authentifie les mêmes octets sur chaque miroir HTTPS et sur tout support hors ligne.
2. Ouvrez le fichier de portefeuille vérifié sur votre appareil et choisissez **Créer un portefeuille** ou **Récupérer un portefeuille**. Saisissez ou conservez les 24 mots et votre secret facultatif, s’il y a lieu. Les clés restent dans la session ouverte. Un téléchargement destiné à un réseau précis contient son profil public approuvé. Avec la version portable, importez d’abord le profil du réseau et son empreinte authentifiée indépendamment.
3. Pour une nouvelle identité, téléchargez la fiche d’inscription. Un compte approvisionné sur le même réseau peut préparer l’inscription. Utilisez sa preuve de compte attestée et l’inscription non signée pour vérifier et exporter la preuve de vos clés. Le parrain combine cette preuve avec son autorisation dans le portefeuille natif. Un portefeuille inscrit peut charger un point de contrôle couvrant son compte et le compte destinataire.
4. Dans le relais public, sélectionnez votre passerelle et vérifiez le même profil de réseau. Téléchargez les preuves de compte attestées. Transférez le fichier public au portefeuille hors ligne, vérifiez le destinataire, le montant et les frais, puis signez le paiement. Soumettez uniquement le fichier de transaction signé depuis le relais. Le signal d’acceptation de la passerelle est provisoire jusqu’à la vérification de l’inclusion certifiée par le vérificateur d’historique natif.

La page de signature ne fait aucune requête réseau. Les réglages de sécurité habituels du navigateur s’appliquent. Les applications natives et leur format de sauvegarde chiffrée restent disponibles. Les certificats Apple et Windows servent à la distribution des programmes d’installation correspondants. Le portefeuille local et la vérification hors ligne utilisent le quorum de publication natif épinglé indépendamment.

## Build and qualify

From a clean source checkout, run `npm ci --ignore-scripts`, `npm test` and `npm run build` in `wallet-adapters/browser`. The build emits two commit-named HTML files and SHA-256 checksums under `dist`. A public gateway operator can enable the read-only browser checkpoint route and public transaction relay with `cryptogenesis.submission serve --browser-access`. A current witness bundle must match the gateway's certified account state.

Release operators can build a download bound to an approved network with `npm run build -- dist --profile <profile.json> --profile-pin <commitment>`. The builder verifies the approved commitment before it embeds public network data into the two HTML files. The signed release approval covers those exact bytes. Serve the artifacts and their original quorum approvals from any mirror.

The browser verifies the independently pinned TEST network profile, the two-family witness quorum, checkpoint freshness, the authenticated account proofs and the signed release bytes. It uses the checkpoint attestation model. Full native archive replay remains available through the existing verifier. The browser retains the local checkpoint and release floors for the open session. Bring the public release receipt into a new verifier session to retain the release floor.

The browser implementation uses the pinned Noble post-quantum library and the existing native signature context. Key-generation vector matches and native signature interoperability are qualification evidence. Independent browser custody and cryptographic review, published release authority enrollment, independent mirror operation and pristine-system acceptance are required for real-value admission. [Provider security record](https://github.com/paulmillr/noble-post-quantum#security) · [Native desktop wallet](WALLET-DESKTOP.md)

## Policy-authorized TEST enrollment

The local browser can recreate its public registration card from the same 24 words and optional secret before the account is registered. A checkpoint that omits an account supplies no spending authority. The wallet shows a payment action only after an authenticated account proof matches its local keys.

The `cryptogenesis.wallet_enrollment.SponsoredEnrollment` worker checks a separately pinned TEST funding policy and an issuer-signed grant for the exact public card. The policy caps the amount, fee, total sponsor debit and permitted block window. Only a valid local possession proof reaches the sponsor signing callback. The worker retains the exact request debit and signed envelope before submitting to the ordinary native pool. A restart can resume a queued operation or read its certified receipt without requesting a second sponsor signature. Keep the journal private, durable and shared by all workers using that policy, and keep the sponsor's native keys in its authorized custody system.

The browser qualification uses a disposable grant and funding sponsor on the controlled TEST fixture. Software deployment still needs an enrolled sponsor service and an authenticated path between the user's local signer and the public relay. No SOV funding authority comes from this implementation.

Le portefeuille recrée sa fiche d’inscription à partir des mêmes mots et du secret facultatif, même avant l’inscription. Le service TEST vérifie le permis lié à cette fiche, les plafonds signés et la preuve de possession. Il permet la reprise de la même inscription après un redémarrage. La signature postquantique de l’utilisateur reste locale.

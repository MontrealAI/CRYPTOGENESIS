# SOVEREIGN Wallet in the browser

## English

SOVEREIGN KEY Ω opens as a self-contained HTML file in a standard browser. The wallet signs locally. The separate public relay obtains public proofs and submits signed payments through a gateway you choose. Keep the wallet file on the device that holds your recovery words.

1. Obtain a trusted verifier and the release policy commitment through independent channels. In **Verify a software release**, select the matching policy, quorum approval, platform and downloaded file. Keep the resulting receipt with your next update. The signer quorum authorizes the same exact bytes from any HTTPS mirror or offline media.
2. Open the verified wallet file locally and choose **Create wallet** or **Recover wallet**. Enter or save your 24 recovery words and your optional secret, if used. The wallet keeps its keys in the open session. A network-specific download includes the approved public network profile. In the portable build, import your network profile and its independently authenticated commitment first.
3. To enroll a new account, download its public registration card. With a grant from an enrolled sponsor, request an offer from the relay. Open the offer in your local wallet, review it and export the proof of possession. Submit that proof in the relay and wait for certified inclusion. You can resume the same enrollment after interruption.
4. In the relay, verify the same network profile and request a fresh account proof for your wallet and the recipient. Open the proof in the local wallet, review the recipient, amount and fee, and sign. Submit the signed envelope in the relay. Once included, use **Verify settlement** to download a recent inclusion proof and check it again in the local wallet.

The signing page makes zero network requests. A verified browser download needs only your browser. The optional native desktop apps retain their existing encrypted-backup format and platform first-launch procedures. [Native desktop wallet](WALLET-DESKTOP.md)

## Français

SOVEREIGN KEY Ω s’ouvre comme un fichier HTML autonome dans un navigateur standard. Le portefeuille signe localement. Le relais public distinct obtient les preuves publiques et transmet les paiements signés par la passerelle de votre choix. Gardez le portefeuille sur l’appareil qui détient vos mots.

1. Obtenez un vérificateur de confiance et l’empreinte de la politique de publication par des voies indépendantes. Dans **Vérifier une version du logiciel**, sélectionnez la politique, l’approbation du quorum, la plateforme et le fichier téléchargé. Conservez le reçu pour la prochaine mise à jour. Le quorum authentifie les mêmes octets sur chaque miroir HTTPS et sur tout support hors ligne.
2. Ouvrez le fichier de portefeuille vérifié sur votre appareil et choisissez **Créer un portefeuille** ou **Récupérer un portefeuille**. Saisissez ou conservez les 24 mots et votre secret facultatif, s’il y a lieu. Les clés restent dans la session ouverte. Un téléchargement destiné à un réseau précis contient son profil public approuvé. Avec la version portable, importez d’abord le profil du réseau et son empreinte authentifiée indépendamment.
3. Pour inscrire un compte, téléchargez sa fiche publique. Avec un permis d’un parrain admis, demandez une offre dans le relais. Ouvrez cette offre dans le portefeuille local, examinez-la et exportez la preuve de possession. Remettez cette preuve dans le relais et attendez l’inclusion certifiée. Vous pouvez reprendre la même inscription après une interruption.
4. Dans le relais, vérifiez le même profil de réseau et demandez une preuve récente pour votre compte et celui du destinataire. Ouvrez la preuve dans le portefeuille local, vérifiez le destinataire, le montant et les frais, puis signez. Soumettez la transaction signée dans le relais. Après son inclusion, utilisez **Vérifier le règlement** pour télécharger une preuve récente et la vérifier dans le portefeuille local.

La page de signature ne fait aucune requête réseau. Votre navigateur suffit pour ouvrir le portefeuille vérifié. Les applications natives facultatives conservent leur format de sauvegarde chiffrée et les procédures de premier lancement propres à leur plateforme. [Portefeuille pour ordinateur](WALLET-DESKTOP.md#français)

## Production network profile · Profil du réseau de production

In **INITIATE GENESIS ∞**, GENESIS CONTROL prepares the browser opening request after authenticating the immutable release, financial activation, the first-block witness and current independently witnessed state. The request binds the exact native Genesis, checkpoint policy, release manifest and commissioning quorum. The enrolled constitutional Founder signs that request using the protected authority. GENESIS CONTROL retains the signed decision and exports the public browser profile and commitment. Obtain the commitment through an independent authenticated channel. The portable wallet enables SOV only after it verifies the commitment and the signed records. The current browser profile supports ML-DSA-65 and SLH-DSA-SHA2-128f.

Dans **INITIATE GENESIS ∞**, GENESIS CONTROL prépare la demande d’ouverture du réseau dans le navigateur après avoir authentifié la publication immuable, l’activation financière, le témoignage du premier bloc et l’état actuel attesté indépendamment. La demande lie le Genesis natif exact, la politique de points de contrôle, le manifeste de publication et le quorum de mise en service. Le Fondateur inscrit signe la demande avec son autorité constitutionnelle protégée. GENESIS CONTROL conserve la décision signée et exporte le profil public et son empreinte. Obtenez l’empreinte par une voie authentifiée indépendante. Le portefeuille portable active les opérations SOV après avoir vérifié cette empreinte et les documents signés. Le profil prend en charge ML-DSA-65 et SLH-DSA-SHA2-128f.

## Build and qualify

From a clean source checkout, run `npm ci --ignore-scripts`, `npm test` and `npm run build` in `wallet-adapters/browser`. The build emits two commit-named HTML files and SHA-256 checksums under `dist`. A gateway operator enables the public browser routes with `cryptogenesis.submission serve --browser-access`. For SOV it also supplies `--browser-profile` and `--browser-profile-pin`. The independently witnessed checkpoint must match the gateway's certified head. Serve the keyless gateway through HTTPS. Settlement proofs require the certified native seals for the available suffix, up to 12 blocks within the bounded browser wire size.

Release operators can build a download bound to an approved network with `npm run build -- dist --profile <profile.json> --profile-pin <commitment>`. The builder verifies the approved commitment before it embeds public network data into the two HTML files. The signed release approval covers those exact bytes. Serve the artifacts and their original quorum approvals from any mirror.

The browser verifies the independently pinned network profile, the two-family witness quorum, checkpoint freshness, authenticated account proofs and signed release bytes. A settlement proof binds the exact signed transaction to a block and to the fresh, independently witnessed tip. Use native archive verification for older transactions and full historical replay. The browser holds checkpoint and release floors for the open session. Bring the public release receipt into a new verifier session to retain the release floor.

The browser implementation uses the pinned Noble post-quantum library and the existing native signature context. Qualification includes key-generation vectors and native signature interoperability. Review browser custody, cryptographic interoperability and the exact distribution before admitting the browser build for real-value use. [Provider security record](https://github.com/paulmillr/noble-post-quantum#security)

## Policy-authorized enrollment

The local browser can recreate its public registration card from the same 24 words and optional secret before the account is registered. The wallet shows a payment action after an authenticated account proof matches its local keys.

The `cryptogenesis.wallet_enrollment.SponsoredEnrollment` worker checks a separately pinned funding policy and an issuer-signed grant for the exact public card. A SOV policy binds the admitted browser profile and a funded ordinary sponsor account. The policy caps the amount, fee, total sponsor debit and permitted block window. A valid local possession proof reaches the protected sponsor signing callback. The worker records the debit and signed envelope before submitting to the native pool. A restart can resume a queued operation or read its certified receipt without requesting a second sponsor signature. Keep the journal private, durable and shared by all workers using that policy. The sponsor retains custody of its own keys.

Le portefeuille recrée sa fiche d’inscription à partir des mêmes mots et du secret facultatif, même avant l’inscription. Le service vérifie le permis lié à cette fiche, les plafonds signés et la preuve de possession. Une politique SOV désigne un compte de parrainage approvisionné et engage le profil admis. Le service reprend la même inscription après un redémarrage. La signature postquantique de l’utilisateur reste locale.

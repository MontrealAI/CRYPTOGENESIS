# SOVEREIGN Wallet in the browser

## English

[Download and authenticate GENESIS ∞ v1.0.0](GENESIS-PARTICIPATION-EN.md#verify) · [Native SOV and network access](GENESIS-PARTICIPATION-EN.md#sov) · [Local TEST walkthrough](GENESIS-PARTICIPATION-EN.md#first-test)

SOVEREIGN KEY Ω opens as a self-contained HTML file in a standard browser. The wallet signs locally. The separate public relay obtains public proofs and submits signed payments through a gateway you choose. Keep the wallet file on the device that holds your recovery words.

1. For GENESIS ∞, authenticate the exact browser wallet and relay with the [immutable release verification steps](GENESIS-PARTICIPATION-EN.md#verify). Keep the resulting verification record. For a later update issued under an enrolled browser-wallet release policy, obtain its verifier and commitment independently, then use **Verify a software release** with the applicable policy, approval and downloaded file.
2. Open the verified wallet file locally and choose **Create wallet** or **Recover wallet**. Enter or save your 24 recovery words and your optional secret, if used. The wallet keeps its keys in the open session. A network-specific download includes the approved public network profile. In the portable build, import your network profile and its independently authenticated commitment first.
3. To enroll a new account, download its public registration card. With a grant from an enrolled sponsor, request an offer from the relay. Open the offer in your local wallet, review it and export the proof of possession. Submit that proof in the relay and wait for certified inclusion. You can resume the same enrollment after interruption.
4. In the relay, verify the same network profile and request a fresh account proof for your wallet and the recipient. Open the proof in the local wallet, review the recipient, amount and fee, and sign. Submit the signed envelope in the relay. Once included, use **Verify settlement** to download a recent inclusion proof and check it again in the local wallet.

**Interrupted TEST payment.** Keep the signed file and the displayed transaction ID. Reopen the same relay in the same browser profile, load the file and choose **Review payment**. The relay restores the first ID for that account and sequence number. Use **Verify settlement** on the original ID, even if you switch gateways. A pending or missing proof cannot establish failure. If the transfer expired, obtain a fresh witnessed proof covering the sender at or beyond expiry. Only an unchanged sequence number permits replacement of that attempt with a newly signed, unexpired payment.

While the browser saves the attempt, payment controls pause briefly. If the tab closes during this step, treat the attempt as uncertain even if no request appears to have been sent. The relay checks the sender proof again when it reserves a replacement. If the proof expires or another verified checkpoint supersedes it, load a fresh sender proof and review the payment again.

The TEST relay stores the public transaction ID and expiry under a hash of chain, account and sequence number in IndexedDB. Tabs sharing that storage serialize submissions. If storage fails, the relay stops before sending. Other devices, other origins or browser profiles, private sessions and cleared storage may lack these records. Always check the original ID before signing again.

The signing page makes zero network requests. A verified browser download needs only your browser. The optional native desktop apps retain their existing encrypted-backup format and platform first-launch procedures. [Native desktop wallet](WALLET-DESKTOP.md)

## Français

[Télécharger et authentifier GENESIS ∞ v1.0.0](GENESIS-PARTICIPATION-FR.md#verify) · [SOV natif et accès au réseau](GENESIS-PARTICIPATION-FR.md#sov) · [Exercice TEST local](GENESIS-PARTICIPATION-FR.md#first-test)

SOVEREIGN KEY Ω s’ouvre comme un fichier HTML autonome dans un navigateur standard. Le portefeuille signe localement. Le relais public distinct obtient les preuves publiques et transmet les paiements signés par la passerelle de votre choix. Gardez le portefeuille sur l’appareil qui détient vos mots.

1. Pour GENESIS ∞, authentifiez les fichiers exacts du portefeuille navigateur et du relais avec les [étapes de vérification de la version immuable](GENESIS-PARTICIPATION-FR.md#verify). Conservez le reçu. Pour une mise à jour ultérieure issue d’un canal inscrit, obtenez indépendamment le vérificateur et l’empreinte de la politique, puis utilisez **Vérifier une version du logiciel** avec la politique, l’approbation et le fichier applicables.
2. Ouvrez le fichier de portefeuille vérifié sur votre appareil et choisissez **Créer un portefeuille** ou **Récupérer un portefeuille**. Saisissez ou conservez les 24 mots et votre secret facultatif, s’il y a lieu. Les clés restent dans la session ouverte. Un téléchargement destiné à un réseau précis contient son profil public approuvé. Avec la version portable, importez d’abord le profil du réseau et son empreinte authentifiée indépendamment.
3. Pour inscrire un compte, téléchargez sa fiche publique. Avec un permis d’un parrain admis, demandez une offre dans le relais. Ouvrez cette offre dans le portefeuille local, examinez-la et exportez la preuve de possession. Remettez cette preuve dans le relais et attendez l’inclusion certifiée. Vous pouvez reprendre la même inscription après une interruption.
4. Dans le relais, vérifiez le même profil de réseau et demandez une preuve récente pour votre compte et celui du destinataire. Ouvrez la preuve dans le portefeuille local, vérifiez le destinataire, le montant et les frais, puis signez. Soumettez la transaction signée dans le relais. Après son inclusion, utilisez **Vérifier le règlement** pour télécharger une preuve récente et la vérifier dans le portefeuille local.

**Paiement TEST interrompu.** Conservez le fichier signé et l’identifiant affiché. Rouvrez le même relais dans le même profil de navigateur, chargez le fichier et choisissez **Vérifier le paiement**. Le relais retrouve le premier identifiant pour ce compte et ce numéro de séquence. Choisissez **Vérifier le règlement** pour cet identifiant, même si vous changez de passerelle. L’absence de preuve ne confirme pas un échec. Après expiration, obtenez une preuve récente attestant l’état du compte émetteur à la hauteur d’expiration ou au-delà. Pour remplacer la tentative par un nouveau paiement signé et valide, le numéro de séquence doit être inchangé.

Les commandes de paiement sont momentanément désactivées pendant l’enregistrement. Si l’onglet se ferme à ce moment, l’issue reste incertaine, même si la demande semble ne pas être partie. Le relais vérifie de nouveau la preuve de l’émetteur lors de la réservation d’un paiement de remplacement. Si elle expire ou si un autre point de contrôle vérifié la remplace, obtenez une nouvelle preuve de l’émetteur et revérifiez le paiement.

Le relais TEST enregistre dans IndexedDB l’identifiant public de la transaction et son échéance sous une empreinte du réseau, du compte et du numéro de séquence. Les onglets qui partagent ce stockage coordonnent les envois. Si le stockage échoue, le relais suspend l’envoi. Cet historique peut manquer sur un autre appareil, dans un autre profil, sur un autre site, en navigation privée ou après effacement. Vérifiez toujours l’identifiant initial avant de signer à nouveau.

La page de signature ne fait aucune requête réseau. Votre navigateur suffit pour ouvrir le portefeuille vérifié. Les applications natives facultatives conservent leur format de sauvegarde chiffrée et les procédures de premier lancement propres à leur plateforme. [Portefeuille pour ordinateur](WALLET-DESKTOP.md#français)

<a id="sov-profile"></a>

## Production network profile · Profil du réseau de production

In **INITIATE GENESIS ∞**, GENESIS CONTROL prepares the browser opening request after authenticating the immutable release, financial activation, the first-block witness and current independently witnessed state. The request binds the exact native Genesis, checkpoint policy, release manifest and commissioning quorum. The enrolled constitutional Founder signs that request using the protected authority. GENESIS CONTROL retains the signed decision and exports the public browser profile and commitment. Obtain the commitment through an independent authenticated channel. The portable wallet enables SOV only after it verifies the commitment and the signed records. The current browser profile supports ML-DSA-65 and SLH-DSA-SHA2-128f.

Dans **INITIATE GENESIS ∞**, GENESIS CONTROL prépare la demande d’ouverture du réseau dans le navigateur après avoir authentifié la publication immuable, l’activation financière, le témoignage du premier bloc et l’état actuel attesté indépendamment. La demande lie le Genesis natif exact, la politique de points de contrôle, le manifeste de publication et le quorum de mise en service. Le Fondateur inscrit signe la demande avec son autorité constitutionnelle protégée. GENESIS CONTROL conserve la décision signée et exporte le profil public et son empreinte. Obtenez l’empreinte par une voie authentifiée indépendante. Le portefeuille portable active les opérations SOV après avoir vérifié cette empreinte et les documents signés. Le profil prend en charge ML-DSA-65 et SLH-DSA-SHA2-128f.

## Build and qualify

From a clean source checkout, run `npm ci --ignore-scripts`, `npm test` and `npm run build` in `wallet-adapters/browser`. The build emits two commit-named HTML files and SHA-256 checksums under `dist`. A gateway operator enables the public browser routes with `cryptogenesis.submission serve --browser-access`. For SOV it also supplies `--browser-profile` and `--browser-profile-pin`. The independently witnessed checkpoint must match the gateway's certified head. Serve the keyless gateway through HTTPS. Settlement proofs require the certified native seals for the available suffix, up to 12 blocks within the bounded browser wire size.

Run the interrupted TEST browser journey on a clean build with Chromium and Playwright installed.

```sh
source_id=$(git rev-parse HEAD)
stem="wallet-adapters/browser/dist/SOVEREIGN-WALLET-$(git rev-parse HEAD | cut -c1-12)-browser"
python -m qualification.browser_wallet_journey --source "$source_id" --wallet "$stem.html" \
  --relay "$stem-relay.html" --interruption --output browser-interruption.json \
  --public-evidence browser-replay
```

For an isolated native certificate rehearsal, add `--certificate-fixture`. This replaces separate TLS peers with an in-process native sealer. Both modes use disposable identities and a loopback gateway behind a browser route. They provide no deployed endpoint or independent custody evidence.

On a second installation, copy only the new public evidence directory. Supply the pinned TEST profile commitment and the original payment ID recorded outside that directory. The original four-block verifier checks the witnessed checkpoint, each certified block, both receipts, the fee, the remaining balance and total supply. Admission height is a gateway observation. The verifier requires the specific preceding height from this fixture, without attributing it to validators.

```sh
python -m qualification.verify_browser_interruption browser-replay --pin "$profile_pin" --id "$payment_id"
```

For the full check, keep the profile pin, transaction ID and late archive digest from the original journey report separately from the replay directory. Supply `profile_pin`, `certified_payment.id` and `aged_out_archive_verification.archive_sha256` as the variables below. The command replays all 15 native round certificates and the two witnessed checkpoints, checks that the earlier history is the exact prefix and counts one payment after the browser proof ages out. A missing or altered round cannot pass the full check. Older evidence with four blocks remains readable with the first command only.

```sh
python -m qualification.verify_browser_interruption browser-replay \
  --pin "$profile_pin" --id "$payment_id" --archive-sha256 "$archive_sha256"
```

For historical recovery, append `--historical-at "$recent_verified_at" --archive-at "$archive_verified_at"` using the observation times from the original report. Omit the second flag for the four-block check. These times cannot establish present freshness or uptime. The hosted browser workflow counts every attempted payment POST before contacting the local gateway, tests an interrupted portable relay and an ordinary bundled relay, then verifies the saved public outputs in separate processes.

**Vérification indépendante.** Sur une seconde installation, utiliser le dossier des preuves publiques. Conserver séparément l’empreinte du profil, l’identifiant du paiement et l’empreinte SHA-256 de l’archive. La première commande vérifie les deux reçus au bloc 4. La hauteur d’admission est une observation de la passerelle. Elle doit correspondre à la hauteur précédente dans cet essai. La seconde commande vérifie aussi les 15 tours de consensus, les deux points de contrôle et l’unicité du paiement au-delà de la fenêtre du navigateur. Après expiration, fournir les instants d’observation du rapport d’origine avec `--historical-at` et `--archive-at`. La relecture historique ne prouve ni la disponibilité actuelle ni la durée de fonctionnement.

Release operators can build a download bound to an approved network with `npm run build -- dist --profile <profile.json> --profile-pin <commitment>`. The builder verifies the approved commitment before it embeds public network data into the two HTML files. The signed release approval covers those exact bytes. Serve the artifacts and their original quorum approvals from any mirror.

The browser verifies the independently pinned network profile, the two-family witness quorum, checkpoint freshness, authenticated account proofs and signed release bytes. A settlement proof binds the exact signed transaction to a block and to the fresh, independently witnessed tip. Use native archive verification for older transactions and full historical replay. The browser holds checkpoint and release floors for the open session. Bring the public release receipt into a new verifier session to retain the release floor.

The browser implementation uses the pinned Noble post-quantum library and the existing native signature context. Qualification includes key-generation vectors and native signature interoperability. Review browser custody, cryptographic interoperability and the exact distribution before admitting the browser build for real-value use. [Provider security record](https://github.com/paulmillr/noble-post-quantum#security)

## Policy-authorized enrollment

The local browser can recreate its public registration card from the same 24 words and optional secret before the account is registered. The wallet shows a payment action after an authenticated account proof matches its local keys.

The `cryptogenesis.wallet_enrollment.SponsoredEnrollment` worker checks a separately pinned funding policy and an issuer-signed grant for the exact public card. A SOV policy binds the admitted browser profile and a funded ordinary sponsor account. The policy caps the amount, fee, total sponsor debit and permitted block window. A valid local possession proof reaches the protected sponsor signing callback. The worker records the debit and signed envelope before submitting to the native pool. A restart can resume a queued operation or read its certified receipt without requesting a second sponsor signature. Keep the journal private, durable and shared by all workers using that policy. The sponsor retains custody of its own keys.

Le portefeuille recrée sa fiche d’inscription à partir des mêmes mots et du secret facultatif, même avant l’inscription. Le service vérifie le permis lié à cette fiche, les plafonds signés et la preuve de possession. Une politique SOV désigne un compte de parrainage approvisionné et engage le profil admis. Le service reprend la même inscription après un redémarrage. La signature postquantique de l’utilisateur reste locale.

# WALLET ∞ · TEST-Y · Local identities / Identités locales

**Private network · Public verification only**  
**Réseau privé · Vérification publique uniquement**

Use this standalone wallet to create a new local TEST-Y identity, back it up and check a historical receipt. It cannot open a prior wallet, enroll you, access the operator, sign, request TEST or transfer anything. TEST has no monetary value.

Ce portefeuille autonome permet de créer une identité locale TEST-Y, de la sauvegarder et de vérifier un reçu historique. Il ne permet pas d’ouvrir un ancien portefeuille, de s’inscrire, de joindre l’exploitant, de signer, de demander des TEST ou de transférer quoi que ce soit. Les TEST sont sans valeur monétaire.

## Open and return / Ouvrir et revenir

1. Compare the ZIP’s SHA-256 with an independently trusted build. Use a clean browser on a trusted device without extensions. Extract the ZIP. Disconnect from the network and open `WALLET-TEST-Y.html` as a local file. Hosted copies intentionally leave personal inputs unavailable.
2. Choose **Create**. Use a fresh, long, random passphrase unique to this test. Never enter seed words, credentials or a real wallet password. Select **Save encrypted backup**. Confirm the new `.testy` file is saved. Keep the file and passphrase separately. Record the full public fingerprint. No account or secret is saved by the app.
3. In a fresh browser on a second trusted device, open a verified copy of the same HTML file. Choose **Recover**. Select only the backup you just created and supply its passphrase. Compare the entire public fingerprint and account. A mismatch means stop. There is no central reset. Close the page when done.
4. Separately, select `TEST-Y-H15.zip` under **Verify a saved history**. After signature verification search for the full envelope ID below. The historical visitor’s payment is independent of your new local identity. If a receipt is missing, preserve the original ID and do not resend.

1. Comparez l’empreinte SHA-256 de l’archive à celle d’une compilation de confiance obtenue indépendamment. Utilisez un navigateur vierge, sans extension, sur un appareil de confiance. Décompressez l’archive. Déconnectez le réseau et ouvrez `WALLET-TEST-Y.html` localement. La saisie de données personnelles est désactivée sur le Web.
2. Choisissez **Créer**. Utilisez une longue phrase secrète inédite et aléatoire pour ce seul essai. Ne saisissez jamais de mots de récupération, d’identifiants ou de mot de passe réel. Cliquez sur **Enregistrer la sauvegarde chiffrée**. Vérifiez la présence du fichier `.testy`. Conservez le fichier et la phrase séparément. Notez l’empreinte publique complète. L’application ne conserve ni compte ni secret.
3. Sur un deuxième appareil de confiance, ouvrez une copie vérifiée du même fichier HTML dans un navigateur vierge. Choisissez **Récupérer**, sélectionnez la sauvegarde que vous venez de créer et entrez la phrase. Comparez toute l’empreinte et le compte. En cas d’écart, arrêtez. Aucune réinitialisation centrale n’est possible. Fermez la page après utilisation.
4. Sélectionnez séparément `TEST-Y-H15.zip` sous **Vérifier un historique enregistré**. Après vérification des signatures, cherchez l’identifiant complet ci-dessous. Le paiement historique du visiteur est indépendant de votre nouvelle identité. Si le reçu manque, conservez l’identifiant d’origine et ne renvoyez rien.

### Compare a receipt / Comparer un reçu

In the block reader, enter the original payment ID under **Blocks** and choose **Verify a payment**. After verification, select **Save this historical receipt**. Keep the original ID separately. In the offline wallet, complete step 4 with that ID, then select the saved JSON file. No identity or backup is needed. The wallet compares every byte with a receipt reconstructed from the verified archive. A different original ID, a modified file or an unreadable copy cannot confirm the match. Preserve both files and the original ID. Never send again on this basis.

Dans le lecteur de blocs, entrez l’identifiant du paiement d’origine sous **Blocs** et choisissez **Vérifier un paiement**. Après la vérification, choisissez **Enregistrer ce reçu historique**. Conservez l’identifiant d’origine séparément. Dans le portefeuille hors ligne, suivez l’étape 4 avec cet identifiant, puis sélectionnez le fichier JSON enregistré. Aucune identité ni sauvegarde n’est nécessaire. Le portefeuille compare chaque octet au reçu reconstitué à partir de l’archive vérifiée. Un autre identifiant, un fichier modifié ou une copie illisible empêchent de confirmer la correspondance. Conservez les deux fichiers et l’identifiant d’origine. Ne renvoyez pas le paiement.

**H13 · Lost response / Réponse perdue · 250 atoms / atomes**

`352e91686ddb0ad244e843b8bdd6f6845e6d88862f69e4b0cd750287987f31a0`

**H15 · 888 atoms / atomes**

`d43b97d82079469e4434f9414f0add0323fc5a53cf5c617be0abbbccb265899a`

[Independent anchors / Repères indépendants](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-8194268693) · [Full native replay / Relecture native complète](https://github.com/MontrealAI/CRYPTOGENESIS/tree/main/docs/test-y/observer)

## Format v1

- Browser with secure local Web Crypto, BigInt, modern Unicode support and file downloads. The HTML includes its scripts, CSS and license notices. The app does not use browser storage. The browser, OS or extensions can retain data. JavaScript cannot guarantee memory erasure.
- The original Genesis determines the chain identifier. The pinned RC9 derivation uses new 256-bit entropy, an empty additional secret and index 0. Both ML-DSA-65 and SLH-DSA-SHA2-128f contribute to the proposed account and receive-card fingerprint. No operational keys are involved.
- The 371-byte backup authenticates a versioned TEST-Y domain, Genesis, chain ID, fresh 16-byte salt and 12-byte IV. PBKDF2-HMAC-SHA-256 with 600,000 iterations derives a non-exportable AES-256-GCM key. Only the 32-byte entropy is encrypted with a 128-bit authentication tag. The passphrase protects the backup. It cannot reproduce a lost file. Use 16–256 NFC characters with at least eight distinct non-space characters, no outer whitespace or controls.
- Le navigateur doit permettre la cryptographie locale et les téléchargements. L’application n’utilise pas le stockage du navigateur. Le système et les extensions peuvent conserver des traces. JavaScript ne garantit pas l’effacement complet de la mémoire. La sauvegarde chiffrée de 371 octets est liée à cette Genèse. La phrase seule ne peut pas remplacer le fichier perdu. Utilisez de 16 à 256 caractères, dont huit différents hors espaces, sans caractères de contrôle ni espaces au début ou à la fin.

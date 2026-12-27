# SOVEREIGN Ω WALLET ∞ · LIGHT 00001 · Encrypted TEST recovery

**Inactive browser candidate. Disposable TEST identities only.** Preserve the original 25 TEST request, browser profile, device and journals. Do not retry. The [offline desktop release](../rc7_desktop/README.md) and [portable Linux companion](../rc7_portable/README.md) use different formats. Keep Constitutional wallets and LIGHT wallets separate.

## English

Open the authenticated TEST page. It reads the approved source automatically and checks history locally. If the checkpoint expires, refresh certified blocks. No registration or payment starts on page load.

1. Create a disposable code, record it privately, enter it and open the wallet. Choose **Save or restore an encrypted file**. Enter your code again in the wallet, then enter the same unique passphrase twice under **Save this wallet**. Keep the downloaded file and passphrase apart. Test recovery before relying on it.
2. For a new, never registered disposable wallet only, request TEST once. Check the registration receipt and the match to your saved request. A missing response leaves the request on hold. Never interpret a balance as proof of a particular submission.
3. Review the address, amount, 9 TEST fee, total and resulting balance. Enter your code again to sign once. Verify the payment ID locally. Preserve unresolved IDs. Never resend on a timeout.
4. Close the original wallet. On another device use **Recover from a file** and **Open read-only**. Compare the wallet address and receipt. A missing prior ID can be recovered from replayed history. A local hold takes precedence. Reveal the code only in private if needed. Lock when finished.

The file contains only the 32-byte recovery secret. Its fixed 84 bytes are LIGHT001, a random 16-byte salt, a random 12-byte IV, 32 ciphertext bytes and a 16-byte authentication tag. Web Crypto derives a nonextractable AES-256-GCM key using PBKDF2-SHA256 with 600,000 iterations. The authenticated context binds the TEST format and exact chain. Choose a long, unique random passphrase. Offline guessing remains possible. Neither the code nor the passphrase is intentionally written to browser storage. JavaScript cannot promise memory erasure. Trust in the delivered application and device is required.

A key backup cannot migrate a pending journal, discover an unrecorded request, revoke an old device or coordinate writable profiles. Restoring a file only enables inspection. Keep the original records. Never resume signing by code while a prior operation or device remains unresolved. There is no new authority, public transport, independently operated NODE or SOV activation here.

## Français

**Version inactive pour essais avec des identités jetables.** Conservez la demande initiale de 25 TEST, son appareil et ses journaux. Ne la renvoyez pas. Les formats du portefeuille de bureau et de LIGHT sont distincts. Séparez aussi les deux réseaux.

1. La page autorisée vérifie automatiquement l’historique. Créez un code, conservez-le en privé et ouvrez le portefeuille. Ressaisissez votre code puis choisissez **Sauvegarder ce portefeuille**. Saisissez deux fois une longue phrase secrète unique. Séparez le fichier de la phrase et essayez la récupération.
2. Pour un nouveau portefeuille jetable uniquement, demandez les TEST une seule fois. Vérifiez le reçu d’inscription et sa correspondance avec la demande locale. Si la réponse manque, ne répétez pas la demande.
3. Vérifiez le destinataire, le montant, les frais de 9 TEST, le total et le solde prévu. Ressaisissez le code, signez une seule fois puis vérifiez le reçu sur votre appareil. Gardez toute référence en attente.
4. Fermez le portefeuille d’origine. Sur un autre appareil, choisissez **Récupérer à partir d’un fichier**, puis **Ouvrir en lecture seule**. Comparez l’adresse et le dernier reçu. Affichez le code uniquement en privé. Verrouillez le portefeuille à la fin.

Le fichier chiffré est lié au réseau et ne contient que le secret de récupération. Il ne transfère aucun journal, ne révoque aucun appareil et ne coordonne pas deux appareils actifs. Une phrase faible peut être devinée hors ligne. Conservez les traces d’origine. Ne reprenez aucune signature tant qu’un envoi ou un ancien appareil reste en suspens.

## Reproduction

Run `node --test research/genesis_test/rc7_browser/test_vault.mjs` with Node 24.24.0. Run the [isolated browser workflow](../../../.github/workflows/rc5-simultaneous-visitors.yml) from the reviewed commit for the full fixture. It authenticates both archives and builds the pinned original and renewal overlays before testing the previous visitor controls and this candidate separately. The additional argument to race.py is `--backup`.

The build checks the previous 37-file inventory and actual renderer digest. Only community_public_render.py changes. [Expected outputs](check_backup.py) bind the new inventory and resulting module. The browser harness uses the compatibility reader and real local native replay in Chromium with temporary HTTPS origins. Two overlapping submissions are expected in total, one registration and one payment, each with a deliberately lost response. File recovery requires zero submissions. Firefox and WebKit exercise backup interoperability only. An engine check cannot qualify physical Safari, a deployed reader or independent custody. Check the exact run before citing results.

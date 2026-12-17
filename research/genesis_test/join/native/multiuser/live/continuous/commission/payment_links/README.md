# Payment links and QR codes / Liens de paiement et codes QR

**Private TEST candidate.** Use this optional build only in a separate, authorized trial. Keep the original [integrated browser](../integrated/START-HERE.md) and all previous histories intact. This folder adds no endpoint, release, signer or public access.

**Essai privé uniquement.** Cette version facultative exige un essai distinct et autorisé. Conservez le site d’origine et tous les historiques. Aucun accès public.

## Request a payment / Demander un paiement

1. In a funded TEST wallet, choose **Receive**. Enter a positive whole amount under **Request TEST**. Select **Copy payment link** or let the payer scan the code with their phone camera. The link discloses your TEST address and the amount.
2. As payer, open your independently trusted trial site. Select **Send** and paste the link in **Payment link (optional)**. A link opened directly in a new tab also offers a preview. Confirm the site and network independently before opening a link. Never restore a wallet on a site supplied only by a payment request.
3. Compare the full address with the recipient directly. Check previous activity, the amount, fee and total. **Review in Send** fills in the normal form. Only press **Send** if everything matches. Each request is reusable. If the payment is pending, recheck the original ID instead of creating another payment.

1. Dans un portefeuille approvisionné, choisissez **Recevoir**. Inscrivez un montant entier positif sous **Demander des TEST**. Sélectionnez **Copier le lien de paiement** ou laissez la personne qui paie scanner le code avec son téléphone. Le lien révèle votre adresse TEST et le montant.
2. Pour payer, ouvrez le site d’essai déjà authentifié. Choisissez **Envoyer**, puis collez le lien dans **Lien de paiement (facultatif)**. Un lien ouvert dans un nouvel onglet propose aussi un aperçu. Vérifiez d’abord le site et le réseau par un moyen indépendant. Ne restaurez jamais un portefeuille sur la seule foi d’une demande de paiement.
3. Confirmez l’adresse complète auprès du destinataire. Vérifiez l’activité, le montant, les frais et le total. **Examiner avant l’envoi** remplit le formulaire habituel. Choisissez **Envoyer** uniquement si tout concorde. Une demande est réutilisable. Si le paiement est en attente, revérifiez son identifiant d’origine sans créer un autre paiement.

## Reproduce offline

Start in this directory with the complete repository and an empty private scratch directory. Set BUILD to the [private build](../single_host/README.md) and SCRATCH to that empty directory. Use absolute paths. The project already contains the QR generator and independent decoder used here.

~~~bash
set -eu
umask 077
: "${BUILD:?}" "${SCRATCH:?}"
python -I -B ../node_access/build.py "$BUILD/builds/candidate/web" "$SCRATCH/base"
python -I -B check.py "$SCRATCH/base"
python -I -B browser_check.py "$SCRATCH/base" "$BUILD/private/chromium"
python -I -B build.py "$SCRATCH/base" "$SCRATCH/requests"
sha256sum "$SCRATCH/requests/PAYMENTS.json"
~~~

The exact parent manifest is `f2ca287c6a5ba40dd9d0b8a4bf71044d10c0341b3af9068443fe15b123676470`. The separate 31-file build produced `7606af89613e76ca98dfaca797723e5d7c09b083f820076cb1f87d4002660157` on Python 3.12.16. Only wallet.html, phone.js and requests.js differ. The generated application excludes runtime trust data. A private trial must supply the original authenticated trust document and correct HTTPS subpath separately. No worker, transport or signing changes.

**Coverage.** Two builds and file readbacks, rejection of changed source, three project jsQR decodes including the 331-byte limit, EN/FR form handlers, original wallet fee display and expiry controls in a Node 24.24.0 DOM double. The test uses synthetic data and no network. An additional offline Chromium test renders the generated wallet at widths 1120 and 390. It blocks all real requests, checks the failed bootstrap, supplies a synthetic wallet view, decodes the rendered canvas, and checks that reconnecting alone never re-enables spending. It exercises Live, Synchronizing, Pending, Paused, Read-only and Offline in both languages. Live requires the existing verified wallet lease. Offline reflects the browser connectivity signal. A reachable device with an unverified route can still be paused. The original viewer is unchanged. Physical scans, device compatibility, payment settlement and return visits with this build remain unqualified.

**Boundaries.** Requests are unauthenticated hints. Pasted links must exactly match this site, path, trust digest and session, with a known guest address and sufficient verified funds including fees. No pasted destination is fetched. A fresh tab still depends on an independently trusted origin and network pin. Reissue links after a change of site or trust digest. Amount and address stay in the URL fragment but can be recorded by messaging apps and scanners. QR generation uses a fixed 13-M profile. Longer URLs up to 512 characters can be copied. No camera access, CDN or QR service is required by the wallet.

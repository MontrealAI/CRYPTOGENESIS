# SOVEREIGN Ω ∞ · START HERE / COMMENCER ICI

**Offline · Unsigned engineering build · Valueless TEST**  
**Hors ligne · Version expérimentale non signée · TEST sans valeur**

## English

1. Use a desktop browser. Before opening the HTML, compare its SHA-256 with a copy of the digest obtained independently from a trusted reviewer. A digest supplied by the same sender alone cannot establish authenticity. If unsure, stop and watch the recording instead.
2. Open **Entrance-TEST-UNSIGNED.html** locally. Select **Open included reader → Verify history**. The reader has its own EN and FR controls.
3. Look for historical block **7**. Bob received **7 TEST**. The sender paid **9 TEST** in fees. Explore the other sample receipts or close the tab. Sharing stays off.
4. To check the exact #218 review archive instead, open **Check-TEST-UNSIGNED.html**, choose **Check app.car** and select the extracted app.car. Only the pinned sample reader runs. A different serialization requires separate review.

No installation, wallet or recovery phrase is needed. Never enter a secret. The sample comparison does not check validator signatures, show a live balance or authorize spending. File delivery is separate from official release approval.

## Français

1. Utilisez un navigateur sur ordinateur. Avant d’ouvrir le fichier HTML, comparez son empreinte SHA-256 à celle obtenue séparément auprès d’une personne de confiance qui a vérifié la version. L’empreinte fournie par le même expéditeur ne suffit pas. En cas de doute, regardez la vidéo.
2. Ouvrez **Entrance-TEST-UNSIGNED.html** localement. Choisissez **FR → Ouvrir le lecteur intégré**, puis **FR → Vérifier l’historique** dans le lecteur.
3. Repérez le bloc historique **7**. Bob a reçu **7 TEST**. L’expéditeur a payé **9 TEST** de frais. Explorez les autres reçus de l’exemple ou fermez l’onglet. Le partage reste désactivé.
4. Pour vérifier l’archive exacte de la révision nº 218, ouvrez **Check-TEST-UNSIGNED.html**. Choisissez **Vérifier app.car** et sélectionnez le fichier app.car extrait. Seul le lecteur de l’exemple est exécuté.

Aucune installation et aucun portefeuille requis. Ne saisissez jamais de secret. La comparaison avec l’exemple ne vérifie pas les signatures des validateurs. Elle ne donne ni solde actuel ni autorisation de paiement. Cette version n’a pas reçu d’approbation officielle.

## SHA-256

```
1bf084d3bcd10d65fb58897e4e24ec228b8a4def7ab199a81155f5eaee0214ce  Entrance-TEST-UNSIGNED.html
0c9fd4b8e2b92dab8c1b755fccd879406bd5fd0d1d6c37164ad0c049b7534c69  Check-TEST-UNSIGNED.html
83831e4a944b2a85952746c538b7b2d0b068af91cb0ecf50e5d2ddae90d7f6dc  app.car
```

## Reproduce locally / Reproduction locale

Follow the [application build](README.md) through test.mjs with the browser option. Keep the same CHROMIUM variable and run from the application directory.

```sh
python portable.py "$D/one/app.car" "$D/lab/verified/reader.html" "$D/portable"
python check_portable.py "$D/portable" "$D/one/app.car"
```

Use separate directories for a second build. Compare both HTML files byte for byte. The local trial closes the publisher and restarts the replica store within one process. The receiver checks its two successors with temporary keys. Its local database cannot establish the latest release for an unrelated fresh device. Field operators must use the [separate field procedure](https://github.com/MontrealAI/CRYPTOGENESIS/blob/4dd7f0fe5a737bea22ca21cd6e7124a199328a21/research/node-app/desktop/FIELD.md) and the approvals in #184. No public serving or real outage is implied.

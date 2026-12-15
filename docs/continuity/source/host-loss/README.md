# Join after interruption · Rejoindre après une interruption

**Offline TEST only · TEST hors ligne uniquement**

This is a separate disposable history. Keep the earlier [seven-block proof](../hybrid-h7)
intact. These files authorize no live connection, grants, admission or spending.
The gateway and one validator process stopped. Both clean observers used a relay.
The Linux host, wallet origin and witness controller remained online. These were
scripted local browsers. No independent site, physical phone or machine loss is attested.

Cet essai utilise sa propre chaîne TEST sans valeur. Ne mélangez pas ses preuves
avec celles du premier essai. Un validateur et la passerelle principale ont été
arrêtés. Deux observateurs vierges ont utilisé le relais. Le même ordinateur a
hébergé les navigateurs automatisés et le témoin. L’arrêt physique de la machine
et le parcours sur téléphone cellulaire restent à démontrer.

## Browser · Navigateur

1. Check the file hashes against an independently saved copy of the evidence
   in [#188](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188). Stop on any mismatch.
2. Extract the ZIP. Disconnect. Open verify-payment.html locally in Chromium.
3. Select trust.json, payment-h7.jsonl, then payment-h4.jsonl. Choose **Verify offline**.
   Look for **Same receipt 4 → 7**. The original 7 TEST transfer incurred one 9 TEST
   fee. The validator change occurred at 5. A different payment settled at 6.

1. Comparez les empreintes à une copie indépendante du registre. En cas d’écart, arrêtez.
2. Extrayez le ZIP. Hors connexion, ouvrez verify-payment.html dans Chromium.
3. Choisissez trust.json, payment-h7.jsonl puis payment-h4.jsonl et lancez la vérification.
   Le même reçu apparaît aux blocs 4 et 7. Le virement de 7 TEST a coûté 9 TEST
   une seule fois. Le changement de validateur au bloc 5 précède le second paiement au bloc 6.

## Signer-free replay · Relecture sans clés privées

Use the separately authenticated [NODE r6](https://github.com/MontrealAI/CRYPTOGENESIS/tree/9e71719f047ac4dff67f3616f4746cf20ad0bcd7/research/genesis_test/node)
on Linux x86-64. Install in an empty private directory with `bash node install`.
Set NODE to its absolute path. From this directory run the following commands.
Sous Linux, installez NODE r6 dans un dossier privé vide. Définissez NODE comme
son chemin absolu et exécutez ces commandes depuis ce répertoire.

```bash
sha=c22b74438da2b0cbf9db2906fd13ed321835f124ae06248c9dbd4a802e3366db
first=0c90ba0dd6c09c55b6ad15fc10b67378b3275fe365d94452c2bf20103d11ecd0
"$NODE/env/bin/python" -IB ../../../../scripts/verify_host_loss.py "$NODE" \
  SOVEREIGN-HOST-LOSS-TEST-h7.zip "$sha" "$first" > replay.json && cmp receipt.json replay.json
```

The verifier authenticates the archive at historical time. It checks both wallet
downloads, original checkpoint, native certificates, retired seat, account nonces
and all 10,000 TEST. Seat lists count the intersection of precommit and certificate
signatures. The event log records the harness observations. A signature proves
neither a power cut nor who controlled a machine. The two browser copies are
historical evidence only. No browser state is transferred by a mirror.

Le vérificateur contrôle les deux téléchargements, les certificats, le retrait,
les compteurs et les 10 000 TEST à la date de l’essai. Les listes de sièges
indiquent les signatures communes aux préengagements et aux certificats. Les
événements sont des observations du test. Un miroir ne transfère pas l’état
du navigateur et ne prouve pas la disponibilité actuelle du réseau.

## SHA-256

```
55ed522d41ec9bb93ae38013449d4791aa49b311489197c78fda3f1190828655  trust.json
a7841b660c49ba9e499d4be70685974c234245e6e4ab1336795c3b49d5b62d1c  verify-payment.html
1774b27b31d333df10d179a49f4ac5b09b17c46c3f6151ffee831e71c3dc1ddf  receipt.json
c22b74438da2b0cbf9db2906fd13ed321835f124ae06248c9dbd4a802e3366db  SOVEREIGN-HOST-LOSS-TEST-h7.zip
4f7c5b8d220dca35aa24d5946464670277a8d0b7a22ebed7d60eed37d5d5553b  ../../../../scripts/verify_host_loss.py
```

## Optional offline CAR · Archive CAR facultative

Compare the CID below with the independently retained root before restoring.
Comparez cet identifiant à la copie indépendante avant la restauration.

```bash
root=bafybeigwst2ohuo23v64mj72xc3hjqxlyn6qv4gstoecv2pwj6hxlqlecy
python3 -IB ../mirror.py pack SOVEREIGN-HOST-LOSS-TEST-h7.zip proof.car --host-loss --cid "$root"
python3 -IB ../mirror.py restore proof.car recovered --host-loss --cid "$root"
cmp SOVEREIGN-HOST-LOSS-TEST-h7.zip recovered/SOVEREIGN-HOST-LOSS-TEST-h7.zip
```

Use a new output path each time. The CAR carries only the pinned ZIP.
Retain the verifier and trust files separately. No pinning provider is required.
Utilisez une nouvelle destination. Le CAR contient uniquement le ZIP. Conservez
séparément les fichiers de vérification. Aucun fournisseur imposé.

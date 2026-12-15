# A receipt across two gateways · Un reçu, deux passerelles

**Archived, valueless TEST. One Linux host.** No wallet, login, installation or live
service needed for the browser check. No rewards or conversion. This is a separate
history from the original r2 seven-block example. Never mix their checkpoints.

**TEST archivé, sans valeur. Un seul hôte Linux.** Le contrôle Web ne demande ni
portefeuille, ni compte, ni installation, ni service actif. Aucune récompense ni
conversion. Ne mélangez pas les preuves de cet essai avec celles de la version r2.

## Try it offline | Vérifiez hors ligne

1. Save the ZIP, trust.json and verify-payment.html separately. Compare their SHA-256
   hashes with [the evidence record](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7726940421)
   using an independently retained copy. Stop on any difference. Extract the ZIP.
2. Disconnect. Open the authenticated HTML locally in Chromium. Select trust.json,
   payment-h7.jsonl and payment-h4.jsonl in that order. Press **Verify offline**.
3. Expect **Historically verified · Same receipt 4 → 7**. Check the full transaction
   ID, 7 TEST amount, 9 TEST fee and seat-d → seat-e at 5. The second file shows
   the same payment with more history. Neither copy needs relay access. Public
   TEST addresses, amounts, signatures, public keys and times are visible.

1. Enregistrez séparément le ZIP, trust.json et verify-payment.html. Comparez
   leurs empreintes SHA-256 à une copie indépendante du registre de preuves.
   Arrêtez en cas de différence. Décompressez le ZIP.
2. Hors connexion, ouvrez le HTML authentifié dans Chromium. Choisissez trust.json,
   payment-h7.jsonl et payment-h4.jsonl, dans cet ordre. Cliquez sur **Vérifier hors ligne**.
3. Attendez **Historique vérifié · Même reçu 4 → 7**. Vérifiez l’identifiant complet,
   le paiement de 7 TEST, les frais de 9 TEST et la relève de D par E au bloc 5.
   Le fichier h7 prolonge l’historique du même paiement. Les adresses TEST, montants,
   signatures, clés publiques et heures sont lisibles.

## Evidence | Preuve

The first payment waited below quorum. The primary API closed after block 4.
The prior roster certified the replacement at 5. E helped certify a second payment
of 3 TEST through the alternate at 6. B returned at 7. The original browser
rechecked the earlier receipt after recovery. An identical retry was exercised for
each transfer. Receipt inclusion and membership are verifiable. Settlement and fees
require native replay. Timing, stopped processes and recovery actions are harness
observations. No claim of independent administration, cellphone access or present
availability. One controller supplied both sets of signed witness data.

Le premier paiement a attendu le retour du quorum. La passerelle principale a
fermé après le bloc 4. Le groupe sortant a certifié le remplacement au bloc 5.
E a participé à la certification du second paiement de 3 TEST au bloc 6 et B
est revenu au bloc 7. Le portefeuille a revérifié le premier reçu après la reprise.
Le rejeu natif recalcule les soldes et frais. Les interruptions sont des observations
locales. Les deux sources d’attestations relevaient du même administrateur.

## Signer-free replay | Rejeu sans clés de signature

Use the verified [NODE r3](https://github.com/MontrealAI/CRYPTOGENESIS/commit/74526394c9a289dd4e9a7d3597152d15469205d6)
and the [wallet replay tool](https://github.com/MontrealAI/CRYPTOGENESIS/blob/2c425115c171fe3790780b39731552194511852f/research/genesis_test/community/replay_hybrid.py)
from separate authenticated sources. Set NODE to the installed directory, REPLAY to
the absolute path of the script. From this directory run the following.

Utilisez le nœud r3 et le vérificateur ci-dessus, obtenus séparément. Définissez
NODE et REPLAY avec les chemins absolus, puis exécutez ces commandes ici.

```bash
sha=6804d3297c89f08c44a08022cff8c596c7d418ce41997a7207e052701e73414b
first=e50e18e66352b3fc066a57241ebdeb48c135e2ad69289964cec44d00cee4eb6f
proof=SOVEREIGN-HYBRID-TEST-h7.zip
"$NODE/env/bin/python" -IB "$REPLAY" "$NODE" "$proof" "$sha" "$first"
"$NODE/env/bin/python" -IB ../../../../scripts/score_test_duties.py "$NODE" "$proof" trust.json --hybrid-verifier "$REPLAY" --check duties.json
```

Expected / Résultat attendu · 87 + 95 + 64 + 9752 + 2 = 10,000 TEST.
21 joint precommits and certificates / 21 tâches certifiées. No payout / Aucun paiement de récompense.

## Offline IPFS transport | Transport IPFS hors ligne

```bash
cid=bafybeiefzcltv3jnhpikcdqetsmww67257cognca5kcmzacvuafwk5dqoa
python3 -IB ../mirror.py pack "$proof" ../hybrid.car --hybrid --cid "$cid"
python3 -IB ../mirror.py restore ../hybrid.car ../restored --hybrid --cid "$cid"
cmp "$proof" "../restored/$proof"
```

Local CAR only. No remote pin or availability implied. The CID identifies content.
Authenticate the starting point separately. A full replay remains necessary for balances.

CAR local uniquement. Aucune disponibilité distante garantie. Le CID identifie le contenu.
Authentifiez le point de départ séparément. Rejouez le registre pour contrôler les soldes.

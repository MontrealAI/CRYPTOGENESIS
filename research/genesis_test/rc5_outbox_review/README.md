# SOVEREIGN Ω · TEST RC7 · Interrupted payments / Paiements interrompus

The [TEST build](../constitutional_testnet/INSTALLED.md) installs these checks
in the standard wallet application. The ordinary build retains its original
wallet. The [original RC5 experiment](https://github.com/MontrealAI/CRYPTOGENESIS/tree/a072c8fa2760798da9fa2f5dc91970dc04e97a87/research/genesis_test/rc5_outbox_review)
recorded a competing submission on both disposable networks.

Use the same private TEST directory after restart. Keep each network’s data,
vaults, signers and backups separate. Never move credentials or pending records
to the other network. Preserve the original LIGHT request for 25 TEST.
Only disposable identities belong in this trial.

The wallet inventories the private outbox under lock, including temporary files.
It checks the chain, transaction ID, payer and fee sponsor reservations and
counts a temporary and final hard-link pair once. A repeated ID or a competing
nonce stays on hold. Ambiguous files block new submissions. The receipt button
only consults local verified history. Synchronize first. Only a normal published
entry with a verified receipt for the same chain and ID can be removed.
Keep staged and linked files intact even after inclusion. No timer, expiry or
gateway response can clear the hold.

## Installed check / Contrôle du paquet installé

On Linux use the isolated environment from the [installation guide](../constitutional_testnet/INSTALLED.md).
Use Python 3.12.16 and OpenSSL 3.5.10. The test needs no public gateway.
Use a dedicated TEST directory you control when opening the wallet.
An empty directory starts an unconfigured wallet and cannot recover prior holds.

Sous Linux, utilisez l’environnement isolé du [guide](../constitutional_testnet/INSTALLED.md)
avec Python 3.12.16 et OpenSSL 3.5.10. Le contrôle ne contacte aucune passerelle publique.
Le portefeuille doit retrouver son dossier TEST privé d’origine à chaque démarrage.
Un dossier vide ne permet pas de retrouver les opérations en attente.

```sh
"$WORK/env/bin/python" -IB "$Q/../rc5_outbox_review/test_guard.py" -v
"$WORK/env/bin/sovereign-wallet" --help
```

The four- and seven-validator trials use independent disposable histories of
10,000 units each. Sixteen interrupted writes cover both sides of hard-link
publication. Twelve competitors per fixture race for one account nonce.
Only unrelated payments are included. The sink drops acknowledgements.
Native replay verifies the new tips and conservation. Capacity records and
the sponsor projection are structural checks. No field settlement is claimed.
This relies on cooperating processes and private local storage. Separate
copies of a volume require separate custody controls.

La version TEST vérifie les fichiers temporaires et les transactions en attente
sous verrou. Un même numéro de séquence du payeur ou du commanditaire bloque
un deuxième envoi. La vérification consulte uniquement l’historique certifié
local. Synchronisez d’abord. Seul un reçu vérifié sur le bon réseau permet de
retirer une copie ordinaire. Conservez les fichiers temporaires et leurs liens.
Gardez les dossiers, les clés et les sauvegardes des réseaux séparés. Ne renvoyez
jamais la demande LIGHT initiale de 25 TEST.

Chaque essai utilise 10 000 unités sans valeur, quatre ou sept validateurs
et douze accès concurrents. Les seize interruptions et la reprise sur une
machine ne prouvent ni la garde indépendante ni le règlement public.


## Desktop recovery / Reprise sur ordinateur

After a private Windows file is published, the path and open handle can
report different change times. Keep both timestamps stable independently.
Compare the volume, file ID, mode, owner, links, size, modification time,
birth time and attributes across both views. Recheck the private access
list on each open. A change during a read still holds the payment.

The clean-install workflow runs `check_desktop.py` on Windows x64 and
both Mac architectures. It checks the installed TEST wheel, drops one
synthetic response and reopens the same folder in another process.
No request reaches a gateway. The ordinary desktop archives are separate.

Après la publication du fichier privé sous Windows, le chemin et le fichier
ouvert peuvent indiquer deux horodatages différents. Le portefeuille suit
les deux valeurs séparément et compare les autres attributs. Tout changement
pendant la lecture bloque l’envoi. Le contrôle du paquet TEST utilise une
réponse perdue simulée et ne communique avec aucune passerelle.

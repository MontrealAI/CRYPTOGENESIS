# Guest return check · Vérification du retour de la VM

**Private TEST only.** This optional reader checks five local observations against the final certified history. It never starts a service, signs, writes a file, accesses the network, reads a wallet or opens a signing journal. The operator retains the reports separately. No observation authorizes a spend, software release or public access.

**TEST privé uniquement.** Cet outil compare cinq observations locales à l’historique certifié. Il ne démarre aucun service, ne signe rien et ne consulte ni portefeuille ni journal de signature. Gardez les relevés privés. Ils ne rendent aucun solde disponible et n’autorisent aucune ouverture publique.

## Check the reader first · Vérifier l’outil

Use the [private guest guide](../GUEST.md). After independent review of the exact source and published Debian TEST kit, run this offline check in the source checkout from this folder. KIT is the extracted private kit path on the separate Debian build machine. The existing h11 beacon archive supplies three payments by one wallet. Machine events and dates are synthetic. No signer is reconstructed.

Depuis ce dossier sur la machine de préparation Debian, vérifiez les sources et l’archive TEST avant le contrôle. Le test utilise trois paiements certifiés de l’archive h11 et simule les événements système. Il ne réactive aucune chaîne.

~~~bash
/usr/bin/python3 -I -B check_guest.py "$KIT"
~~~

Transfer only guest.py and the existing ../../../overlap/audit.py to an empty private directory on the guest. Keep them outside the signing tree and the staged relay. From that directory in the guest console, verify both digests against the reviewed source, then install the readers in a **new** root-owned directory. Stop if already present.

Transférez uniquement les deux scripts indiqués dans un répertoire vide de la VM. Vérifiez les empreintes auprès de la source approuvée. Arrêtez si la destination existe. Ne modifiez pas le relais ni les services installés.

~~~bash
set -eu
umask 077
echo '134c359027b6f60f665d483f2a0bc2cc383abe1dac3127a23c9c36b4c8a85106  guest.py
d1a9b32a22a1f962f564a5992115b912b5c1addb0fc6af6c9e8aa69b6cba2804  audit.py' | sha256sum -c -
sudo mkdir -m 0755 /opt/join-observe
sudo install -o root -g root -m 0644 guest.py audit.py /opt/join-observe/
(cd /opt/join-observe && sha256sum guest.py audit.py)
mkdir -m 0700 "$HOME/return-records"
~~~

## Five checkpoints · Cinq observations

Use the independently recorded original room digest and transaction ID of the last payment before shutdown. In a private console on each boot, load these Bash commands. Store each printed checksum outside the VM. Recompare those checksums before accepting the result. Commands refuse overwriting previous reports.

À chaque démarrage, entrez les empreintes conservées indépendamment pour la salle et le dernier paiement avant l’arrêt. Gardez chaque somme de contrôle hors de la VM. Comparez-les avant de retenir le résultat. Ne publiez jamais les relevés bruts.

~~~bash
umask 077
set -o noclobber
cd "$HOME/return-records"
read -rp 'Room / Salle > ' ROOM
read -rp 'Original payment ID / ID du paiement initial > ' TX
guest_read() {
  sudo runuser -u join-room -- /usr/bin/python3 -I -B /opt/join-observe/guest.py "$ROOM" "$@"
}
guest_note() {
  local report
  report=$(guest_read observe "$1") || return 1
  printf '%s\n' "$report" > "$1.json" && sha256sum "$1.json"
}
~~~

Do each row at the indicated moment. Stop on any error. No other transactions during this sequence. Begin with at least two unused block slots. The original wallet must have enough TEST to pay twice including fees. Example after three grants and three payments, choose the wallet paying 5 last, with 86 TEST remaining. Pay 7 plus 9 twice to reach 70 and then 54. These are illustrative amounts.

Effectuez chaque étape au moment indiqué, sans autre transaction. Prévoyez deux blocs libres. Après trois attributions et trois paiements, le dernier portefeuille qui a envoyé 5 dispose par exemple de 86 TEST. Deux envois de 7 avec 9 de frais chacun donnent 70 puis 54. Arrêtez en cas d’erreur.

| Command | Moment |
| --- | --- |
| `guest_note before` | After the original payment, before the guide’s controlled reboot. Après le paiement initial, avant le redémarrage contrôlé. |
| `guest_note boot` | After automatic startup, before any new payment. Après le démarrage automatique, avant tout nouveau paiement. |
| `guest_note restored-payment` | Restore in a clean browser, verify the old receipt and current balance, then pay bob once. Restaurez le portefeuille, vérifiez le reçu et le solde actuel, puis payez bob une fois. |
| `guest_note next-day` | Following Montréal day, before spending again. Le lendemain à Montréal, avant le paiement. |
| `guest_note return-payment` | Verify the receipt and current balance again and pay bob once from that same wallet. Vérifiez de nouveau le reçu et le solde actuel puis payez bob avec ce même portefeuille. |

~~~bash
sha256sum before.json boot.json restored-payment.json next-day.json return-payment.json
cat before.json boot.json restored-payment.json next-day.json return-payment.json | guest_read compare "$TX"
~~~

Compare the three resulting CIDs and transaction IDs with the wallet receipts. The reader uses the installed native verifier on every prefix. It checks the guest boot ID and both service invocation IDs for change on reboot and continuity thereafter. It reports elapsed boot-clock seconds between the restored payment and next-day observation. Following calendar day does not imply 24 hours. It checks historical settlement only. Local measurements depend on the operator, clock and OS. Independently witness automatic boot, the unattended interval, exclusive custody, disk encryption, client restoration and current readiness. A rebooted snapshot or a fabricated observation can mislead a local check. Never retry an uncertain payment under a new ID.

Comparez les trois CID et identifiants aux reçus du portefeuille. La vérification native confirme l’historique. Les relevés contrôlent le changement de démarrage et la continuité des services le lendemain, sans imposer 24 heures. Ils dépendent de l’horloge, du système et de l’opérateur. Il faut observer séparément le démarrage automatique, le fonctionnement sans intervention, la garde exclusive, le chiffrement, la restauration du portefeuille et la disponibilité réelle. En cas de doute, recherchez l’identifiant initial sans créer de nouveau paiement.

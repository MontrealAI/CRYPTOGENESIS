# Help preserve the TEST verifier · Conserver le vérificateur TEST

**Private, unsigned operator review.** No public serving, validator role,
network join, discovery, active quota or permission to run a listener.
The data includes the original historical grant. Do not publish it.
This exercise carries a reader through loss of its original package.
It makes no claim of physical independence, Safari operation or live funds.

## Start here

Use a private Linux x86-64 review directory as an unprivileged user.
The historical #249 input is required only for export. Transfer the 21
raw blocks or the private ZIP to a replacement operator only with permission.
Use the separately reviewed source and compare the release pins through
an independent trusted channel before running it. A CID authenticates bytes
relative to the expected digest. Publisher identity still needs the authorized
release process. The app is unsigned.

From this bridge directory use Python 3.12, aiohttp 3.14.5, Playwright 1.62,
and the pinned Chromium from #233 for the optional browser check. The existing
retention package lock supplies Helia 7.2.1, multiformats 14.0.8, blockstore-fs
4.0.1 and datastore-fs 12.0.1. Use its reviewed dependencies with Node 24.
No cloud resources required. Use one operator process per dedicated store,
on private storage with a hard disk quota. Do not point it at live data.

```sh
set -eu
umask 077
engine=../../mesh/passage/retention/preserve-reader.mjs
python -IB preserve_reader.py "$PRIVATE_HTML" "$WORK/transfer"
node "$engine" keep "$WORK/mirror" "$WORK/transfer"
python -IB pack_preserved.py "$WORK/transfer" "$WORK/private.zip"
```

Stop the exporter and remove its source from the recovery host. The
following commands use a new process and the persisted Helia store only.
Choose a new destination each time. A failed recovery never writes its
index before all 20 child blocks have been verified.

```sh
node "$engine" recover "$WORK/mirror" "$WORK/recovered"
python -IB trial_preserved.py "$WORK/recovered" "$CHROMIUM"
```

The browser regression uses in-process interception, no real host or
connection. For the reviewed #252 host interface use PreservedReader with
the recovered directory, existing state and same approved authority.
Keep the external trial database separate from the content. The content
contains no authority to arm or restart a budget. Preserve the original
deadline, 36 reads / 36 MiB and separate 128 MiB app cap. No new URLs.
Never serve the store directly. See WIFI-REVIEW.md for the approval boundary.

## Recovery and limits

The raw JSON index explicitly enumerates 11 application chunks and nine
historical raw proofs. Pin every block individually. An ordinary recursive
IPFS pin of the raw index will not follow these references. Native verification
still runs in the browser worker. The offline store has no provider discovery,
advertising or gateway fallback. Only the fixed reviewed inventory is accepted.
Recovering from a transfer ZIP requires exactly the 21 blocks in its blocks
directory after independent digest comparison. Never execute transferred code
as an installation step.

An interrupted keep can be repeated with a complete verified source. Existing
pins are checked before reuse. If a stored block fails verification, quarantine
that copy and rebuild a separate store from a verified replica. Do not delete
the original until the replacement is verified. To remove this test, stop
the review process and remove only its dedicated disposable working directory.
Do not remove the operational meter or any chain data.

| Measurement | Result on the Linux review host |
| --- | --- |
| Raw content | 11,334,052 bytes |
| Deterministic ZIP | 11,338,442 bytes |
| Initial / repeat imports | 21 / 0 new pins |
| Import interrupted by damaged proof | 14 retained, 7 added on resume |
| Verification after restart | EN and FR Chromium, one machine |
| Physical replacement and ARM64 | Pending |

The raw content size excludes filesystem metadata, the executable environment,
temporary files and backups. It is not a minimum disk or RAM specification.

Root CID · `bafkreielvyr2gi6hqhlrfkrokhxkkfbkbih4v4fkybz7zzci4izlpgrzri`

ZIP SHA-256 · `8a0c04ce239d7e96c66ed1b90e043dfad27a233819ca3871581dc1c070253583`

## Commencer ici

Essai privé non signé sur Linux. Le fichier ZIP est réservé aux opérateurs
autorisés. Ne pas le publier. Comparer les empreintes par un canal indépendant.
La commande **keep** conserve les 21 blocs dans Helia. Elle peut reprendre
une importation interrompue. La commande **recover** vérifie la copie locale
et reconstruit les fichiers dans un nouveau dossier, sans accès au fournisseur
initial. Le téléphone ne doit rien installer ni télécharger manuellement.
Le test Chromium ne confirme pas le fonctionnement de Safari sur un iPhone.
Conserver les compteurs et l’échéance hors de l’archive. Aucune mise en ligne
ni activation de service sans autorisation distincte.

# SOVEREIGN Ω NODE ∞ · station1 + pages1

**Private, unsigned TEST reader · Lecteur TEST privé non signé**

No production approval, validator role, wallet custody, community URL or current-balance claim. The package contains the exact approved-for-testing station1 ZIP, plus an optional historical storage extension. Only archived copies have been exercised. The original observer has its original limits.

Aucune ouverture publique. Aucun rôle de validation. Les données sont des preuves TEST sans valeur monétaire. L’archive station1 reste intacte. L’extension pages1 est distincte et facultative. Un reçu ancien ne prouve pas le solde actuel.

## Verify and install · Vérifier et installer

Use a dedicated unprivileged Debian 13 amd64 account. Confirm the outer digest independently before extraction. A checksum is insufficient to authenticate an unknown publisher. Keep signer disks and wallets separate. Check station1 inventory.json for the exact versions and segments/README.md for the extension. Use the following commands from the verified outer directory. DEST must be an absolute new directory for first installation. The installer enables no services.

Sous Debian 13 amd64, utiliser un compte dédié sans privilèges. Avant extraction, comparer l’empreinte du téléchargement avec la référence indépendante. Ne jamais placer les journaux de signature ou les sauvegardes de portefeuille sur ce compte. Définir DEST comme nouveau dossier absolu lors de la première installation. Aucune activation automatique.

~~~sh
set -eu
umask 077
sha256sum -c SHA256SUMS --quiet
pin=eec6027551ea68394626b349924be85366d86da32ec4ac0743255648a440163d
printf '%s  %s\n' "$pin" station1.zip | sha256sum -c -
: "${DEST:?Private absolute installation path}"
work=$(mktemp -d)
python -I -B -m zipfile -e station1.zip "$work"
python -B "$work/install.py" "$PWD/station1.zip" "$pin" "$DEST"
STATION="$DEST/current"
sh segments/run.sh "$STATION" recovery-check
~~~

## Use and recover · Utilisation et reprise

Read the installed START-HERE.md before selecting observer, mirror, backup, receipt verification or restore. For an optional local historical viewer consult START.md. Use segments/README.md for bounded page import, external retention floors, cold revalidation, receipt lookup and the private HTTPS recovery candidate. Never restore authority from a proof copy. No documented test here qualifies a public network or a long-history host outage.

Lire START-HERE.md dans le dossier installé pour choisir le rôle, conserver une copie et vérifier la reprise. START.md décrit le lecteur historique local. Le guide segments/README.md explique la conservation par pages et la récupération par identifiant. Conserver la dernière racine vérifiée sur un support indépendant. En cas de doute, arrêter la synchronisation et préserver les données. Une copie des preuves ne permet jamais de signer.

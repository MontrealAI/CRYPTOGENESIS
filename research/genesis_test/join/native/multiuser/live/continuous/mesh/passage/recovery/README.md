# Recover a signer-free NODE from retained IPFS proofs
# Rétablir un NODE sans clé de validation à partir des preuves IPFS

**Private TEST · Optional recovery only.** A replacement operator can independently verify a historical chain after losing the publisher, browser, portal, follower and live IPFS service. This separate utility reads a stopped [Helia archive](../retention/README.md) through a private pipe. It starts no listener. It is outside the [linked1 payment profile](../../../commission/distribution/LINKED.md) and the original Beacon ZIP. It cannot recover an account secret or authorize a payment.

**Essai privé sans valeur monétaire.** Cet outil facultatif reconstruit un historique vérifié à partir d’une copie locale de l’archive IPFS. Il ne démarre aucun service réseau. Le portefeuille, les clés, la garde des validateurs et les paiements restent distincts. Un reçu vérifié décrit une opération historique. Il ne prouve aucun solde actuel.

## Before recovery / Avant la reprise

1. Authenticate this utility, [Beacon](../../beacon/START-HERE.md), the [archive code and dependencies](../retention/README.md), the native pins and a certified target independently. Use the most recent independently accepted target for recovery. A stale but valid reference only proves its own prefix. Never use a signer directory.
2. Preserve the original backup offline. Make a separate working copy of the stopped archive including its SQLite index, IPFS blockstore and pins. The copy must be writable by the private reader and mode 0700. Use a different, new, empty destination. Budget space for both copies, temporary index files, filesystem overhead and the native reader reserve.
3. With the authenticated Node 24.24.0 and Python 3.12 environments, run from this directory. BEACON is the verified extracted Beacon folder. BEACON_HOME contains station1 and stream2. ARCHIVE_BYTES and NODE_BYTES are separately authorized payload limits. TX is a known transaction ID or receipt CID. Supply absolute paths. Omit the last option if checking history alone.

Vérifier séparément les logiciels, les références de la chaîne et la cible certifiée la plus récente. Garder la sauvegarde d’origine hors ligne. Utiliser une copie de travail privée complète de l’archive arrêtée et un répertoire de destination vide, distinct de toute installation. Prévoir l’espace des deux copies, des index et de la réserve. Utiliser des chemins absolus et des plafonds distincts. TX désigne un identifiant de transaction ou un CID de reçu.

~~~sh
set -eu
umask 077
base="$BEACON_HOME/station1"
mesh="$base/research/genesis_test/join/native/multiuser/live/continuous/mesh"
export PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1 BEACON_MESH="$mesh"
export PYTHONPATH="$BEACON:$BEACON_HOME/stream2:$mesh:$mesh/..:$mesh/../..:$mesh/../../..:$mesh/../../../../web:$base"
mkdir -m 700 "$DEST"
python -P -B restore.py "$COPY" "$ARCHIVE_BYTES" "$TARGET" "$TARGET_SHA256" \
  "$PINS" "$PIN" "$DEST" "$NODE_BYTES" --receipt "$TX"
~~~

The independent target selects the exact prefix, even if the archive is newer. Only committed public objects are requested, one CID at a time. The original NODE rechecks the native trust, quorum, execution, previous links and settlements. An interrupted attempt can reuse complete content-addressed files in the same private directory with the same inputs. Repeat only the Python command. Preserve any unexpected files and use a new empty destination after damage. A completed store is never overwritten. If the history verified but the receipt was absent, the marker may already exist. Check the requested reference independently.

Après une interruption, relancer uniquement la commande Python avec les mêmes références. Les objets complets seront vérifiés de nouveau. En cas de dommage, préserver la copie et utiliser un répertoire neuf. L’outil refuse de remplacer une installation terminée. Vérifier le reçu et la cible séparément.

Disconnect the backup copy. Verify again using the installed reader alone. Garder l’archive déconnectée et vérifier la cible et le reçu sur le nouveau NODE.

~~~sh
sh "$BEACON/run.sh" "$DEST" "$PINS" "$PIN" --quota "$NODE_BYTES" \
  --floor "$TARGET" "$TARGET_SHA256" --receipt "$TX"
~~~

## Evidence / Résultats

With the same environment use [registry19.tar.xz](../../../../../inherit/evidence/registry19.tar.xz) for REGISTRY and the separate synthetic [history.json.xz and adjacent result.json](https://github.com/MontrealAI/CRYPTOGENESIS/tree/f8aae9d02ef69515a6547262d474faeb629f0615/research/genesis_test/join/native/multiuser/live/continuous/mesh/legacy/browser/evidence) for LEGACY. The checker uses temporary copies. It verifies both targets against the [prior evidence](../../beacon/evidence/succession.json). These are two independent, closed TEST histories.

~~~sh
python -P -B check.py ../../../commission/continuity ../../beacon/evidence/succession.json \
  "$REGISTRY" "$LEGACY"
~~~

[Results](evidence/offline.json) include wrong-digest refusal, interruption at the byte allowance, successful resumption, refusal to overwrite a completed installation, and verification after removing the backup. The separate registry audit checks two validator changes, Compute and Commerce admission, escrow through heights 7–12 and one settlement at 13. A restricted reader stops at 17 before the unsupported change. The synthetic programme recovers one 100 TEST award, owner policy, a later debit and the historical balance. No new claims, network transfer, independent physical device, live route or current balance were tested.

Les deux historiques demeurent distincts. Les preuves confirment le maintien de l’entiercement, le règlement unique, les changements de validateurs et le refus d’une règle inconnue. La reconnaissance synthétique comporte une seule attribution. Aucun registre confidentiel, paiement en direct, appareil physique indépendant ou chemin de relève réseau n’a été utilisé.

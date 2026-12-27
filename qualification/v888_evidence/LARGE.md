# v8.8.8 · Offline large archive rehearsal

**Scope** — disposable TEST only. This supplements the field review. It creates no authorized field runtime. Keep the original archive, witness evidence, Genesis and custody untouched. Never deploy this copy or put it on a signer's import path.

The retained witness audit and the subsequent state observer both use cryptogenesis.archive. The disposable build changes only the three aggregate byte checks in archive.py (writer, footer, reader) from 64 to 128 MiB. Source and output are pinned. Ordinary builds stay at 64 MiB. This is a bounded regression for the observed failure. It does not establish sustained capacity over 72 hours. Histories above 128 MiB or 10,000 blocks still require further engineering. Never truncate an archive to fit.

Use a clean Linux checkout at the reviewed commit with LF line endings, Python 3.12, OpenSSL 3.5 and libsodium. Authenticate the entire checkout first. The archive pins alone cannot authenticate the other modules. On a disposable host with the approved OpenSSL EVP backend configured, run from the repository root. Use a fresh temporary directory outside the checkout. The only inputs to the simulation are locally generated fixtures.

```sh
set -eu
work=$(mktemp -d)
ev="$PWD/qualification/v888_evidence"
python3 -ISB "$ev/large_replay.py" "$PWD" "$work/offline"
PYTHONPATH="$PWD" python3 -B "$ev/archive_limits.py" 64
PYTHONPATH="$work/offline" python3 -B "$ev/archive_limits.py" 128
PYTHONPATH="$work/offline" python3 -B "$ev/rehearse_large.py"
```

The framing tests use a counter in place of a ledger. They check the exact boundary, one excess byte, line and block limits, a missing footer and a mismatched footer. The separate long test uses the native ledger with a disposable two-account research Genesis, four validators, a three-signature quorum, and two successive groups of three witnesses. Two members of each group approve the transition. The clock is synthetic. The test checks the retained origin, both checkpoints, every replay height, final tip and exact balances. It does not use the constitutional allocation profile or claim to qualify a real witness rotation. The new review build needs its own authenticated release and field evidence before any operational use.

## Essai hors ligne uniquement

Utiliser une copie Linux authentifiée et jetable. Le programme produit un répertoire distinct. Seules les trois limites cumulatives de l’archive passent de 64 à 128 Mio dans cette copie. Le logiciel d’origine conserve sa limite. Aucun historique ne doit être tronqué. Ne jamais déployer cette copie ni la charger sur un poste de signature.

Les contrôles de format utilisent un compteur. L’essai distinct de 620 blocs utilise le registre natif, quatre validateurs, deux groupes successifs de trois témoins et une horloge simulée. Il vérifie les soldes, la reprise depuis l’engagement initial et l’approbation des deux groupes. Cette Genèse expérimentale à deux comptes ne représente pas la répartition constitutionnelle. L’essai ne valide ni la garde réelle ni les 72 heures de fonctionnement autonome.

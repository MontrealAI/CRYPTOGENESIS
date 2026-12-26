# Transfer receipts across witness changes · Reçus et relève des témoins

## Scope

This separate Linux exercise measures full recovery from authenticated history.
It does not change the installed writer or reader. The ordinary reader stopped
after 609 blocks on the original #356 archive. Keep that result. Never truncate
history or silently select the offline reader for an installed node.

The new workload uses five balances in the proposed proportions, nine decimal
places, 10^18 TEST atoms, four local validator identities, a rotating three-vote
certificate and a fixed fee of nine atoms per transfer. These accounts have
ordinary spending policies. No constitutional reserve authority is exercised.
Each block has one native signed transfer. An original signed founder payment
of 7,000,000,001 atoms is held outside the ledger until the last block. Before
inclusion it is a pending instruction with no reserved balance. Every height
is verified by the ledger and compared to an independent integer calculation.

Each snapshot ends with its own completion record. The fixture constructor
signs checkpoints from the in-memory ledger and assembles native test records
directly. Two witnesses on each side approve each policy handover. The reader
audits the retained chain using native history_renewal.audit and the same
externally specified archive pin, then does a second complete ledger replay
for the independent fee, balance and nonce checks. A prefix check covers every
earlier receipt. Each index line contains the height, native block ID, state
root and SHA-256 of the canonical signed envelope. Retain the actual blocks
and witness records. The derived index cannot restore a wallet by itself.

## Reproduce · Reproduction

Use a reviewed, clean checkout and a trusted Linux Python 3.12 / OpenSSL 3.5
EVP + libsodium installation. Confirm the library path on your own image.
Only use disposable identities in this exercise. Provide adequate storage
for three snapshots, the growing file and three separate readers.

Utiliser un dépôt propre et vérifié, sans données réelles. Vérifier le chemin
de la bibliothèque et les dépendances. Les clés temporaires ne quittent pas
le générateur. Les trois instantanés appartiennent à une seule chaîne.

```sh
set -eu
umask 077
ev="$PWD/qualification/v888_evidence"
work=$(mktemp -d)
export CRYPTOGENESIS_BUNDLED_LIBCRYPTO=/usr/lib/x86_64-linux-gnu/libcrypto.so.3
PYTHONPATH="$PWD" python3 -PSB "$ev/grow_fixture.py" "$work/series" > "$work/generated.jsonl"
set --
for h in 64 512 1280
do
  d="$work/series/$h"
  m="$d/fixture.json"
  pin=$(sha256sum "$m" | cut -d' ' -f1)
  digest=$(python3 -ISB -c 'import json,sys;print(json.load(open(sys.argv[1]))["sha256"])' "$m")
  size=$(wc -c < "$d/history.jsonl")
  python3 -ISB "$ev/pinned_replay.py" "$PWD" "$work/build-$h" "$digest" "$size" "$h"
  PYTHONPATH="$work/build-$h" python3 -PSB "$ev/receipt_stream.py" "$d" "$m" "$pin" \
    "$work/$h.jsonl" "$@" > "$work/audit-$h.json"
  set -- "$h" "$(sha256sum "$work/$h.jsonl" | cut -d' ' -f1)"
done
python3 -ISB "$ev/check_growth.py" "$work"
(cd "$ev" && python3 -B -m unittest -v test_receipt_stream test_check_growth)
```

New identities change all signatures. To reproduce the exact indexes, use
the original saved snapshots in place of the generator. Confirm the manifest,
origin, trust file, approved dimensions and digest against the independent
record before running. A pin derived from a local fixture as above only tests
repeatability. The final check requires all 1,280 transfers, all 11,520 fee
atoms and a single matching deferred envelope at 1,280. Earlier receipts must
remain identical across both policy changes.

The final checker hashes each index as it reads it. At heights 64 and 512 it
compares the actual prefix bytes with the preceding index digest. It checks
each final block ID and state root against the audit report and rejects
repeated envelope IDs. This separate check keeps one 32-byte digest per
distinct envelope plus set overhead. It uses the existing audit reports and
indexes, so it needs no new keys or payments.

Le contrôle final recalcule l’empreinte de chaque index pendant sa lecture.
Aux hauteurs 64 et 512, il compare l’empreinte des octets déjà lus à celle de
l’index précédent. Il vérifie le dernier identifiant de bloc et la racine
d’état de chaque instantané dans le rapport d’audit et rejette tout doublon.
Il conserve une empreinte de 32 octets par enveloppe distincte, en plus de
la mémoire utilisée par l’ensemble. Les rapports et index existants suffisent.

Peak RSS includes the Python interpreter, ledger, witness records and current
block. Index construction keeps one digest and balances/nonces per account.
No receipts accumulate in RAM. Time is linear in replayed transfers for this
fixed-size account workload. Storage grows with history. Native per-record
and witness retention limits still apply. This does not establish a bound for
arbitrary state, throughput on a network, independent custody or wall time.

## Recovery · Reprise

Use a private, read-only input and a private output directory on a local
filesystem with hard links and directory sync. Wait for successful exit and
check the result digest. A stopped process may leave a hidden staging file.
A directory sync error can leave a complete visible file of uncertain
durability. Quarantine an uncertain result, preserve the original and replay
to a new name. The publication step refuses to overwrite a winning writer.

Chaque bloc contient un véritable transfert signé avec des clés d’essai.
Le dernier inclut une instruction préparée avant le premier bloc, sans
réservation préalable. Les soldes suivent les proportions proposées, sans
les pouvoirs constitutionnels. Le contrôle vérifie 1 280 transferts uniques,
11 520 atomes de frais et la conservation des reçus malgré deux relèves.
Les mesures à 64 et à 512 blocs portent sur des préfixes du même historique.

Pour reproduire exactement les empreintes, reprendre les fichiers conservés.
Une nouvelle génération change les clés et les signatures. Les empreintes
calculées dans le laboratoire servent uniquement à cet essai. Une opération
réelle exigerait des références indépendantes. Conserver les blocs complets,
les preuves et l’origine approuvée. L’index seul ne suffit pas.

En cas d’interruption, isoler le résultat incomplet ou incertain, même s’il
est visible après une erreur de synchronisation. Rejouer dans un nouveau
fichier privé. Ne jamais écraser le précédent. La mémoire dépend de l’état
actif et des preuves retenues. Aucune disponibilité publique, garde indépendante
ou autorisation de lancement ne découle de cet essai.

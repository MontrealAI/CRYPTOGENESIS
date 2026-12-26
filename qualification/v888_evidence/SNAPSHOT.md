# v8.8.8 • Offline verification of one reviewed snapshot

This supplements #356. Use a clean Linux source checkout, Python 3.12, OpenSSL 3.5 and libsodium. Authenticate the full source, runtime and policy externally. Work in an isolated disposable environment without private keys. No changes to installed software, ordinary reader, archive writer, Genesis or signing authority.

The builder takes the approved SHA-256, exact byte count and final height from the reviewer. The snapshot cannot choose these values. The offline reader enforces the size on opening, hashes the records as consumed, and checks all three values before returning. It retains native ledger commits, checkpoint and observer checks, the original record limit and the footer. Discard any intermediate observations on failure. Use a read-only input and no side-effecting observers. The trust store still limits evidence to 512 records and 32 MiB. Time, space, ledger growth and denial-of-service risks require a separate offline resource budget before approving dimensions. This is not an unbounded service.

## Reproduce the laboratory run

From the repository root, set FIXTURE to the absolute directory of the extracted SOVEREIGN-356-Replay.tar.gz. Use a trusted EVP backend configured as in #356. The fixture origin is for regression only. It cannot serve as an independently established operational pin.

```sh
set -eu
ev="$PWD/qualification/v888_evidence"
work=$(mktemp -d)
(cd "$FIXTURE" && sha256sum -c SHA256SUMS)
cp -R "$FIXTURE/retained" "$work/retained"
chmod 700 "$work/retained" "$work/retained/evidence"
chmod 600 "$work/retained/trust.json" "$work/retained/evidence/"*.json
python3 -B "$ev/snapshot_limits.py"
python3 -ISB "$ev/pinned_replay.py" "$PWD" "$work/original" cec057fe689a88b39457cd37b9d79d2adf07d8fb314ff728caecf32d92d76352 68249345 620
python3 -ISB "$ev/replay_padding.py" "$FIXTURE/history.jsonl" "$work/padded.jsonl"
python3 -ISB "$ev/pinned_replay.py" "$PWD" "$work/padded" 7faae7d8fda4fdbe46ddb1f7fa8c918633696dba592581158db40ea1ff9e1d1f 149513985 620
cd "$work"
PYTHONPATH="$work/original" python3 -PB -m cryptogenesis.history_renewal audit "$FIXTURE/history.jsonl" --state retained --initial-policy-digest "$(cat "$FIXTURE/origin.txt")" > first.json
PYTHONPATH="$work/padded" python3 -PB -m cryptogenesis.history_renewal audit padded.jsonl --state retained --initial-policy-digest "$(cat "$FIXTURE/origin.txt")" > second.json
cmp first.json second.json
```

Native runs use the same two-account disposable research history, two checkpoints and one bilateral handover. The second file adds 131072 spaces to each block line. This tests byte volume only. The separate 10001-record framing exercise uses a counter, without native transactions. Neither qualifies the constitutional allocation, high transaction count, physical custody, performance, live settlement or 72-hour continuity. No decision to activate follows.

## Vérification hors ligne

Utiliser une copie authentifiée et isolée, sans clés privées. L’empreinte SHA-256, la taille exacte et la hauteur finale doivent être approuvées indépendamment. Le lecteur contrôle ces valeurs pendant la vérification. Rejeter toute observation intermédiaire en cas d’échec. Les limites du registre des témoins restent en vigueur.

Les deux essais natifs vérifient les mêmes 620 blocs, deux attestations et une relève bilatérale. Le second ajoute des espaces au fichier pour mesurer la prise en charge du volume. Le test distinct de 10 001 enregistrements utilise un compteur. Aucun essai ne démontre le débit, la garde réelle, la continuité pendant 72 heures ou l’autorisation de lancement.

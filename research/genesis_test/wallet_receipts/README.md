# Reconcile an original native payment · Rapprocher le paiement initial

Use this offline reader after an uncertain TEST response or a machine change. It cannot submit, release a reservation, authorize a network or declare a constitutional case accepted. Keep the original journal and transaction ID. Unknown, absent, stale and conflicting results all require HOLD. Preserve conflicting records for confidential review. Never retry the unresolved LIGHT request.

## Inputs

Use a clean authenticated installation and a private, read-only copy of public TEST evidence. No wallet, decryption password, private keys or gateway credentials are inputs. Obtain the review commitment separately from the history provider. Check its authority, release provenance, time source, TEST identity and original user approval before relying on any output. Do not take a new pin from the mirror being checked.

The evidence directory has genesis.json, witness-policy.json, checkpoint.json and the native seals/ store starting at height 1. The separately reviewed JSON has these exact fields.

| Field | Value |
| --- | --- |
| chain_id | Native chain commitment |
| genesis | SHA-256 of canonical Genesis JSON |
| policy | Native witness policy digest |
| height, tip, root | Ending height, native block ID and native state commitment from the independently retained head |
| payment | Object with id, height, block_id, sender, recipient, amount, fee and nonce. Bind the original transaction ID and terms to the first certified inclusion. |

Use native integers in the input. The external pin is lowercase SHA-256 of the canonical review JSON without a trailing newline. The report formats balances in decimal strings. In a private working directory run the installed Python interpreter with the absolute path to this script.

```sh
python -IB "$READER/reconcile.py" "$PUBLIC_HISTORY" "$REVIEW" "$INDEPENDENT_PIN"
```

The default path requires a current authenticated checkpoint at the exact terminal head, with freshness checked again after replay. The explicit --historical mode only checks a historical checkpoint at its original issuance time and the approved native prefix through the retained terminal head. It makes no assertion about current witness coverage. Neither mode proves exclusivity of key custody, absence of a competing fork, service availability, authority to migrate or uniqueness of user intent under different transaction IDs.

The reader checks a plain native transfer in a transfer-only inclusion block. Concurrent transfers in the block are accounted for together. The sender, recipient and collector must differ. Other fee schemes, mixed inclusion blocks and contracts require their own reconciliation. A transfer receipt cannot establish execution success, a refund, ownership of an underlying right or authority to spend again. Compare the same transaction, original block and pre-payment policy across independently authenticated snapshots. Reconcile later policy changes against separately accepted records.

Exercise the checker from the repository root in the native TEST environment. The local test creates one temporary in-process chain using the existing wallet fixture.

```sh
python -B -m unittest discover -s research/genesis_test/wallet_receipts -v
```

## Français

Utilisez une copie privée des seules preuves publiques et une installation authentifiée. Vérifiez séparément la provenance du logiciel, le réseau TEST, la politique des témoins, les conditions autorisées et l’empreinte du dossier. Ne communiquez aucune clé ni phrase secrète. Conservez le journal et la référence initiale. En cas de doute, de conflit ou d’absence de preuve, suspendez l’action et préservez toutes les observations. Ne renvoyez jamais la demande LIGHT en attente.

La commande normale exige un point de contrôle actuel et authentifié au bloc final. L’option --historical vérifie une archive à la date d’émission du point de contrôle, sans présumer de sa validité actuelle. Ce lecteur rapproche un transfert simple, les soldes, les frais et les numéros de séquence. Les contrats, le parrainage et les blocs mixtes nécessitent une analyse distincte. Comparez le reçu original et le bloc d’inclusion après la reprise. Aucune commande ne signe une opération, ne l’envoie ou n’autorise l’ouverture du réseau.

## Installed RC9 qualification

The confirmed source is #404 at 0ddc6f149bf4e9195f023b5cb27f1b783ee6ba2a, tree 35a739df9a33cd1110eb633eab818b2487ab6a0e. The separately named TEST wheel has SHA-256 4e011b1d3fb3ac2762f7893d18d838850de55a5e2c8958ac8ed3c884b1d61ea5. These tools do not change that artifact. Require a clean isolated Linux x86-64 lab with Python 3.12.16, OpenSSL 3.5 and libsodium. Set READER to the absolute directory containing these checks. Set SOURCE to the separately authenticated RC9 checkout, WHEEL to its absolute TEST wheel path and PY to a fresh venv interpreter with that wheel installed. Run outside Git.

```sh
set -eu
umask 077
echo "4e011b1d3fb3ac2762f7893d18d838850de55a5e2c8958ac8ed3c884b1d61ea5  $WHEEL" | sha256sum -c -
"$PY" -IB "$SOURCE/research/genesis_test/rc5_outbox_review/check_desktop.py" "$WHEEL"
"$PY" -IB "$READER/local_check.py"
```

The second command creates two temporary private stores and exercises the installed loopback API. No external network or preexisting credential is used. This is a same-host recovery check.

The ordinary desktop test expected a Retry button and a queued resubmission. RC9 only checks the receipt. In a separate disposable checkout of the above RC9 revision, use the following test adaptation. Only the harness is patched. It also waits for the Playwright interceptor to receive the request before testing the delayed response. Use an environment with Playwright 1.62.0. Set CHROMIUM to the absolute executable and OUTPUT to a new private directory path.

```sh
test "$(git rev-parse HEAD)" = 0ddc6f149bf4e9195f023b5cb27f1b783ee6ba2a
test -z "$(git status --porcelain)"
git apply "$READER/journey.patch"
echo '1399c7fd4765b9f85a994d8f2fa57e3da96762eb277e18ff0ae557c1b34b6531  qualification/wallet_journey.py' | sha256sum -c -
python -B -m qualification.wallet_journey --wallet-launcher "$(dirname "$PY")/sovereign-wallet" --chromium "$CHROMIUM" --output "$OUTPUT"
```

### Returning programmatic participant

Use a second fresh disposable venv. First run the wheel check above. Install the reviewed dependencies from sovereign_compute/prague-requirements.txt in that venv and use Node 24 with the locked qualification/prague/developer dependencies. The wheel omits three scenario files required for the source qualification tool. The lab helper checks their source hashes, refuses replacement and adds only these files to the lab. Discard incomplete labs. Do not use this helper on an operational installation.

Use only the original #401 participants directory from [the retained evidence](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-8138538603) with the independently confirmed fingerprint below. The local lost-response test replays one disposable packet into its own loopback admission queue. It exercises the installed read-only receipt guard without a second dispatch, checks that the original plan is unique and verifies execution after the local gateway changes.

```sh
export NODE_PATH="$SOURCE/qualification/prague/developer/node_modules"
"$PY" -IB "$READER/stage_lab.py" "$SOURCE/qualification/prague"
PIN=b4dabd911b8b65214d24000bba0ebb1d37c19a2a40806cb58ae2e7fc17067c8b
"$PY" -IB -m qualification.prague.participants.verify "$PARTICIPANTS" "$PIN"
"$PY" -IB "$READER/agent_return.py" "$PARTICIPANTS" "$PIN"
```

**FR** · Les essais supplémentaires utilisent des environnements temporaires distincts. Le correctif vise seulement le parcours automatisé. Il exige que le paiement demeure en attente jusqu’à sa vérification, sans nouvel envoi. Le laboratoire de programmation ajoute trois fichiers contrôlés au vérificateur isolé. Il accepte uniquement le jeu de données temporaire indiqué pour l’essai de retour. Ne modifiez aucune installation active.

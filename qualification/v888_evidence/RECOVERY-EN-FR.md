# SOVEREIGN Ω v8.8.8 · TEST recovery / Reprise TEST

**HOLD · Private exercise only • Essai privé seulement**

[English](#english) · [Français](#français) · [Reproduction](#reproduction)

## English

### Wallet holder

1. Use only a reviewed disposable TEST environment. The label v8.8.8 alone
   cannot identify the network. Check the approved network, Genesis and
   current witness pin. Keep Community TEST 00001 and financial wallets separate.
2. In the isolated English wallet, inspect the verified tip and fee before
   sending. For a real acceptance test the required journey is Open → Discover
   → Watch → Get TEST → Send → Verify. Only proof viewing and verification
   were exercised in the offline browser test.
3. Save the original encrypted recovery material separately from public proofs.
   Record the transaction ID, account, nonce, amount, fee and certified height.
   If a response is lost, check that same signed request with an independent
   reader. A timeout leaves its outcome unknown. Do not create another transfer.
4. On recovery, compare the original receipt, network, verified tip and balance
   on a second trusted reader. If the origin, witness policy or amounts differ,
   stop and retain both reports. Never send a recovery phrase to an operator.

### Operator

Use the commands below only for a disposable installation. Verify the full
checkout and image inputs independently. The helper builds a new image from
GitHub using the exact commit. Building requires network access. The container
then runs without external networking with a read-only root and temporary
storage. This is an isolated proof run, not a persistent node. Keep the first
image ID, raw output, error log and exit status even on failure.

Before considering an operational restore, preserve the original journal,
wallet and witness stores on separate read-only copies. Confirm an exclusive
signer, validate the initial policy and each transition, replay from Genesis,
compare the original receipt, total, escrow, fees and next nonce. Preserve
unresolved obligations and verify no former signer can act before resumption.
Do not remove journals, generate a new Genesis, start an old launcher, retry
a Community grant, or reuse this demo as a public endpoint. If any check fails,
leave the preserved data untouched and keep the service offline.

## Français

### Titulaire du portefeuille

1. Utiliser uniquement un environnement TEST jetable et vérifié. Confirmer le
   réseau, la Genèse et la politique des témoins. Garder les données de
   Community TEST 00001 et celles du SOV financier dans des espaces distincts.
2. Vérifier le dernier bloc et les frais avant l’envoi. Le parcours à valider
   est « Ouvrir → Découvrir → Suivre les blocs → Obtenir des TEST → Envoyer →
   Vérifier ». L’essai hors ligne couvre la lecture et la vérification des preuves.
3. Conserver la sauvegarde chiffrée séparément des preuves publiques. Noter
   l’identifiant de transaction, le compte, le numéro de séquence, le montant,
   les frais et la hauteur certifiée. En l’absence de réponse, rechercher la
   demande signée d’origine auprès d’un lecteur indépendant. Ne pas renvoyer.
4. Après la reprise, comparer le reçu d’origine, le réseau, le dernier bloc
   vérifié et le solde. En cas d’écart, interrompre la procédure et conserver
   les deux rapports. Ne jamais communiquer la phrase de récupération.

### Exploitant

Les commandes ci-dessous créent une image jetable à partir de la révision
exacte sur GitHub. Vérifier au préalable le code et les dépendances. La
construction nécessite un accès réseau. Le conteneur s’exécute ensuite sans
réseau externe, avec une racine en lecture seule et des données temporaires.
Conserver l’identité de l’image, les journaux et le code de sortie.

Avant toute reprise opérationnelle, préserver séparément les journaux, le
portefeuille et les preuves des témoins. Travailler sur des copies. Vérifier
l’exclusivité de la signature, la politique initiale et chaque relève. Rejouer
depuis la Genèse, rapprocher les reçus, le total, les séquestres, les frais,
les obligations et le prochain numéro de séquence. Confirmer que les anciens
signataires ne peuvent plus intervenir. En cas d’échec, garder le service
hors ligne. Ne supprimer aucun journal. Ne pas réessayer une demande de
Community TEST ni réutiliser un ancien lanceur.

## Reproduction

Linux amd64 · Docker · Python 3.12 · Git · OpenSSL 3.5 · libsodium.
Use a clean review checkout at the expected GitHub revision.
Utiliser un dépôt propre à la révision GitHub vérifiée.

```sh
set -eu
umask 077
test -n "${EXPECTED_HEAD:?full reviewed commit / révision complète}"
test "$(git rev-parse HEAD)" = "$EXPECTED_HEAD"
test -z "$(git status --porcelain)"
out=$(mktemp -d)
printf '%s\n' "$out"
d=research/genesis_test/constitutional_testnet
status=0
TEST_IMAGE_RECORD="$out/image.txt" sh "$d/recover-test.sh" >"$out/receipt.json" 2>"$out/run.log" || status=$?
echo "$status" >"$out/status"
test "$status" = 0
export EXPECTED_HEAD
python3 -IB "$d/qualification_gaps.py" "$out/receipt.json" >"$out/gaps.json"
git archive HEAD cryptogenesis qualification sovereign_compute | sha256sum >"$out/base.sha256"
python3 -IB - "$out" <<'PY'
import json, pathlib, sys
p = pathlib.Path(sys.argv[1])
report = json.loads((p / 'gaps.json').read_bytes())
receipt = json.loads((p / 'receipt.json').read_bytes())
if (receipt['base_archive_sha256'] != (p / 'base.sha256').read_text().split()[0]
        or report['live_qualification'] != 'HOLD' or report['authorization'] != 'NONE'
        or len(report['outstanding']) != 29):
    raise SystemExit('STOP')
print('TEST only / Essai seulement · HOLD')
PY
(cd "$out" && sha256sum image.txt receipt.json gaps.json base.sha256 status run.log > SHA256SUMS)
```

The Node image tag and system packages are not immutable inputs. Record the
resolved digests and package versions. Do not claim byte-identical images from
one successful run. A local image ID is not a signed registry attestation.

L’étiquette de l’image Node et les paquets système peuvent changer. Conserver
les empreintes résolues et les versions. Une seule exécution ne prouve pas
la reproductibilité binaire ni l’authenticité d’une publication.

[Evidence checks / Contrôles](REVIEW-CONSISTENCY.md) ·
[Offline replay / Relecture hors ligne](RECEIPTS.md)

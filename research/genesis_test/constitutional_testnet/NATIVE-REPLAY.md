# NODE ∞ · Full native TEST replay / Relecture native intégrale

This is a **disposable constitutional TEST exercise**. The pinned register is `def740e24e9a6b931e27adee577171ef89b075af8cf63b48bf9889b5e370fe81`. It maps the candidate's 158 clauses and ten schedules to the v3.3.3 reference at `6d88912193eb95ca9deca0f038273f8e8ad5cf74`. The v8.8.8 designation does not confer adoption. No field identity, deployment permit, Community chain or financial SOV enters the exercise.

L’exercice utilise uniquement des identités TEST temporaires. Le registre reprend les 158 clauses et dix annexes de la référence v3.3.3. La désignation v8.8.8 ne vaut pas adoption. Aucune autorité de déploiement, donnée de garde, chaîne communautaire ou unité SOV réelle ne fait partie de cet essai.

## From a reviewed checkout / Depuis une version vérifiée

Linux amd64, Python 3.12, OpenSSL 3.5, libsodium 23 and Git. Verify the reviewed source separately. Fetch the exact stock object, build in a new directory and check the printed digest. The builder checks both native patches, all patched outputs and the new observer. The stock runtime remains unchanged. In the final command, replace `FIXTURE` with the extracted public 700-block proof directory.

Sous Linux amd64, vérifier la source, récupérer la version d’origine puis construire le lecteur dans un dossier neuf. Comparer l’empreinte imprimée à celle ci-dessous. La construction vérifie les deux correctifs, les fichiers produits et le lecteur. Le moteur d’origine reste inchangé. Indiquer dans `FIXTURE` le chemin absolu du dossier public contenant les 700 blocs.

```sh
set -eu
git fetch --no-tags --depth=1 origin refs/tags/sovereign-validator-v3.3.3-test-f7cd5ed
d=research/genesis_test/constitutional_testnet
export CRYPTOGENESIS_BUNDLED_LIBCRYPTO=/usr/lib/x86_64-linux-gnu/libcrypto.so.3
base=$(mktemp -d)
python3 -B "$d/build_replay.py" "$base/runtime"
python3 -B "$d/exercise_replay.py" > "$base/regression.json"
python3 -ISB "$d/replay_fixture.py" --runtime "$base/runtime" --proof "$FIXTURE" --restore "$base/recovered"
```

## Corrected sample / Échantillon corrigé

The command above requires the corrected public sample by default. Obtain the sample separately. Match these pins against the reviewed source before use. The program verifies the pinned runtime in a private directory, checks the complete receipt and era counts, and reopens the store before publishing `verified/`. Only the disposable profile is in scope.

La commande ci-dessus exige par défaut le nouvel échantillon public. Obtenir cet échantillon séparément. Vérifier ces empreintes dans la source révisée. Le programme contrôle le moteur dans un répertoire privé, vérifie le reçu et les décomptes de chaque période, puis rouvre le stockage avant de publier `verified/`. Seul le profil d’essai est visé.

| Corrected / Corrigé | SHA-256 |
|---|---|
| Runtime manifest / Manifeste | `fb8181b0597e5d4891acd91cbd1662a96e5fc1f5592be21409f1093f7a331818` |
| pins.json | `d1512ea8d96f23fa90fd7760f9a8ae24e2dc209921787954629ec681c74b702d` |
| seals.jsonl | `2f52dc3d7d008c678a97967c61b02c77ee52f48f99f5b6ac2e3d99b462eb3d24` |
| trust.json | `004ef3fb489ab1ec5f378a0c39b18df9cae4e27643309506c943caa910b53886` |

The corrected sample was generated from scratch. At H3–H6 the signed veto, permit, succession and renewed permit all reference the enrolled v888.2 rehearsal instrument. The first receipt is `862d5f642c0f03b8878701b854f5e0f7a2dc0cb0037cd19d99b9e12f1c6f9bf3`. At H701 the original H1 transfer is expired. Replaying H700 separately shows stale-nonce rejection while the payment is still within its height window.

L’échantillon corrigé a été produit de nouveau. Du bloc 3 au bloc 6, le veto, l’autorisation, la succession et le renouvellement signés renvoient tous au profil v888.2 inscrit. Au bloc 701, le transfert initial a expiré. La répétition distincte du transfert du bloc 700 confirme le rejet de son nonce déjà utilisé pendant sa période de validité.

## Earlier sample only / Ancien échantillon seulement

The earlier public sample retains valid native seals and a payment receipt. Its four signed decisions at H3–H6 reference the v888.1 review while Genesis enrolls v888.2. They cannot support the v888.2 review claim. To reproduce this history only, use the original files and append `--pins-sha256 1bd6a87b4e61dd085a7f28ccbbaa2499122f99d00caf538661bda04f94e3de74` to the recovery command with a new destination. Expect `reviews.historical_only=true` and `reviews.matches=false`. The check below applies exclusively to the earlier sample.

L’ancien échantillon conserve ses preuves natives et son reçu. Ses quatre décisions signées renvoient à la révision v888.1 malgré l’inscription de v888.2 à la Genèse. Elles ne valident donc pas cette révision. Pour relire uniquement cet historique, utiliser les anciens fichiers, ajouter l’option ci-dessus et choisir un répertoire neuf. Le contrôle suivant vise exclusivement l’ancien échantillon.

| Reference / Référence | SHA-256 |
|---|---|
| Runtime manifest / Manifeste | `fb8181b0597e5d4891acd91cbd1662a96e5fc1f5592be21409f1093f7a331818` |
| pins.json | `1bd6a87b4e61dd085a7f28ccbbaa2499122f99d00caf538661bda04f94e3de74` |
| seals.jsonl | `504d0ea3bc817d6fbd701d118ce5b51e22330792288d612e2cbab7220751befc` |
| retained/trust.json | `trust` in verified `pins.json` / champ du manifeste vérifié |

For the published 700-block sample only, run this check before recovery. Take the expected hash from the reviewed manifest. Stop on either mismatch. Matching historical files cannot establish current witness freshness.

Pour le seul échantillon publié de 700 blocs, effectuer ce contrôle avant la reprise. Lire l’empreinte attendue dans le manifeste vérifié. Arrêter en cas d’écart. Cette comparaison historique ne confirme pas la validité actuelle des attestations.

```sh
python3 -ISB - "$FIXTURE" <<'PY'
from hashlib import sha256
import json
from pathlib import Path
import sys

root = Path(sys.argv[1])
raw = (root / "pins.json").read_bytes()
if sha256(raw).hexdigest() != "1bd6a87b4e61dd085a7f28ccbbaa2499122f99d00caf538661bda04f94e3de74":
    raise SystemExit("STOP · pins.json")
expected = json.loads(raw)["trust"]
if sha256((root / "retained/trust.json").read_bytes()).hexdigest() != expected:
    raise SystemExit("STOP · retained/trust.json")
print("OK · retained/trust.json", expected)
PY
```

To regenerate a new history with different disposable keys, run `python3 -B "$d/exercise_replay.py" --blocks 700`. New identities change all dependent hashes. For peer recovery, follow [the IPFS exercise](NATIVE-IPFS.md). An interruption leaves the original input intact. Preserve it and the independently pinned values. Only a completed `verified` directory may enter cold verification. Use a new destination for a retry. Never replace a current signer directory, active journal or certified state from this exercise.

Pour produire un nouvel historique avec de nouvelles identités, exécuter la même commande avec `--blocks 700`. Les empreintes changent. Voir [la reprise IPFS](NATIVE-IPFS.md). En cas d’interruption, conserver la source et les empreintes de confiance. Vérifier à froid uniquement un dossier `verified` complet. Relancer dans une nouvelle destination. Ne jamais écraser un journal actif ni transférer ces données vers une installation en exploitation.

## Earlier measurements / Mesures antérieures

* 700 seals, 689 transfers, 140,503,006 bytes without padding. The first transaction `6f73844f6404d932af262ae86c20a6c9c9c7514a313a7fc3f3ea06cd32ed8353` verifies after succession at H5, a different finality transcript at H9, a consensus transition at H282 and a storage transition at H284. The first 282 seals use the original round rules. The next 418 use direct quorum. The final 416 use SQLite. The same chain carries 10¹⁸ atoms, the inherited 109-atom spend and an active veto. Component changes require a prior one-use permit, an exact successor signature covering the parent and state, the component reviewer and three governors. See the H3–H6 exception above before interpreting these measurements.
* Eight actual signed checkpoints use synthetic dates. Two changes require both witness groups. Three private Kubo peers recovered ten files totaling 141,250,938 bytes after provider removal. The directory CID was `bafybeiajkjmro7xgwmukwb6qmoitcrjkw7xscerlzuzuocpcx4mnfsrtie`. The observed peak RSS across the three native verification processes was 35,092 KiB per process. This excludes the peer daemons, disk cache and other services. Single Linux host. No independent custody or field hours.
* The standalone reader streams one bounded native record at a time and maintains the current ledger, retained witness evidence and validator state. Time and disk grow with history. Native record size, wrapped record size, account state and the existing 512-record / 32 MiB witness audit limits still apply. The latter need measured succession before longer history can be claimed. A block-only historical 620-payment archive remains independently readable using `--legacy` and its external pins. No conversion to round evidence is implied.
* The signed window tool selects `sovereign.test.custody-observations.v2` only with `--full MAX_BYTES MAX_BLOCKS`. Supply the built runtime via PYTHONPATH and use a process supervisor to bound CPU and memory. The old v1 mode cannot admit v2 or certify full rounds. A rehearsal cannot become a field finding in either path.

La relecture confirme 700 blocs, 689 transferts et le premier reçu après la succession et trois changements autorisés dans cet essai. Les comptes conservent un milliard de TEST à neuf décimales. Les huit points de contrôle et les deux changements de témoins utilisent des dates synthétiques. Trois pairs Kubo privés ont récupéré dix fichiers après retrait de la source. L’ensemble a fonctionné sur un seul hôte. Les plafonds natifs par enregistrement et les limites d’audit de 512 éléments ou 32 Mio subsistent. La mémoire dépend aussi des comptes. Aucune durée réelle d’exploitation ni garde indépendante n’est attestée. Le mode historique v1 est conservé. Le mode v2 exige les preuves intégrales.

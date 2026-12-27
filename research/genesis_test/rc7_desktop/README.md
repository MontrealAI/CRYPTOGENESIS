# SOVEREIGN Ω · TEST RC7 · Desktop delivery

[Installation and recovery / Installation et reprise](START.md) ·
[ZIP checksum](RC7.sha256) · [Workflow](../../../.github/workflows/test-rc7-pair.yml) ·
[Custody trial](../rc7_custody/README.md)

The reviewed [RC7 software](https://github.com/MontrealAI/CRYPTOGENESIS/commit/629ff7ea3f0a60fb6fbcefb4d3803de4ae0be136)
and [paired installer](../rc7_pair/README.md) retain their original bytes.
The desktop wrapper contains start.py, START.md and the exact paired ZIP.
Linux installs both programs. Windows and macOS install the TEST wallet only.
Each installation checks a cold start with a local test double. It never
starts a public service or imports an existing wallet.

[Start and reopen the installed wallet / Ouvrir et rouvrir le portefeuille](REOPEN.md)

Before first use, run the separate [startup check](check_start.py) with the installed wallet interpreter. It requires the native libraries described in the guide. A successful installation alone cannot establish that those libraries are ready.

Avant la première utilisation, lancez le contrôle avec le Python du portefeuille installé. Les bibliothèques natives indiquées dans le guide sont nécessaires au démarrage.

## Verify before extracting

Select the successful protected main run at the **independently approved recipe
commit**. Download the offline-TEST-rc7 and proof-TEST-rc7 artifacts for that
same run. Unwrap only their GitHub transport ZIPs into a new empty directory.
Set RECIPE to the complete 40-character merge commit of the recipe, which
differs from the frozen software commit. Use a current GitHub CLI and the
checksum from that exact revision. Stop if either check fails. The protected
job attests only the bytes of the outer ZIP. A pull-request artifact or a
standalone checksum does not establish this provenance.

```sh
set -eu
: "${RECIPE:?Set the approved recipe revision}"
: "${CHECKOUT:?Set the path of the reviewed recipe checkout}"
test "$(git -C "$CHECKOUT" rev-parse HEAD)" = "$RECIPE"
git -C "$CHECKOUT" show "$RECIPE:research/genesis_test/rc7_desktop/RC7.sha256" | sha256sum --check -
file=SOVEREIGN-TEST-RC7.zip
repo=MontrealAI/CRYPTOGENESIS
gh attestation verify "$file" --bundle "$file.sigstore.json" -R "$repo" \
  --signer-workflow "$repo/.github/workflows/test-rc7-pair.yml" \
  --deny-self-hosted-runners --source-ref refs/heads/main --source-digest "$RECIPE"
```

## Rebuild

Follow the [pair recipe](../rc7_pair/README.md) to obtain the inner ZIP.
From the checkout root choose an empty absolute OUTPUT directory containing
only SOVEREIGN-TEST-RC7-Pair.zip. The wrapper uses CPython 3.12 on Linux.

```sh
set -eu
: "${OUTPUT:?Set a private output directory}"
kit=$PWD/research/genesis_test/rc7_desktop
python3 -IB "$kit/bundle.py" "$OUTPUT/SOVEREIGN-TEST-RC7-Pair.zip" "$OUTPUT/SOVEREIGN-TEST-RC7.zip"
(cd "$OUTPUT" && sha256sum --check "$kit/RC7.sha256")
python3 -IB "$kit/accept.py" "$OUTPUT/SOVEREIGN-TEST-RC7.zip"
```

The workflow preserves the unprivileged Linux consumer and tests the
wrapper separately on Linux, Windows x64 and both Mac architectures.
Its isolated attestation job uses only the pinned downloaded bytes on a
protected main push after those jobs and the custody trial pass. It has
no repository content write permission. There is no release tag, founding
release change, authority to sign network messages or change to field policy.

## Vérification avant extraction

Choisissez le flux réussi de la révision approuvée sur la branche principale
protégée. Téléchargez les deux archives de transport de cette même exécution,
puis extrayez uniquement ces enveloppes dans un dossier vide. Définissez
RECIPE avec les 40 caractères du commit de fusion de la recette et CHECKOUT
avec le chemin de sa copie vérifiée. Ce commit diffère de celui du logiciel.
Vérifiez l’empreinte et l’attestation avec les commandes ci-dessus. En cas
d’échec, arrêtez. Une empreinte isolée ne prouve pas l’origine du paquet.

La commande de reconstruction réutilise sans modification l’archive intérieure.
Linux installe les deux logiciels. Windows et macOS installent uniquement
le portefeuille TEST. Aucune activation, émission ou modification de la
demande initiale de 25 TEST. La preuve de compilation ne confère aucune
autorité d’exploitation.

# TEST-Y · Verify a receipt / Vérifier un reçu

**EN** • Replay the certified history locally without a wallet, signing, network
access or a running NODE. A successful result covers a historical checkpoint.
It establishes neither current availability nor authorization to spend.
Never mount operator storage, a wallet or private keys. A missing receipt
leaves payment status unresolved. Never resend on that basis.

**FR** • Vérifiez localement l’historique certifié sans portefeuille, signature,
accès réseau ni NODE en service. Le résultat porte sur un point de contrôle
historique. Il ne prouve ni la disponibilité actuelle ni le droit de dépenser.
Ne montez jamais le stockage d’un opérateur, un portefeuille ou une clé privée.
Si un reçu manque, le paiement reste à confirmer. Ne le renvoyez pas.

## 1 · Prepare / Préparer

**EN** • Use Linux AMD64, Bash, Git, Python 3.12 with venv and Docker BuildKit.
Verify the observer source against your trusted repository revision.
From the extracted observer folder, put the original `TEST-Y-H15.zip` one
directory up. Alternatively, in the repository use `docs/test-y/observer`
and substitute `../ledger` for `../TEST-Y-H15.zip`. The 31 records must be
readable by the container user. Keep their original bytes and filenames.

**FR** • Utilisez Linux AMD64, Bash, Git, Python 3.12 avec venv et Docker BuildKit.
Comparez le code de l’observateur à la révision de confiance du dépôt.
Ouvrez le dossier de l’observateur décompressé et placez le fichier original
`TEST-Y-H15.zip` dans le dossier parent. Dans le dépôt, ouvrez plutôt
`docs/test-y/observer` et remplacez `../TEST-Y-H15.zip` par `../ledger`.
Les 31 fichiers doivent être lisibles par l’utilisateur du conteneur.
Conservez leurs octets et noms d’origine.

| Public anchor / Repère public | SHA-256 |
| --- | --- |
| TEST-Y-H15.zip | `c346da8b70b52ff577244aa67aab0d0d9f5f8e8a547bef4c131b8a5d62b5b32d` |
| Genesis | `49ce73f064d7d091480c608ddfe9df3eef92f33809baa9b979b5b449544f89a8` |
| Witness / Témoin H14 | `8f6fba629c30f28466d3fa65a71a37cd2ddeaa0b59ae48415fbad010a903c1b8` |
| Witness / Témoin H15 | `fc7e5ecedb24e8252e6f1070ba6ebd0ac124a1d9edbd43cdaf682513e34dc9c4` |

[Operational evidence / Preuves d’exploitation #188](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-8194268693)
· [Runtime / Moteur #426](https://github.com/MontrealAI/CRYPTOGENESIS/commit/cf97c8d2372962af6139e35fb7949cb2ed088c83)

## 2 · Build once / Construire une fois

**EN** • Setup downloads source, the pinned base, system packages and dependencies.
Use a new `runtime-426` folder. The build checks the clean commit and tree,
the TEST wheel and compute inputs, then runs the checks without the history.
Keep the emitted local image ID. The build does not certify identical image
bytes across changes to system packages.

**FR** • La préparation télécharge le code, l’image de base désignée, les paquets
système et les dépendances. Utilisez un nouveau dossier `runtime-426`.
La construction vérifie la révision intacte, son arbre, le paquet TEST et les
fichiers de calcul, puis lance les essais sans historique. Conservez l’identifiant
local de l’image. Des changements de paquets système peuvent en modifier les octets.

```bash
git clone --filter=blob:none --no-checkout https://github.com/MontrealAI/CRYPTOGENESIS.git runtime-426
git -C runtime-426 checkout --detach cf97c8d2372962af6139e35fb7949cb2ed088c83
image=$(bash ./build.sh ./runtime-426) && printf '%s\n' "$image"
```

## 3 · Verify offline / Vérifier hors ligne

```bash
bash ./run.sh "$image" ../TEST-Y-H15.zip
```

**EN** • To select one receipt, use this command. It still verifies all 15 blocks.

**FR** • Cette commande affiche un seul reçu après vérification des 15 blocs.

```bash
bash ./run.sh "$image" ../TEST-Y-H15.zip \
  --receipt d43b97d82079469e4434f9414f0add0323fc5a53cf5c617be0abbbccb265899a
```

**EN** • Accept only exit 0 and JSON `status=VERIFIED_PREFIX`. A rejection or
an error yields no usable receipt. Each row binds the signed envelope ID to
the certified block, validator and witness names, state root and, where
applicable, the native execution result. These names give no assurance of
independent administration. `freshness=UNKNOWN` always applies.

**FR** • Acceptez uniquement un code de sortie 0 accompagné du résultat JSON
`status=VERIFIED_PREFIX`. Un refus ou une erreur ne fournit aucun reçu valable.
Chaque ligne relie l’identifiant de l’enveloppe signée au bloc certifié, aux
noms des validateurs et des témoins, à la racine d’état et, le cas échéant,
au résultat d’exécution natif. Ces noms ne prouvent pas l’indépendance des
administrateurs. La fraîcheur reste inconnue (`freshness=UNKNOWN`).

| H15 · Expected / Attendu | Atoms / Atomes |
| --- | ---: |
| Total supply / Offre totale (`supply_atoms`, string / chaîne) | 1000000000000000000 |
| Visitor payments / Paiements du visiteur H13–H15 | 250 + 700 + 888 = 1838 |
| Fees / Frais H13–H15 | 27 |
| Visitor balance / Solde du visiteur | 8135 |

## 4 · Subsequent checkpoints / Points de contrôle ultérieurs

**EN** • For a later payment on this exact profile, obtain the height and SHA-256
of the final witness independently of the records. Set `N` and `PIN` to those
trusted values. Supply a dedicated directory with only `genesis.json` and
`block-1`, `witness-1` through `block-N`, `witness-N`. The H14 and H15 pins
remain mandatory. An older checkpoint cannot establish the latest state.

**FR** • Pour un paiement ultérieur du même profil, obtenez la hauteur et
l’empreinte SHA-256 du dernier témoin par une voie indépendante des fichiers.
Attribuez ces valeurs de confiance à `N` et `PIN`. Fournissez un dossier réservé
qui contient uniquement `genesis.json` et les paires `block-1`, `witness-1`
jusqu’à `block-N`, `witness-N`. Les empreintes H14 et H15 restent obligatoires.
Un point de contrôle ancien ne permet pas d’établir l’état le plus récent.

```bash
bash ./run.sh "$image" ./records --through "$N" --witness-sha256 "$PIN"
```

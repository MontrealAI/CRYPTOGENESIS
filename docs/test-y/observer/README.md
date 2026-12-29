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

## 5 · Test the installed rules / Tester les règles installées

**EN** • The following command should exit **3** and emit a report with
`status=HOLD`. It cannot activate a change. Compare the output byte for
byte with the [public result](https://montrealai.github.io/CRYPTOGENESIS/test-y/transition.json).
In a repository checkout, use the copy in the parent directory. An invalid
archive or unexpected runtime behavior is a failure, never a verified hold.

**FR** • Le code de sortie attendu est **3**, avec la décision `status=HOLD`.
La commande ne peut activer aucun changement. Comparez le fichier obtenu au
[résultat publié](https://montrealai.github.io/CRYPTOGENESIS/test-y/transition.json)
ou à sa copie dans le dossier parent du dépôt. Si l’archive est invalide ou si le
moteur réagit autrement, la vérification échoue.

```bash
(
  rc=0
  bash ./run.sh "$image" ../TEST-Y-H15.zip --transition > observed.json || rc=$?
  test "$rc" = 3 && cmp observed.json ../transition.json
)
```

**EN** • Download `transition.json` to the parent directory first if using the
standalone ZIP. The report is derived evidence. Independent replay authenticates
the history. It does not authenticate the operator, prove freshness, fence a
signer or provide consent.

**FR** • Avec l’archive autonome, placez d’abord `transition.json` dans le
dossier parent. Le rapport est un résultat de calcul. La relecture authentifie
l’historique. Elle ne confirme ni l’identité de l’exploitant, ni la fraîcheur
des données, ni l’exclusion d’un ancien signataire, ni un consentement.

### Why the hold persists / Pourquoi le blocage persiste

1. [Staging #426](https://github.com/MontrealAI/CRYPTOGENESIS/blob/cf97c8d2372962af6139e35fb7949cb2ed088c83/research/genesis_test/constitutional_experiment/serve/stage.py#L60-L67)
   installs the check inside native execution. Every candidate after block 12
   must contain exactly one transaction. Block 15 still has the founding state.
2. [The rule](https://github.com/MontrealAI/CRYPTOGENESIS/blob/cf97c8d2372962af6139e35fb7949cb2ed088c83/research/genesis_test/constitutional_experiment/serve/continuity.py#L43-L91)
   requires a one-height visitor → builder transfer. The actor, kind, recipient,
   payload fields, policy version, nonce and fee are fixed by the predecessor.
   The amount is positive. Both owner signatures are required. Empty blocks,
   batches and other kinds cannot pass. The check precedes certificate acceptance.
3. Execution of that payment changes balances, the visitor nonce and fee
   accounting. It preserves the founding state, account policies, validator
   roster, revocations, governance and applications. Consequently the same rule
   applies again. From 8,135 atoms and a minimum debit of 10, at most 813 more
   such payments could fit. Exhaustion stops progress. It never unlocks a vote.
4. The profile has a replacement descriptor and an evolution registry. Neither
   provides an admitted instruction here. The founding instrument names two
   review actions and has zero spending authority. R3.11 remains a proposed
   edition. Its review provisions (9.15 and 18) do not install a procedure.
   A change would need an independently reproducible, already valid predecessor
   path. No such path is present in this build. Never edit a build pin,
   reinterpret a payment as assent, reset custody or substitute a new origin.

1. Le contrôle intégré au moteur impose une seule opération par bloc après le
   bloc 12. L’état fondateur demeure au bloc 15.
2. Seul un paiement du visiteur au créateur est admissible. Il faut un montant
   positif, 9 atomes de frais, le bon numéro de séquence et les deux signatures
   du titulaire. Le moteur vérifie la forme avant d’accepter un certificat.
3. Le paiement modifie les soldes, la séquence et la comptabilité des frais.
   Les droits des titulaires, les révocations, les validateurs, la gouvernance
   et les applications restent intacts. La même règle s’applique donc au bloc
   suivant. Les 8 135 atomes permettent au plus 813 autres paiements. Épuiser
   le solde ne débloque aucun vote.
4. Ni le registre d’évolution ni la description du remplacement ne permettent
   d’exécuter une telle instruction ici. Le mandat couvre deux actions d’examen
   sans budget. La proposition R3.11 ne crée pas de procédure exécutable.
   Il faudrait une voie déjà valide et vérifiable dans le moteur installé.
   N’altérez ni le logiciel lié à la Genèse ni la garde des clés. Un paiement
   ne vaut pas consentement.

**Method / Méthode** • The observer runs native proposal checks on isolated
copies. It varies only the kind in an otherwise shape-valid, unsigned control
for all 37 other tags. These are structural tests. No signed amendment is
claimed. The base control reaches signature verification and fails there.
`record_digests_sha256` hashes the canonical array of record SHA-256 digests
in Genesis, block, witness order. The report commits to every final state field.
The additional invariant excludes only balances of the two payment accounts,
collector and validator payees, the visitor nonce and the fee cursor and fraction.
Native replay still verifies the full state root and exact supply at every step.

L’observateur essaie les 37 autres types sur des copies isolées en modifiant
uniquement le type dans une opération non signée. Le témoin positif passe le
contrôle de forme et échoue à la vérification des signatures. Aucune proposition
signée n’a été produite. Le rapport conserve les empreintes ordonnées des
fichiers et celles de chaque champ de l’état final. La vérification complète de
la racine d’état et de la masse monétaire reste obligatoire à chaque bloc.

## 6 · Lost response / Réponse perdue

**EN** • Supply the SHA-256 of the exact signed envelope. The original block 13
example below returns a single transfer of 250 atoms with a fee of 9. Repeating
this read in a new observer produces the same receipt. No signer is available.

**FR** • Utilisez l’empreinte SHA-256 de l’enveloppe signée d’origine. L’exemple
du bloc 13 retrouve un seul paiement de 250 atomes avec 9 atomes de frais.
Un nouvel observateur renvoie le même reçu sans recourir à un signataire.

```bash
bash ./run.sh "$image" ../TEST-Y-H15.zip \
  --reconcile 352e91686ddb0ad244e843b8bdd6f6845e6d88862f69e4b0cd750287987f31a0
```

| Exit / Code | Status / État | Meaning / Interprétation |
| --- | --- | --- |
| 0 | `FINALIZED_IN_PREFIX` | Match in verified history / Paiement retrouvé dans l’historique vérifié |
| 4 | `UNRESOLVED` | No match yet / Aucun résultat dans cet historique |
| 4 | `NOT_A_TRANSFER` | Different operation / Autre opération |
| Other / Autre | — | No usable result / Aucun résultat utilisable |

Agent clients must verify the status, original ID, parties, amount, fee and
trusted checkpoint. No result authorizes a retry. L’agent doit vérifier l’état,
l’identifiant, les parties, le montant, les frais et le point de contrôle de
confiance. Aucun résultat n’autorise un nouvel envoi.

# SOVEREIGN Ω · NODE and WALLET · RC9 TEST

**Offline qualification only. No enrolled live origin.** The NODE reader
and WALLET use the same installed TEST distribution. Install it once per
environment. Keep the original RC9, this successor and the separate R3.11
governance rehearsal apart. No kit starts a service or creates a network
during verification. Do not import real keys or retry an uncertain request.

**Essai hors ligne seulement. Aucune origine active inscrite.** Le lecteur
NODE et le portefeuille WALLET partagent le même paquet TEST. Installez-le
une seule fois par environnement. Gardez les éditions antérieures et l’essai
distinct R3.11 séparés. N’importez aucune clé réelle. Ne relancez aucune
demande en attente.

## Verify first / Vérifier avant utilisation

The frozen RC9 source is `57f4ff29c9b96f35ace6738464b591ad2e8c3b7c`,
tree `d9d35a888a9ab0ca470a92eee74c771f6d75c256`. Use a separate clean
checkout at that exact commit to reproduce the original kits. The evolving
successor checkout is not the source of these immutable wheel bytes.

La source RC9 figée est ce commit exact. Reconstituez les archives d’origine
depuis une copie propre distincte positionnée sur lui, et non depuis la
branche de développement d’un successeur.

Obtain the trusted commit and kit digests independently. Compare the ZIPs
before extracting. An enclosed checksum alone does not authenticate the
publisher. On a clean authenticated checkout, install the locked browser
dependencies with Node 24.24.0 and rebuild the TEST wheel with Python 3.12.16,
pip 26.3 and setuptools 84.2.1. Use a private directory outside Git. Put only
the two ZIP files in PAIR. For a fresh build replace compare with build and
use an absent output directory.

Vérifiez les deux archives avant extraction avec des empreintes obtenues
séparément. Un manifeste inclus ne prouve pas l’identité de l’éditeur.
Depuis une copie propre et authentifiée du dépôt, utilisez un répertoire
privé externe. PAIR contient uniquement les deux archives. Pour les créer,
remplacez compare par build et choisissez un nouveau dossier.

```sh
set -eu
umask 077
: "${PAIR:?}"
SOURCE=57f4ff29c9b96f35ace6738464b591ad2e8c3b7c
test "$(git rev-parse HEAD)" = "$SOURCE"
test "$(git rev-parse 'HEAD^{tree}')" = d9d35a888a9ab0ca470a92eee74c771f6d75c256
Q="$PWD/research/genesis_test/constitutional_testnet"
work=$(mktemp -d)
npm --prefix wallet-adapters/browser ci --ignore-scripts --no-fund --no-audit
python3 -B "$Q/build_installed.py" "$work/build"
python3 -IB "$Q/paired_delivery.py" compare "$SOURCE" "$work"/build/*.whl "$PAIR"
```

## Offline installation / Installation hors ligne

Use a new private directory outside Git. Start in one verified extracted
kit. The following Linux check installs no optional packages. Native replay
also needs OpenSSL 3.5 and libsodium. No signing authority follows.
Dans le dossier extrait et vérifié, utilisez une nouvelle installation
privée hors du dépôt. La vérification locale ne donne aucun droit de signer.

```sh
set -eu
umask 077
sha256sum -c SHA256SUMS
envdir=$(mktemp -d)
python3 -Im venv "$envdir"
"$envdir/bin/python" -Im pip install --no-index --no-deps --no-compile ./*.whl
"$envdir/bin/python" -IB check_desktop.py ./*.whl
"$envdir/bin/python" -IB -m cryptogenesis recover-test --help
```

* **NODE** · Read INSTALLED.md in the reviewed checkout for the complete
  offline and Docker procedures. Verify a separately authenticated manifest
  and the original receipt. A cold reader cannot replace a live signer.
* **WALLET** · Open the file ending in -browser.html offline for EN/FR. Keep its complete filename for verification. The optional HTTPS relay
  has no bundled network. Require an authenticated profile before connecting.
  The local pending-payment check uses a stand-in and proves no finality.
* **NODE** · Suivez le guide INSTALLED.md du dépôt vérifié. Contrôlez le
  manifeste indépendant et le reçu initial. Une relecture à froid ne
  remplace pas un signataire en activité.
* **WALLET** · Ouvrez le fichier se terminant par -browser.html hors ligne. Conservez le nom complet pour la vérification.
  Le relais HTTPS n’intègre aucun réseau. Exigez un profil authentifié.
  L’essai local de réponse perdue ne prouve aucune finalité.

## Disposable approval check / Vérification avec une approbation fictive

Run only with the authenticated test sources. The tool creates ephemeral
keys locally and checks both canonical browser filenames using TEST approval
fixtures. No signing credential, policy or usable approval is exported. A
passing result does not authenticate any real publisher. Add the optional
browser parameters to compare EN and FR verification receipts in Chromium.

L’outil utilise des clés éphémères pour vérifier les deux noms de fichiers.
Il n’exporte aucune autorisation et ne confirme pas l’identité d’un éditeur
réel. Les paramètres facultatifs de Chromium permettent de comparer les
reçus du navigateur en français et en anglais.

```sh
"$envdir/bin/python" -IB "$Q/verify_targets.py" "$EXTRACTED_WALLET" "$SOURCE"
"$envdir/bin/python" -IB "$Q/verify_targets.py" "$EXTRACTED_WALLET" "$SOURCE" \
  --ui-python "$PLAYWRIGHT_PYTHON" --chromium "$CHROMIUM"
```

## Linux x86-64 · supervised validator rehearsal

Run only on an unprivileged Linux x86-64 host with Docker, Bash and Python
3.12. Use an authenticated checkout. Obtain the absolute NODE ZIP path and
its expected SHA-256 separately. Set OUT to an absent path. The first Docker
build fetches a pinned base image and Debian runtime dependencies. The actual
test container uses loopback only. Its temporary wallets, journals and broker
keys are discarded. No public service, AWS access or credential is needed.

```bash
set -eu
umask 077
v=research/genesis_test/constitutional_testnet/validator/review.sh
bash "$v" "$NODE_ZIP" "$NODE_SHA256" "$SOURCE" "$OUT"
sha256sum "$OUT/proof/history/anchor.json"
```

The original RC7 service harness runs against the verified installed RC9
modules. Only a synthetic TEST fleet is supported. Preserve the printed
anchor separately. On a clean reader set READBACK to the absolute path of
the transferred proof directory, with the ten public JSON files in its
history subdirectory. Use a new OUT, the original authenticated kit and
the anchor from the first host. This mode makes no signing request.

```bash
export READBACK
bash "$v" "$NODE_ZIP" "$NODE_SHA256" "$SOURCE" "$OUT" "$ANCHOR_SHA256"
```

The cold reader checks the first payment, renewed witness statements,
the governed seat change and a payment by the successor quorum. Both
payments are transfers in atomic TEST units. Review the public receipts
and the observed local process behavior separately. One administration
on multiple runners does not prove independent custody.

**Essai de validation supervisée.** Sur un hôte Linux x86-64, vérifier
l’archive NODE et la révision avant le premier lancement. Le conteneur
d’essai utilise uniquement la boucle locale. Pour la relecture sur un autre
hôte, transférer seulement les dix fichiers publics et conserver séparément
l’empreinte du point de contrôle. Le lecteur vérifie les deux paiements, le
renouvellement et le remplacement sans importer de clé. Aucune autorisation
de mise en service n’est accordée.

## Optional developer installation / Installation facultative

The NODE kit includes a separate, hash-locked Linux x86-64 installation
for Prague, warm Prague and Osaka in compute/README.md. It requires an
offline dependency cache and a new environment. Use it only for development.
A reader or wallet works without these packages.

Le dossier compute du kit NODE contient la procédure pour isoler les
versions de Prague et Osaka sous Linux x86-64. Réservez un nouvel
environnement au développement. Le portefeuille et le lecteur
fonctionnent sans ces dépendances.

## Eligibility after restoration / Admissibilité après restauration

The validator reader compares both post-quantum families against the signed
history. The former seat is eligible at H1 and excluded at H4. The successor
has the opposite result. After reopening each temporary public-only journal,
the installed device policy refuses to regress from H4 to the once valid H1.
A local operator hold on the retiring seat survives reopening. The reader
uses no private keys, original journals or votes. It cannot prove that a
disconnected clone learned of the handover or stopped signing. No temporary
journal may be used for service or substituted for a lost live journal.

Le lecteur vérifie les deux familles de signatures et le retrait de l’ancien
siège au bloc 4. Après réouverture du journal temporaire, le retour au bloc
1 est refusé et la suspension locale demeure en vigueur. Ces journaux sans
clé ni vote ne remplacent jamais un journal opérationnel. Un appareil isolé
peut ignorer le changement de titulaire. Son arrêt reste à établir.

The same reader reconstructs all five allocations and checks each account
at opening and every certified height. For these two transfers the collector
receives 13 atoms and the four payout accounts receive 2, 1, 1 and 1. The
9,994 ten-thousandths carried forward do not create a spendable unit.
This checks the existing seat-based schedule. It cannot establish contribution,
beneficial ownership or earned service compensation. No fee policy changes.

Le lecteur reconstitue les cinq dotations et chaque solde du bloc initial
au bloc 4. Sur les 18 unités minimales de frais, le collecteur reçoit 13
et les comptes de rémunération reçoivent 2, 1, 1 et 1. Le reste fractionnaire
n’ajoute aucune unité dépensable. Ces comptes ne démontrent pas à eux seuls
la prestation d’un service.

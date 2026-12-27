# LIGHT · Community TEST 00001 · H5

**Offline qualification only. Public opening remains on hold.**  
**Qualification hors ligne. L’ouverture publique demeure suspendue.**

## English

### What changes

The gateway checks the default IPv4 certificate before pairing the two
owner channels and again when handing the listener to HTTP. The existing
deployment must independently identify the public IP and DER leaf hash.
The second handshake verifies the exact TLS context used by HTTP.
The ordinary chain, IP SAN, expiry, HTTP/1.1 negotiation, protection
callbacks and UTC deadline still apply. A rejected startup closes the
listener. The release still needs a measured controller and a public test.

The H5 publisher previously switched the checkpoint while retaining the
receipt that included the old checkpoint. The pinned native reader refuses
that pair. The correction checks the original packet byte for byte, validates
both witness bundles and rebuilds the public settlement packet for the newer
attestation. It leaves the archive, certified block, transaction, validator
certificate and balances unchanged. The new packet and its content link
change. This local reproduction cannot establish the cause of a visitor incident.

The returning reader verifies the chain, tip and issuance after native replay.
Only five recorded H5 references can migrate from a two-field legacy record
to a different reference. The block must match and the issuance must advance.
A versioned record always requires the same tip. An unchanged link needs the
same issuance time. The latest checkpoint must still be current when the
storage lock is acquired. Historical rows are checked at their historical times.

When a page closes, pending callbacks cannot restore the wallet or dispatch a
new operation. A request already dispatched can still settle. Keep the local
hold and reconcile it through certified history. Never clear storage, reset
a nonce or request TEST again to resolve a missing reply. For an unfunded
account with no hold, the wallet now explains that the same local code must
be re-entered. Never send that code to an operator.

The seat uses the expiry in the authenticated checkpoint statement. The
retained anchor omits that field. The expiry must extend strictly beyond
STOP. Both the retained and renewed witness approvals remain mandatory.

The browser prepares the proof before writing the grant hold. It checks
the current page, certified state and local storage inside one Web Lock,
then writes and reads back the hold **before** dispatch. A failed proof
creates no hold. A lost response never authorizes a second request.
The public relay returns the validated result of its single exchange.
Neither a controller reply nor a balance is accepted as a grant receipt.

A returning visitor can open the same wallet and refresh certified blocks
without requesting TEST. After native replay the registration shows the
block, transaction ID and settlement digest for that wallet’s 25 TEST grant.
The two original 100 TEST registrations are excluded. Payment verification
updates the balance and block from the same verified history.

## Français

### Modifications

La passerelle vérifie le certificat IPv4 par défaut avant de jumeler les deux
canaux du propriétaire, puis avant de remettre la connexion au serveur HTTP.
L’adresse et l’empreinte DER doivent provenir du déploiement authentifié.
Le deuxième contrôle porte sur le contexte TLS utilisé par le serveur.
La chaîne de confiance, le champ SAN, l’expiration, HTTP/1.1, les protections
et l’échéance UTC restent obligatoires. Un refus ferme le point d’écoute.

Le diffuseur associait la nouvelle attestation au reçu contenant l’ancienne.
Le lecteur natif refuse cette combinaison. Le correctif compare le reçu
d’origine octet par octet, authentifie les deux attestations des témoins
et recalcule la preuve publiée. L’archive, le bloc, la transaction, le
certificat des validateurs et les soldes demeurent intacts. Le lien de
contenu de la preuve change. Cet essai ne permet pas d’attribuer un incident
précis à cette erreur.

Après relecture, le portefeuille exige la même chaîne et le même bloc.
Seules cinq références historiques connues permettent de remplacer une
ancienne référence à deux champs. Toute nouvelle référence exige une
attestation plus récente. La même référence conserve la même date d’émission.
Le lecteur contrôle à nouveau la validité du dernier bloc avant d’enregistrer
la preuve, même après une attente de verrouillage.

Après la fermeture de la page, les opérations en attente ne peuvent plus
déclencher un nouvel envoi. Une opération déjà transmise peut être réglée.
Conservez les données locales et vérifiez l’historique certifié. Ne relancez
pas une demande incertaine. Si le portefeuille est admissible, l’interface
explique comment ressaisir le même code local. Gardez ce code privé.

Le validateur utilise l’échéance de l’attestation authentifiée. Le point
de référence conservé ne contient pas ce champ. L’échéance doit dépasser
strictement l’heure d’arrêt. Les deux attestations doivent être valides.

Le navigateur prépare la preuve avant de réserver la demande. Sous le même
verrou, il contrôle la page, l’état certifié et le stockage, puis inscrit
et relit la réservation **avant** l’envoi. Si la preuve échoue, il ne crée
aucune réservation. Une réponse perdue ne permet jamais un deuxième envoi.
Le relais public retourne la réponse validée de son unique échange.

Pour retrouver un reçu, ouvrez le même portefeuille et actualisez les blocs
certifiés sans refaire la demande. Après relecture native, le portefeuille
affiche le bloc, l’identifiant de transaction et l’empreinte du règlement
pour le versement de 25 TEST. Les deux inscriptions initiales de 100 TEST
sont exclues. Un solde ou une réponse du relais ne suffit pas. La vérification
d’un paiement actualise le bloc et le solde à partir du même historique.

### Adjacent blocks · Blocs consécutifs

This inactive review accepts the same issuance second for a certified direct
child. Renewing the same tip still requires a later second. Only the owner
file differs from the earlier 37-file review output. The historical overlay
and active console retain their original pins. The propagation regression
requires a second checkout at `d37e36e4130af21227073d7869d2114cdccaa4ed`.
Set `RC5_CHECKOUT` to its absolute path.

Ce candidat inactif accepte la même seconde pour le bloc suivant si sa
filiation est certifiée. Le renouvellement à hauteur constante exige toujours
une seconde ultérieure. Le manifeste historique et la console demeurent
inchangés. Indiquez le chemin absolu de la révision RC5 dans `RC5_CHECKOUT`.

## Reproduction / Reproduction locale

Use a clean checkout, Linux, Python 3.12, OpenSSL 3.5 with its shared library
and Node.js 24. Use the original public source tree at
`2fff632ab8285651b07803c7ee37fee37e22c1f8` for the 37 historical inputs.
The current checkout supplies the eight pinned revisions. Both source trees
are read-only inputs. Use absolute paths and a new private output location.

Utilisez une copie propre, les versions indiquées et les 37 fichiers de
l’arborescence historique. La version courante fournit les huit correctifs.
Conservez les deux sources intactes. Utilisez des chemins absolus et un
nouveau dossier privé.

```sh
cd research/genesis_test/browser_visitor_service
python3 -B test_public_tls_identity.py
python3 -B -m unittest -v test_ipv4_handoff test_edge_handoff test_relay_response renewal_review.test_saved_floor
umask 077
work=$(mktemp -d)
old="$HISTORICAL_CHECKOUT/research/genesis_test"
python3 -ISB assemble_public_overlay.py public-overlay.json \
  1880f47b7bd5fec6040b7318529ce24f334f003fd6e46762b8388c819e9821d9 \
  "$work/original" "$old/browser_visitor_service" "$old/browser_visitor_service/public" \
  "$old/browser_visitor_field"
python3 -ISB renewal_review/check_build.py "$work/original"
python3 -ISB renewal_review/check_checkpoint_build.py "$work/original" \
  "$RC5_CHECKOUT/research/genesis_test/browser_visitor_service/community_window.py"
python3 -ISB renewal_review/build_candidate.py "$work/original" "$work/build"
python3 -ISB renewal_review/check_derived.py "$(git rev-parse --show-toplevel)" "$work/build"
python3 -IB renewal_review/check_checkpoint_overlay.py "$work/build" "$PWD" \
  "$PWD/../browser_visitor_field/payment_seat_mount.py"
```

The last two checks inspect all nine candidate checksums in eight LIGHT
workflows, rebuild the five dependent packages, and run seven checkpoint
tests against the assembled overlay. Use the installed RC5 TEST wheel for
the last command. This checks local behavior only.

Les deux dernières commandes vérifient les neuf empreintes attendues
dans les huit flux LIGHT, reconstruisent les cinq ensembles qui en dépendent
et exécutent sept tests sur les fichiers assemblés. La dernière commande
utilise la distribution RC5 TEST installée. Ces essais sont locaux.

Expected SHA-256 of `candidate.json` / Empreinte attendue  
`d9ce1f50cb61c048bb8f28f35acbd64fc2c3fa62d0915e0514c1a891ed5c1d54`

The build checks all inputs and outputs and refuses overwrites. It writes
the inactive manifest last. It preserves the original release pins. The
review manifest grants no authority and is deliberately outside the original
launcher. Never substitute it for a signed deployment.

Le programme vérifie tous les fichiers, refuse les écrasements et produit
le manifeste inactif en dernier. Les empreintes d’origine restent intactes.
Ce manifeste de contrôle ne remplace jamais un déploiement authentifié.

### Disposable ledger and browser / Registre et navigateur de test

Use only the public `site/community` directory from the historical continuity
kit. Do not place operator data under the test path. The runtime inventory
must hash to `28127a09e839495dc194dc3f56b635df5aae52c7eeab5077d8125891ec00aa72`.
The browser compatibility run uses the earlier reader with SHA-256
`cbe7f9f46f4f5d1060e971c5b3e07770a73a2bc58754cd63344af3032d59e7f3`.
It cannot qualify the private template or the final public site. Browser
tests need Playwright, Chromium, OpenSSL and NSS certutil. They use a local
IPv4 SAN and temporary browser trust store. No public requests or accounts.

Utilisez uniquement le répertoire public du dossier de continuité. Les
empreintes imposées sont indiquées ci-dessus. Les essais utilisent une
autorité temporaire dans un profil isolé, une adresse locale et un lecteur
antérieur. Ils ne qualifient ni le modèle privé ni le site public définitif.

```sh
python3 -IB renewal_review/check_publication.py "$work/build" "$SITE"
python3 -IB renewal_review/check_wallet.py "$work/build" "$SITE"
python3 -ISB renewal_review/check_cold.py "$work/build" "$SITE"
CHROMIUM="$BROWSER_PATH" python3 -IB renewal_review/browser_lab.py "$work/build" "$SITE"
```

The first test reproduces the original refusal and verifies the refreshed
proof against the native reader. The second uses the pinned JavaScript
wallet in Node.js, native Python replay and both language paths for H5
and H7 receipts. The third closes the producer before a new interpreter
replays public history and checks H5–H7 receipt digests, the 25 TEST grant,
the 7 TEST payment and all 10,000 TEST. It restores no signing state.

The last test runs the wallet and WebAssembly reader in Chromium, without
a native-host fallback. It compares the French and English registration
receipt to the native H6 record and checks 9 TEST immediately after H7
verification and after reopening. All tests use disposable accounts and
four local validator identities. The browser makes HTTPS requests to the
loopback adapter. The reader retrieves the feed and content-addressed objects,
checks their IDs and replays them. Both operations pass through the measured
HTTP and relay handlers. The controller exchange, four acceptance files and
internal frame transport are simulated. The pinned production origin and the
operator’s archive are never used. The final check refuses reads after STOP.

Le premier essai reproduit le refus et valide la nouvelle preuve avec le
lecteur natif. Le deuxième emploie le portefeuille JavaScript sous Node.js
et la relecture Python pour vérifier les reçus des blocs 5 et 7 dans les
deux langues. Le troisième ferme le processus d’origine avant de reconstituer
l’historique public dans un nouveau processus. Il vérifie les trois reçus
et les 10 000 TEST. Il ne restaure aucune autorité de signature.

Le dernier essai exécute le portefeuille et le lecteur WebAssembly dans
Chromium. Il compare les reçus du versement dans les deux langues au bloc 6
et vérifie le solde de 9 TEST dès la vérification du bloc 7 et à la réouverture.
Le navigateur récupère le flux et les objets par HTTPS sur la boucle locale,
vérifie leurs identifiants et les rejoue. Les deux opérations utilisent les
gestionnaires HTTP et le relais mesurés. Les quatre fichiers d’acceptation,
les échanges avec le contrôleur et le transport interne sont simulés. Les
comptes et les validateurs sont jetables. L’essai confirme que l’arrêt
interdit toute lecture ultérieure.

### Chromium on a small host / Chromium avec mémoire limitée

Earlier renderer exits coincided with host memory pressure. The following
local wrapper limits compilation concurrency and memory. The worker and
TLS checks stay enabled. Use an isolated browser executable you trust.
The executable used here was Chromium 152.0.7977.0, SHA-256
`0144b4a0f456005a8185bb6a4629e909c8dd1f162b557364aaf5f1b12d4c1dc6`.

Des arrêts du moteur de rendu ont coïncidé avec une pression sur la mémoire.
Le lanceur ci-dessous limite la mémoire et la compilation en parallèle.
Il conserve les contrôles TLS et la vérification WebAssembly. Utilisez un
exécutable Chromium isolé de confiance.

```sh
export TEST_CHROMIUM="$BROWSER_PATH"
export MALLOC_ARENA_MAX=2 MALLOC_TRIM_THRESHOLD_=32768
export NODE_OPTIONS='--max-old-space-size=96 --max-semi-space-size=2'
cat > "$work/chromium-light" <<'SH'
#!/bin/sh
set -eu
exec "$TEST_CHROMIUM" "$@" --js-flags="--wasm-num-compilation-tasks=1 --optimize-for-size --max-semi-space-size=2 --max-old-space-size=160" --disk-cache-size=1048576 --media-cache-size=1048576
SH
chmod 700 "$work/chromium-light"
CHROMIUM="$work/chromium-light" python3 -IB renewal_review/browser_lab.py "$work/build" "$SITE"
```

### Release boundary / Conditions de diffusion

For the actual pinned public files, run `review.py` from an empty working
directory containing only the matching `verify.js` and `entrance.mjs`.
Then run `node /absolute/path/to/renewal_review/check.mjs` there. The CLI
refuses other source bytes. Rebuild the complete deployment, including both
pages and their integrity hashes. Require the correct release checks, custody
and restore evidence, automatic STOP, four journals, current witnesses,
independent HTTPS and returning-wallet verification. Reconcile the original
request against certified history and signer records before any grant.

Avec les deux fichiers publics d’origine authentifiés, exécutez `review.py`
et `check.mjs` dans un dossier réservé à cet effet. Reconstituez et
authentifiez l’ensemble, y compris les deux pages et leurs empreintes.
Vérifiez la garde, la restauration, l’arrêt automatique, les quatre journaux,
les témoins, HTTPS et le retour au portefeuille. Rapprochez la demande
initiale du registre certifié et du journal du signataire avant tout versement.

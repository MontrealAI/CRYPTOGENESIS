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

## Reproduction / Reproduction locale

Use a clean checkout, Linux, Python 3.12, OpenSSL 3.5 with its shared library
and Node.js 24. Use the original public source tree at
`2fff632ab8285651b07803c7ee37fee37e22c1f8` for the 37 historical inputs.
The current checkout supplies the five pinned revisions. Both source trees
are read-only inputs. Use absolute paths and a new private output location.

Utilisez une copie propre, les versions indiquées et les 37 fichiers de
l’arborescence historique. La version courante fournit les cinq correctifs.
Conservez les deux sources intactes. Utilisez des chemins absolus et un
nouveau dossier privé.

```sh
cd research/genesis_test/browser_visitor_service
python3 -B test_public_tls_identity.py
python3 -B -m unittest -v test_ipv4_handoff test_edge_handoff renewal_review.test_saved_floor
umask 077
work=$(mktemp -d)
old="$HISTORICAL_CHECKOUT/research/genesis_test"
python3 -ISB assemble_public_overlay.py public-overlay.json \
  1880f47b7bd5fec6040b7318529ce24f334f003fd6e46762b8388c819e9821d9 \
  "$work/original" "$old/browser_visitor_service" "$old/browser_visitor_service/public" \
  "$old/browser_visitor_field"
python3 -ISB renewal_review/check_build.py "$work/original"
python3 -ISB renewal_review/build_candidate.py "$work/original" "$work/build"
```

Expected SHA-256 of `candidate.json` / Empreinte attendue  
`caf4853bbe9ea9d236f42c28f2bef7b98d0b5ddfdf4477e946537e1cfa829f49`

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
CHROMIUM="$BROWSER_PATH" python3 -IB renewal_review/browser_lab.py "$work/build" "$SITE"
```

The first test reproduces the original refusal and verifies the refreshed
proof against the native reader. The second uses the pinned JavaScript
wallet in Node.js, native Python replay and both language paths for H5
and H7 receipts. The last test requires independent WebAssembly replay
in Chromium. It has no native-host fallback. The local Chromium renderer
exited before completing this test. Browser qualification remains open.
All three use local transport, disposable accounts and a four-seat fixture.

Le premier essai reproduit le refus et valide la nouvelle preuve avec le
lecteur natif. Le deuxième emploie le portefeuille JavaScript sous Node.js
et la relecture Python pour vérifier les reçus des blocs 5 et 7 dans les
deux langues. Le dernier exige la vérification WebAssembly dans Chromium.
Le navigateur local s’est arrêté avant la fin. Cette qualification reste
ouverte. Les essais utilisent des comptes jetables et quatre validateurs
de test sur une seule machine.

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

# Community TEST 00001 · H5 review / Examen du bloc 5

**Offline integration candidate. HOLD.** This branch combines the #345 default
TLS identity check with the #346 and #347 reader on the #361 line. It does
not install a listener, change a live wallet or authorize a payment.

**Candidat hors ligne. Activation suspendue.** Cette branche réunit le contrôle
TLS de #345 et le lecteur de #346 et #347 sur la branche de #361. Elle ne
modifie ni le serveur actif ni les portefeuilles. Aucun paiement n’est autorisé.

## English

The reader used to accept a matching content reference before comparing
the saved version, block and issuance time. It also treated a versioned
entry with a known legacy link as a two-field legacy entry. The regression
reproduced seven contradictory or malformed records accepted by that logic.
This finding does not establish the cause of any particular user's failure.

The changed reader checks the verified replay result before updating storage.
A two-field legacy record still requires the same reference or an audited H5
migration to a strictly newer statement for the pinned block. For a version 2
record the tip must match. Identical references require the same issuance time.
A changed reference requires a later issuance time. Known H5 references must
also match their recorded issuance. Unrecognized legacy changes remain on hold.
Do not delete wallet data, edit local storage or retry an unresolved grant.

The measured controller must invoke `community_https.serve_pinned_ipv4` with
the existing prebound socket, approved application, protection callback and
unchanged UTC stop. Supply the chain and key paths through the existing TLS
custodian. The exact origin and lowercase DER leaf SHA-256 must come from an
independently reviewed deployment, never a visitor or the certificate under
test. The entry point owns the socket. It closes on refusal and hands the
verified context itself to the ordinary server after a second lease check.
The existing direct server API remains unchanged. A deployment must explicitly
select the new entry point. Do not restart a detached gateway.

## Français

Le lecteur acceptait une référence identique avant de comparer la version,
le bloc et l’heure d’émission enregistrés. Il pouvait aussi confondre une
entrée versionnée et une ancienne référence connue. Sept entrées incohérentes
ou mal formées ont reproduit ces défauts. Leur rôle dans un incident précis
chez un visiteur demeure inconnu.

Après vérification native, une ancienne entrée à deux champs doit conserver la même
référence ou passer à une attestation plus récente du même bloc 5 à partir
d’une référence contrôlée. La version 2 exige le même bloc, la même émission
pour une référence identique et une émission plus récente en cas de changement.
Les références historiques connues sont également comparées aux dates attestées.
En cas de divergence, conserver le portefeuille et le marqueur de demande.
Ne pas redemander les TEST.

Le contrôleur authentifié doit appeler explicitement `serve_pinned_ipv4`
avec le socket déjà réservé, l’application autorisée, la protection existante
et la même échéance UTC. Le dépositaire TLS conserve ses fichiers. L’origine
et l’empreinte SHA-256 du certificat DER doivent provenir d’un déploiement
vérifié de manière indépendante. Le contrôle TLS vérifie le certificat
présenté par défaut. Après une deuxième vérification de la période autorisée,
il transmet ce même contexte au serveur. Le socket est fermé en cas de refus.
L’ancienne interface reste disponible. Ne pas redémarrer la passerelle seule.

## Local reproduction / Vérification locale

From the repository root on Linux with Python 3.12, OpenSSL 3.5 and Node.js 24.
Depuis la racine du dépôt sous Linux avec ces mêmes versions.

```sh
cd research/genesis_test/browser_visitor_service
python3 -B test_public_tls_identity.py
python3 -B -m unittest -v test_ipv4_handoff renewal_review.test_saved_floor
```

The tests use temporary certificates, real in-memory handshakes, a simulated
server handoff and extracted JavaScript. They cannot prove public trust, asset
integrity or current history. For a release, use a clean directory with the
original pinned verify.js and entrance.mjs, run review.py and check.mjs,
then rebuild and authenticate all browser asset pins. Check EN and FR from
outside, the same returning wallet before and after an authenticated renewal,
the STOP deadline and all four validator journals. Keep the sponsor on hold
until the original request is conclusively reconciled.

Les tests emploient des certificats temporaires, de vrais échanges TLS en mémoire,
une remise simulée au serveur et du JavaScript extrait. Avant diffusion, vérifier
les fichiers d’origine dans un dossier vierge avec review.py et check.mjs.
Recalculer et authentifier les empreintes des ressources. Vérifier de l’extérieur
les deux langues et le même portefeuille avant et après renouvellement,
l’arrêt automatique et les quatre journaux. Le versement reste suspendu jusqu’au
rapprochement définitif de la demande initiale.

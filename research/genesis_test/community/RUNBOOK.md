# SOVEREIGN Ω · Ubuntu x86-64 · TEST wallet adapter

**Private staging only. No public service is authorized.** Valueless TEST. No rewards, SOV conversion, validator enrollment or release action. The installer has no listener, host configuration, key generation or network access. Neither the #195 nor #196 volume can be used with this adapter. Never proxy a lab port.

## Verify and install

Dotty stages on a new, isolated guest at no incremental cost. Keep host mounts, login agents, production state, personal wallets and real assets outside it. Require Linux x86-64, CPython 3.12 with venv, libsodium, OpenSSL 3.5 or newer, Bash and coreutils. Use only the approved protected paths. Compare the whole ZIP against the independently supplied SHA-256 before extraction. In a new private directory, as a dedicated unprivileged installation owner.

```bash
umask 077
sha256sum -c KIT.sha256
bash install-linux
```

Install in its final path. The installer verifies the wheel identity, the pinned h11 sources and an archived seven-block history at its historical time. This opens no service. The administrator must give the service accounts read and execute access to the installed code and interpreter only, with no write access. No key or state files belong in the package. Set PY to the absolute installed env/bin/python. Paths below are placeholders for private records, never credentials on a command line.

## Private input and binding

Use one confirmed, separate TEST genesis and independently distributed profile pin, issuer policy SHA-256 and first checkpoint SHA-256. App, runtime, API and Pages origin are bound once. Keep site and gateway distinct, canonical HTTPS origins without paths or default port suffix. Do not accept an origin or checkpoint from the public relay. Never reinitialize when resuming.

1. **Native service.** Validators remain on private authenticated transport. The enrolled intake process runs under the owner of its private native mailbox. Launch the installed `qualification.intake_bridge` with `--role-directory`, absolute `--socket` and `--relay-uid` for the worker only. Keep signing and control interfaces separate. No public peer ports. The kit provisions no chain, signers, witness secrets or approved DNS.
2. **Publisher.** A separate read-only observer obtains the common profile.json, full native seal-1.json through seal-N.json, original signed 1.json through N.json and a fresh signed head.json. Require a stable snapshot and an independently authenticated head digest. The publisher has no keys. Use a dedicated output directory owned by the publisher with setgid and worker read access (2750). Run the command below on each complete update, including idle renewals. Replacement of head.json is last. Keep previous inputs. Each checkpoint digest is SHA-256 of canonical JSON without a trailing newline.
3. **Worker.** Dedicated UID, new mode-0700 private storage, mode-0600 sponsor and issuer TEST wallets outside that volume. Require an explicitly reviewed daily grant allowance between 1 and 10,000. Every successful reservation costs the sponsor 100 TEST plus a 14 TEST fee. The daily counter is durable by UTC day. Payouts also require available TEST balances. There is no issuance or automatic refill. Stop intake before depletion. Lost acknowledgments use the identical signed request.
4. **HTTPS edge.** Fourth UID and a separate runtime directory for each socket. Restrict each parent to its owner plus the adjacent client group (2710 with setgid). Sockets use 0660 and Linux peer UID checks. Recreate the directories via the supervisor after shutdown. Never delete a live socket. The TLS account gets the certificate, key, public binding, code and worker socket only. The API accepts HTTP/1.1 over TLS 1.2+ and the exact permitted browser origin. It has no wallet, node or admin access.

```bash
"$PY" -IB community/publish.py "$SOURCE" "$PROFILE_PIN" "$FIRST_SHA" "$HEAD_SHA" --feed "$FEED"

# Once, as the worker. Verify and retain the printed binding hash separately.
"$PY" -IB community/worker.py bind --feed "$FEED" --profile-pin "$PROFILE_PIN" \
  --anchor-sha256 "$FIRST_SHA" --issuer-sha256 "$ISSUER_SHA" --site "$SITE_ORIGIN" \
  --gateway "$API_ORIGIN" --grants-per-day "$DAILY" --js "$PWD/app.js" --out "$NEW_BINDING"

common=(--feed "$FEED" --binding "$NEW_BINDING/binding.json" --binding-sha256 "$BINDING_SHA" \
        --keys "$FAUCET_KEYS" --state "$STATE")
"$PY" -IB community/worker.py init "${common[@]}"
"$PY" -IB community/worker.py serve "${common[@]}" --socket "$WORKER_SOCKET" \
  --intake "$INTAKE_SOCKET" --edge-uid "$EDGE_UID" --intake-uid "$INTAKE_UID"

# Only via a service manager supplying one listening socket as FD 3.
# Stage on loopback only. The edge gets a read-only copy of binding.json.
"$PY" -IB community/edge.py --binding "$EDGE_BINDING" --binding-sha256 "$BINDING_SHA" \
  --cert "$TLS_FULLCHAIN" --key "$TLS_KEY" --worker "$WORKER_SOCKET" --worker-uid "$WORKER_UID"
```

Only the files in static/ can be considered for a subsequent approved Pages publication. Never publish private storage, the binding directory, certificates or backup paths. Do not expose the workstation. A public hostname, listener, operator and cost envelope need an explicit deployment record before external qualification.

## Health, retention and renewal

Compare the resolved origin and certificate chain, hashes of both pages, JS and CSS, GET /profile, /anchor, /head and one original /proof/{transaction-id} against independently accepted records. Check the four private tips, payment ID, balances and fees. Use the keyless publisher command without --feed against the matching signed evidence. A 200 response alone is insufficient. Historical inspection of an expired archived snapshot requires --historical, cannot publish and never asserts current freshness.

Watch the certified height and wall clock, pending queue age, actual completed verifications, payout reservations, failures, disk, transfer, certificate and witness expiry. Keep all blocks, signed statements and seals. Each client rechecks from the bound checkpoint, with a locally retained floor. Browser cost grows with history. Budget for a full initial download, local revalidation and possible cache eviction. Each tab shares a limit of 136 history pages per 61 seconds with other tabs on the same origin for that API. A rate-limited page may wait 61 seconds and repeat once if the signed checkpoint remains fresh. A blocked or expired read cannot establish finality. A saved checkpoint constrains verification but never replaces the ancestry scan. This is a finite qualification. Neither service capacity nor indefinite uptime has been established. Pause before storage or transfer limits. Preserve the chain. Never truncate history or use a reset to restore availability.

Renew witnessed head.json at least 60 seconds before expiry under the same policy, including at an unchanged tip. Signers stay outside these services. An expired head stops proof and intake. Reverify a fresh successor against the old floor and do not rewrite original per-height statements. For TLS rotation verify the new chain, hostname, validity, key pairing, trusted CA and costs privately. Drain and restart only the TLS process on the same service socket. Recheck the served fingerprint, both locales and byte-identical old receipt. Roll back only to a trusted unexpired certificate. Otherwise keep the listener closed.

## Pause, cold backup, restore and shutdown

As worker, create the private PAUSE file. New submissions stop while known retries, queue reconciliation and proof reads continue. Drain pending work and stop clients. Retain the certified tip and the latest journal identity outside the host. Stop the socket unit and edge, then the worker and intake. Verify each writer has stopped. Use the supervisor to stop private peers only under their own custody procedures. Back up the immutable witness source and feed, deployment pins, TLS material and faucet keys separately under their respective owners. The following command copies only worker state. Both source and destination parents must be private. Use absolute paths and encrypted destinations.

```bash
touch "$STATE/PAUSE"
# After drain and shutdown
"$PY" -IB community/volume.py backup "$STATE" "$COLD" "$BINDING_SHA" "$TIP"
# Store the printed digest off-host. Fence the previous writer.
"$PY" -IB community/volume.py restore "$COLD" "$NEW_STATE" "$BINDING_SHA" "$TIP" --expected "$COLD_SHA"
```

Use only the newest verified consistent backup. A good checksum cannot establish freshness by itself. Stop on any divergence, stale custody record or uncertain outstanding transaction. Do not clone or roll back a validator journal. Recreate the service arguments with STATE set to NEW_STATE and use serve, never init. Keep PAUSE through fresh head verification, journal reconciliation, original receipt comparison and a signer-free replay. Remove PAUSE only after the operator approves resumption. Never publish backup data.

## External acceptance still required

Obtain one consolidated decision in #184. Confirm the exact host, route, accountable operator and C$0 monitoring, transfer, backup and TLS coverage. Verify the actual production certificate and external access. Use a fresh desktop on an outside connection and a physical phone over cellular. Cover EN and FR, local backup and recovery, two addresses, free funding, payment, lost acknowledgment, exact retry, independent receipt, restart and cold restore on that history. No links until this passes. The separately governed five-operator exercise in community/PILOT.md proceeds independently unless the specific deployment decision says otherwise.

## Wallet acceptance on each device

Use the pinned EN and FR pages on the approved origin. Keep the recovery code offline. Save neither a screenshot nor a recording of it. Verify the network identifier before recovering. A new browser has no later checkpoint saved and must explicitly acknowledge recovery from the original pin. The signed request and public verification checkpoint are retained for retry. The browser also stores recent page request times per API to pace history scans across tabs and reloads. A new device needs the original public receipt link for historical verification.

1. Start two new TEST wallets. Confirm send stays unavailable before backup and funding. Claim once per address. If a competing claim has advanced the sponsor, retry the same grant. A fresh quote must still be for the same address and 100 TEST.
2. Verify the complete destination, amount, 9 TEST fee, total and resulting balance. Cancel once and confirm no payment was submitted. Then approve one transfer of 7 TEST from a wallet with 100 TEST. Expect 84 TEST left and a 7 TEST increase for the recipient.
3. If acknowledgement is interrupted, preserve the browser data and use Retry on the original browser. Never issue a second payment to test the first. Verify the original transaction, exact receipt, balances and fee after restart and again after restore. Test an offline read and an expired head. Neither may show a verified result.
4. Open the copied receipt link in a fresh browser with no wallet. Expand the block details, compare the full transaction ID and certified block and check the matching native seals with signer-free replay. Retain only public TEST evidence. Distinguish browser checks from ledger execution.

### Wallet status | État du portefeuille

Page loaded means the client ran. Check status verifies signed history locally on demand.
The UTC time is the witness issue time. Advancement requires two different verified
heights in this tab. A same-height renewal is not advancement. Keep the last known
height visible on failure. A historical receipt cannot establish current uptime.
GET /availability is an advisory report of the intake switch, daily reservations
and sponsor balance. It discloses no counts or addresses. It is unsigned, clears
after 30 seconds and cannot guarantee admission, funding or finality. No polling.
Use a public transaction ID under Verify a receipt without creating a wallet.

La page chargée confirme seulement le démarrage du navigateur. Vérifier l’état
contrôle l’historique signé localement. L’heure UTC est celle de l’attestation.
La progression exige deux hauteurs vérifiées différentes. En cas d’échec, gardez
la dernière hauteur connue. Le distributeur déclare son état pendant 30 secondes.
Ce renseignement non signé ne garantit ni versement ni finalité. Vérifiez un
reçu avec l’identifiant public, sans créer de portefeuille.

The browser stores complete public pages in IndexedDB, scoped to this origin,
path, network profile and original checkpoint. On restart, it rechecks saved
certificates and parent links locally and requests missing pages from either
approved API. The last partial page can be fetched again. Only a fresh, fully
verified head updates the signed floor. If storage is unavailable, a warning
appears and verification can continue online. Never clear wallet data to free
space while a signed payment is pending.

Le navigateur enregistre les pages publiques complètes dans IndexedDB. Après
redémarrage, il vérifie localement les certificats et les liens entre blocs.
Il récupère les pages manquantes auprès de la passerelle autorisée disponible.
Seul un point de contrôle récent et vérifié peut faire avancer le repère signé.
Si le stockage est indisponible, un avertissement apparaît. Ne supprimez pas les
données du portefeuille lorsqu’un paiement signé est en attente.

On a new page load, every saved certificate is verified again. During the
same tab session, completed checks for identical pages may be reused only
when the SHA-384 of the exact page and parent validator roster matches.
A new head and receipt are still verified. Slow devices and browsers that
block workers may take longer. Keep the existing site policy in place.

À chaque chargement, le navigateur vérifie de nouveau les certificats conservés.
Dans le même onglet, il peut réutiliser un résultat si l’empreinte SHA-384 de
la page exacte et du groupe de validateurs précédent concorde. Le contrôle du
reçu et du point de contrôle récent reste obligatoire. Le mode séquentiel peut
être plus lent. Conservez la politique de sécurité du site.

### Take the proof with you | Emportez la preuve

1. Before opening a verifier, authenticate the SHA-256 of **both** static/verify-payment.html
   and static/trust.json against an independently retained record. The operator compares
   them to the assets in the pinned binding and publishes both hashes through a separate
   authenticated channel with the chain, profile and height-one checkpoint. Retain these
   versions across upgrades. Without that record, stop. Never open a verifier supplied
   only by the receipt sender. The template inside the kit is an unbound build input.
2. For a verified transfer, expand **Take the proof with you**. Read the disclosure,
   save the .jsonl file and keep your transaction ID separately. The file includes the
   public ledger prefix. Share it only by choice. Never share a recovery code.
3. Disconnect. Open the authenticated HTML locally in Chromium, choose trust.json and
   the payment. To compare after a handover, verify the same transaction again online,
   save the newer file and select it second, the earlier copy third. Press **Verify offline**.
   Compare the full ID, addresses, amount, fee and checked heights. A historical result
   proves neither a fresh head nor balance accounting. Use the separate native replay.
   If local HTML or workers are unavailable, transfer the files to a supported browser.

1. Avant d’ouvrir le vérificateur, authentifiez séparément les empreintes SHA-256
   de verify-payment.html et de trust.json. L’exploitant les compare aux fichiers
   de référence du déploiement et les publie par une voie authentifiée distincte,
   avec la chaîne, le profil et le premier point de contrôle. Conservez ces versions.
   Sans référence indépendante, arrêtez. N’utilisez jamais le modèle non configuré.
2. Après un paiement vérifié, ouvrez **Emportez la preuve**. Lisez les renseignements
   divulgués, enregistrez le fichier .jsonl et gardez l’identifiant à part. Le fichier
   contient l’historique public. Le partage reste facultatif. Gardez le code secret.
3. Hors connexion, ouvrez le HTML authentifié dans Chromium. Sélectionnez trust.json,
   puis le reçu. Pour comparer après la relève, revérifiez le même paiement en ligne
   et enregistrez une nouvelle copie. Utilisez la nouvelle en deuxième et l’ancienne en
   troisième. Cliquez sur **Vérifier hors ligne**. Comparez l’identifiant complet, les
   adresses, le montant, les frais et les hauteurs. Un succès historique ne confirme
   ni la disponibilité actuelle ni les soldes. Rejouez le registre séparément.

### Two private gateways | Deux passerelles privées

The integrated drill requires a single approved HTTPS **wallet origin** with the same
path, and two independently operated HTTPS **API origins**. No default public values.
Use a fresh binding and fresh private volumes. Do not overwrite a previous deployment.
At bind time add `--alternate "$API_B"` alongside `--gateway "$API_A"`. Authenticate
the first output digest for binding.json and the second for payments.json independently.
Both identify identical static wallet bytes, profile and starting checkpoint. Distribute
only payments.json, the verified software, the alternate’s own TLS configuration and
its authenticated public feed to B. Keep issuer and sponsor custody exclusively on A.
Use separate process users, storage and peer intake on each host. No administrative
interfaces cross the public boundary. No router changes. Rehearse on loopback only.

On B use the same private supervisor and socket layout described above with its own
accounts. Omit --keys. Bind the edge to the same payments.json and B digest. Example
worker arguments after validating the B feed against the original independent pins

```bash
secondary=(--feed "$FEED_B" --binding "$PAYMENTS_BINDING" --binding-sha256 "$B_SHA" --state "$STATE_B")
"$PY" -IB community/worker.py init "${secondary[@]}"
"$PY" -IB community/worker.py serve "${secondary[@]}" --socket "$SOCKET_B" \
  --intake "$INTAKE_B" --edge-uid "$EDGE_B_UID" --intake-uid "$NODE_B_UID"
```

1. Prefund two TEST addresses. Drain outstanding grants. Create PAUSE_GRANTS in A’s
   worker state and verify both /availability reports say paused and both reject /fund
   and /quote. B can never issue grants. PAUSE separately stops new payments.
2. Stop the primary API. Keep the original wallet origin and path. Verify the same
   stored checkpoint on B. A network failure or 502/503/504 can switch a read to B.
   A malformed, stale or conflicting successful response must fail verification.
   No automatic payment resubmission. Use Retry on the original browser with the
   original bytes. If the original grant ID was received, B can prove that grant.
   If the ID never arrived, keep the request pending for A. Never replace the grant.
3. For B backups and restores use the cold procedure above with B’s own digest and
   --payments-only on both commands. Confirm the same receipts, chain and floor
   before resuming. Restore A separately, keep PAUSE_GRANTS, reconcile its original
   durable reservations against certified history and prove single custody. Only the
   authorized operator may unpause A. Reload at the original origin to reselect A.
4. Each API has its own rate counters. Plan for both caps together and bound total
   transfer, disk, TLS and backup costs externally. Stop intake before exhaustion.
   IPFS copies are for recovery of bytes. Never restore wallet secrets at a mirror.
   Local evidence cannot establish independent hosting, route approval or zero overages.

Gardez la même origine Web et le même chemin pour le portefeuille. Configurez deux
API autorisées. A reste l’unique détenteur des clés du distributeur. B utilise
payments.json, son propre flux vérifié et son propre stockage, sans clés du distributeur.
Provisionnez les deux adresses, videz la file et créez PAUSE_GRANTS sur A. Arrêtez A.
Vérifiez le dernier point de contrôle sur B. En cas de réponse perdue, réessayez dans
le navigateur d’origine avec la même transaction. Une demande de TEST sans identifiant
attend le retour de A. Sauvegardez et restaurez B avec --payments-only. Contrôlez les
reçus et le registre avant la reprise. Seul l’exploitant autorisé réactive A après
rapprochement des réservations. N’entrez jamais de code de récupération sur un miroir.

### Community observer · Observateur communautaire

The verified publisher now copies each public seal before updating the head.
GET /round/N returns the original witness checkpoint and full consensus seal
for one certified height. A reader must verify both against its own profile,
first checkpoint, retained floor and prior roster. Keep the publisher source,
issuer, signer, storage and control interfaces private. Only approved hosts
may serve this API. Recheck byte and request budgets with catch-up traffic.
A relay can expose the same read routes from an independent verified feed.
Use a fresh isolated staging volume for this revision. Retain earlier bindings.

Le lecteur vérifie chaque bloc, les votes et les attestations selon ses propres
empreintes. Ne publiez jamais le répertoire de travail des validateurs.
Conservez la même origine Web pour le portefeuille. Une copie IPFS ne reçoit
ni son historique local ni ses opérations en attente.

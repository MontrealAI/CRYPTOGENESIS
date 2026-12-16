# Join TESTnet · Rejoindre le réseau TEST

## English

Check the exact Linux x86-64 ZIP digest against the independent distribution record.
Extract to a fresh private directory. Run `bash node install` and `bash node shortcut`
once as an ordinary user, then open **SOVEREIGN TEST Observer**. The package uses
CPython 3.12 with venv, OpenSSL 3.5 or later, libsodium and a local browser.
A commissioned package shows **Join TESTnet**. Click once. Leave the browser closed
if you like. Reopen the same shortcut to inspect the last checked block, its expiry,
the roster and the status of each path. A blank staging package offers **Verify
offline** only. A historical demo never switches itself to a connected installation.
Use a separate account or fresh observer home for the commissioned package.

The console polls while Join verifies history. Keep the browser open to follow progress.
After a rate limit, the observer tries an equally current approved route or waits
one minute and retries the same numbered round once. A short remaining window,
expired evidence or unavailable proof stops the attempt. No partial chain is admitted.

A systemd user service starts with the user manager. On a normal desktop this may
require login. For unattended startup the site administrator must already have
enabled a persistent user manager. Containers without systemd require a supervisor
to run `bash node resume`. Confirm a real power cycle before claiming reboot recovery.
Stop and Start control reconnection. Stopping the observer leaves Gateway separate.
Disable that role explicitly. This installation has no signing, voting or faucet role.

## Français

Comparez l’empreinte du ZIP Linux x86-64 au registre indépendant. Décompressez-le
dans un nouveau dossier privé. Avec un compte ordinaire, lancez une fois
`bash node install` puis `bash node shortcut`. Ouvrez **Observateur SOVEREIGN TEST**.
Prérequis locaux — CPython 3.12 avec venv, OpenSSL 3.5 ou plus, libsodium et navigateur.

Dans une trousse autorisée, choisissez **Rejoindre le réseau TEST**. Vous pouvez
fermer l’onglet. Rouvrez le raccourci pour confirmer la hauteur, l’échéance et
les sources vérifiées. La trousse de préparation offre uniquement **Vérifier hors
ligne**. Ne remplacez jamais les données précédentes. Utilisez un dossier séparé.
La console affiche la vérification pendant la connexion. Si une limite est atteinte,
l’observateur tente une autre route approuvée à la même hauteur ou attend une minute
avant de redemander le même bloc une fois. Si le délai restant est trop court ou
la preuve périmée ou indisponible, la tentative échoue sans accepter de chaîne partielle.
Le service repart au démarrage du gestionnaire systemd de l’utilisateur, parfois à
la connexion. Un redémarrage sans connexion exige un gestionnaire persistant déjà
autorisé. Vérifiez-le sur chaque ordinateur. Aucune signature, aucun vote.
Désactivez la passerelle séparément.

## Commissioned build · préparation réservée aux responsables

Only the packager receives the independently authenticated network record and
its separate SHA-256. The public projection is part of the authenticated ZIP.
Do not include private host records, credentials, signing material or sponsor state.
Using the installed interpreter and approved inputs, run
`"$PY" -IB pack.py WHEELS OUTPUT.zip --network PUBLIC.json --network-sha256 PIN`.
Publish the resulting exact digest and its approved scope separately. Do not
edit a kit in place. No real configuration or deployment approval is supplied here.

The JSON object contains exactly the following fields.

| Field | Subject |
|---|---|
| schema | omega-observer-test-v1 |
| chain, profile | Expected native chain ID and wallet profile pin, including witness policy |
| first | SHA-256 of canonical original checkpoint 1 |
| floor_height, floor_sha256 | Pre-disruption height and SHA-256 of its canonical numbered checkpoint, before any renewal |
| decision, expires | Independent decision commitment and Unix expiration in seconds |
| paths | Distinct approved HTTPS origins, each with origin, kind (peer or relay) and operator (separate public commitment) |

Require separately administered direct and relay endpoints. The address list has
no power to replace the chain, witness policy or floor. Operator hashes cannot
establish real independence. Each peer or relay needs the reviewed r11 read API
on a current, independently maintained publisher feed. No redirects, snapshots
or native validator connections. Verify a fresh signed head, the complete prefix,
each consensus round, every authority change and the retained boundary locally.
Only after a successful cold replay does a new directory become visible. A
conflicting signed history requires reconciliation. Check every return from
backup against a separately retained current floor. Policy changes require
an explicitly reviewed migration. Keep all retained originals.

To reproduce the joined local exercise use the two exact source trees and
installed packages. Generate the driver with `python3 test_join.py PATH_TO_R11/test_hybrid.py DRIVER.py`.
Set APP to the installed r11 app.js, OBSERVER to the installed NODE root,
CHROMIUM to a compatible Chromium executable and PYTHONPATH to the r11 community
source and its installed packages. In a disposable non-root Linux environment with
Playwright run `python3 DRIVER.py NEW_PRIVATE_OUTPUT`. The loopback-only socket-pair
fixture can use TEST_SOCKETPAIR=1 when filesystem Unix sockets are unavailable.
This is a single-admin test with synthetic witness and transport identities.
No independent operation or outside journey follows from it.

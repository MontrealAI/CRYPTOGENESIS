# SOVEREIGN Ω NODE ∞ · Private TEST operator build

Unsigned Linux x86-64 review only. Keep the archive private. Never install it
over an existing NODE. No access to live balances, payment submission, signing
seats, system services, DNS or an external bootstrap is required.

## Desktop

Extract to a new private directory on a compatible Linux x86-64 desktop.
Open HELP.html for English and French instructions. Run the named executable
from the file manager where supported. The bundle includes Node 24.24.0,
Helia 7.2.1 and the verifier worker. Requires a compatible glibc, libstdc++,
coreutils, flock, xdg-open and a browser with workers and WebAssembly.
Only a disposable Linux extraction and Chromium have been exercised.
Some file managers require choosing Run or using a terminal.

- **Open** verifies the 21 packaged blocks, writes a private offline reader
  and asks the browser to open it. It does not pin or announce anything.
- **Preserve** adds the fixed set to a private Helia store, reopens it in
  another process and verifies each block before writing the reader.
- **Recover** requires only the installed program and that store. It will
  not silently fall back to the original blocks. Select Verify in the browser
  to run native historical settlement checks. Never infer finality from a CID.

The three actions serialize through a directory lock. A failed build cannot
replace the last complete reader. Old pages are historical snapshots. The
private folder ~/.sovereign-omega-historical-test-v1 holds pins and reader.html.
Close the browser and stop any authorized hosts before removal. Remove the
extracted program independently. Retain a verified backup before removing
the dedicated profile. Trial accounting belongs outside both directories.
There is no startup service or background advertising.

## Operator roles · disabled by default

The operator APIs are separate from the desktop controls. Do not activate
them without an approved host, authenticated build, private admission,
independent ingress cutoff, metering and explicit scope. An operator must
control the deployment. A JavaScript callback is not a trusted authority
by itself. Run the roles in separate unprivileged processes and directories.
Never place private host material in the reader or share the profile directly.

**Read-only HTTPS gateway.** gateway.py provides create_gateway and
supervise_gateway. It loads Helia in offline mode under the desktop lock
and uses the #252 private admission and #253 reader. Requires Python 3.12
and aiohttp 3.14.5 on the operator host. Pass the dedicated profile, existing
absolute quota path, hostname, independently authenticated response pins,
private local address and witness addresses, approved UTC nanosecond pair
and bounded async attach(app) and withdraw() callbacks. Only the supervisor
is for deployment. The existing TLS host owns admission and certificates.
The two static paths and nine proofs are the entire allowed inventory. No
wallet or transaction API. Share the original 36 reads / 36 MiB proof budget,
128 MiB static budget and maximum 30 minutes. No rearming. Persist stop,
withdraw route, close existing sessions and confirm refusal independently.

**Circuit Relay v2.** relay.mjs exports createRelay (stopped) and
superviseRelay (explicit operator lifecycle). The policy has one private
IPv4 address, nonprivileged TCP port, two to eight exact {id,ip} peer pairs,
an AbortSignal, synchronous allowed() and async reserve(bytes,source,destination).
The host must authenticate the roster and approval, enforce durable expiry
and stop independently, and atomically precharge a separate 4 MiB for
each allowed circuit. It must refuse an unavailable ledger. Never debit
the historical proof budget for opaque relay traffic. Use independent hard
host limits for framing, failed requests, storage and all unmetered costs.
Noise and Yamux carry peer traffic. By default there are no outbound dials, bootstrap or automatic
discovery. Each new process gets an ephemeral transport identity. Reconfirm
that identity before admission. No validator authority. Reservations last
up to 120 seconds per grant and circuits up to 60 seconds. No shared public
relay. Emergency stop must revoke allowed(), abort the signal, withdraw
ingress and independently check closure. No automatic field start is shipped.

## Reproduction

Build from the bridge/product directory with Python 3.12. Supply the
extracted 0.2.0 TEST mirror package root, #253 private transfer ZIP,
upstream Node v24.24.0 LICENSE, #253 preserve-reader.mjs and a new output.
The builder checks input pins, including the base package inventory. Review
the source and authenticate the archive independently before execution.
The manifest is a consistency check. It cannot authenticate itself.

~~~sh
python -IB assemble.py "$BASE" "$ZIP" "$LICENSE" ../../../mesh/passage/retention/preserve-reader.mjs "$VENDOR" "$OUTPUT"
~~~

In a fresh extracted bundle with a disposable HOME, run Open, Preserve and
Recover with --check to suppress browser launch. Move the blocks folder
outside the bundle after Preserve and verify Recover without the source.
Run the following from the extracted program directory.

~~~sh
./node check-relay.mjs
python -IB check_gateway.py "$HOME/.sovereign-omega-historical-test-v1"
python -IB browser_check.py "$CHROMIUM" "$HOME/.sovereign-omega-historical-test-v1/reader.html"
~~~

The relay test uses in-memory stream pairs, a seeded reservation, simulated
connections and the real HOP/STOP implementation. The gateway check uses
synthetic request metadata, a temporary meter and sends one proof response
through the relay test by local pipe. These checks do not establish actual
TLS, Noise, NAT traversal, reservation negotiation, independent operators,
iPhone compatibility, a live payment path or public availability.

## Rôles d’exploitation

Version privée non signée. Le lecteur, la conservation et la restauration
fonctionnent hors ligne. Les fonctions de relais et de passerelle sont
désactivées par défaut et nécessitent un hébergement autorisé. La passerelle
en lecture seule fournit deux fichiers et neuf preuves historiques. Le relais
privé ne vote pas et ne certifie aucun paiement. Conserver les compteurs et
l’échéance hors du dossier de l’application. Après un arrêt, retirer l’accès
et confirmer la fermeture depuis les réseaux autorisés. Aucun accès public.

## Prepare · Préparer

Run Prepare in the extracted program directory or open SETUP.html.
Select either or both roles. Enter only approved local addresses and public
peer IDs separated from the corresponding IPv4 address by a space. Save
roles.json privately beside Prepare. The browser creates a draft. Prepare
validates the actual libp2p IDs and creates a stopped relay. For the gateway
it loads the nine proofs and two assets from the local Helia store and
constructs the detached reader. Instances are discarded on exit. Only the
profile and the review result identified by digest persist. Do not rely on stale
reports. Keep the entire extracted folder private after setup.

The program needs system Python 3.12 and the gateway requires aiohttp.
The host can use roles.read_profile(path) to load the validated settings
and digest. Compare the digest against independent approval before supplying
the relay fields to superviseRelay and gateway fields to supervise_gateway.
The host separately supplies all required callbacks, exact window, admission,
quota and stop controls. Never interpret a profile as permission to activate.

## Start and stop · Démarrer et arrêter

The operator APIs require a separately authorized host. Prepare still never
activates a service. Read roles.json through roles.read_profile and compare
the digest with the approved one. The independent operator must approve
the exact private host, peer roster, transport identity, seed ports, release,
network budget and expiry. A saved settings file cannot grant access.

* gateway.start_gateway takes the #252 existing state, authenticated app
  pins, interval, private Helia profile, approved_digest, dedicated pre-bound
  non-listening TCP socket on private port 443, trusted server SSL context,
  asyncio ready event and async withdraw callback. The operator retains
  responsibility for closing a rejected socket and enforcing the external
  cutoff. gateway.stop_gateway(state) persists the emergency stop. Confirm
  withdrawal independently. Do not create a new database on restart.
* mesh.startRelayProfile takes a trusted approval object. Supply digest,
  dedicated libp2p identity (never a validator key), seeds as approved
  {id,port} entries from the roster, allowed(), reserve(), AbortSignal
  as signal and hasReader() returning true only after verified local
  recovery. The host must implement the durable authorization window and
  ledger. Use the returned stop() on revocation and close ingress. A
  relay-only profile can suppress announcements by returning false.
* Bootstrap dials only roster-bound seeds. A ten-second timer attempts
  reconnection. Signed GossipSub messages announce availability of the
  pinned historical reader. candidates() returns recent hints only, never
  a trusted payment, balance, height, reachability proof or browser URL.
  No multicast, public discovery or automatic enrollment.

Pour démarrer, l’opérateur doit disposer d’une autorisation distincte,
d’un profil validé et de limites persistantes. Les annonces signées
signalent une copie possible du lecteur. Vérifier les preuves dans le
navigateur. En cas de révocation, arrêter les deux rôles et vérifier la
fermeture sur chaque réseau autorisé.

VENDOR contains gossip/ with the 32 JS/CJS files from the reviewed mesh
.vendor distribution, plus GOSSIPSUB-LICENSE and DENQUE-LICENSE at its root.
The builder checks the sorted digest list. Run ./node check-mesh.mjs and
python -IB check-start.py in the extracted package. The former substitutes
paired byte streams for TCP. The latter mocks TLS socket attachment. Neither
binds a listener or proves field service.

## Bounded relay / Relais limité

Run `./node check-window.mjs` offline. On an independently approved Linux
host, use an absolute path in an existing 0700 directory on persistent local
storage under the dedicated non-root operator. Keep this file outside the
software directory. Use one fixed path per approval. Never restore an older
counter, delete it on upgrade or recreate missing state during restart.

The operator supplies limits = {digest, start, end, bytes}. Use the approved
lowercase SHA-256 of roles.json, absolute UTC milliseconds (maximum 30 minutes
for this private trial) and a positive multiple of 4194304 bytes. Initialize
exactly once with relayWindow(file, limits, {initialize:true}).close().
After independent approval, call await startMeteredRelay(file, limits, approval)
with the same host policy as startRelayProfile. Keep the returned handle.
Reopen unchanged state after a crash. Each circuit spends 4 MiB before
forwarding, even on failure. Track TCP, discovery and total traffic separately.
An independent clock, network cutoff and storage limits remain required.

Emergency stop: withdraw ingress immediately, call await handle.stop() and
gateway.stop_gateway(state) for any enabled reader. If the controller is gone,
open relayWindow(file, limits), call stop() then close(). Confirm listener
closure and refused reconnects independently. Keep ingress closed if a stop
fails. A stopped trial cannot resume. Preserve the database and Helia store.

Exécuter `./node check-window.mjs` hors ligne. Conserver la base de données
dans un répertoire privé persistant, hors du logiciel. Chaque circuit débite
4 Mio à l’avance. Limiter séparément le trafic total. Après une panne, garder
le même profil, la même base et la même échéance. En cas d’urgence, fermer
les accès réseau, appeler les fonctions d’arrêt ci-dessus et vérifier le refus
de toute reconnexion. Ne jamais recréer la base pour rouvrir un essai arrêté.

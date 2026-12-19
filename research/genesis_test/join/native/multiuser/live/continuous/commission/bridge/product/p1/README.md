# NODE P1 · Private TEST transport

Candidate on top of #262. This isolates a two-peer native archive feed from
the multi-peer relay. Only explicit tunnel mode accepts 127.0.0.1 with one
pinned peer. It omits the relay service. Neither libp2p port leaves loopback.
The normal private relay still requires at least two peers. No implicit start.

The staged Linux x86-64 candidate expects CPython 3.12 on PATH and GNU/Linux
coreutils, flock and glibc 2.38 or later. The private distribution includes
Node 24.24.0, Wasmtime 51.0.0, OpenSSL 3.5.10, libsodium and Python packages.
The install and nodectl files operate at the package root, worker in bin.
app contains the Node modules, JS files, bridge and native adapter tests.
src retains the repository layout for Python source and the public h13 fixture.
No private archive, validator key, transport state or SSH credential is shipped.
Keep the assembly private. The review branch is not a replacement for that
distribution or for independently authenticating its provenance.

## Qualification

1. In a clean non-root account run bash install. It checks FILES.sha256,
   executes isolated tests through h13 and installs under ~/.local/opt.
   Repeating install requires an identical inventory. No boot service is set.
2. Use distinct private accounts for source and observer. Run nodectl enroll
   once on each and authenticate the two public peer IDs separately. Place
   binding.json under ~/.sovereign-private-test on each host. It must contain
   exactly profile, pins and target. Use the existing Archive profile, h1
   pins and independently certified target floor with chain, height, tip and
   link. Never derive trust solely from the feed. Verify the approved digest.
3. On the source only run nodectl export CLOSED_PUBLIC_COPY BINDING OUTPUT.
   This requires a detached, approved, public-only Archive SQLite snapshot,
   without a journal or WAL. Never run against a live database. Copy the
   resulting rows directory into the source state. The observer receives
   no database. No new Genesis or validator role.
4. With at most 30 minutes remaining to an approved UTC deadline, run
   nodectl plan ROLE REMOTE_ID BINDING_SHA256 UTC_END MAX_MIB on both sides.
   ROLE is source or observer. Units are 1 MiB precharges per native request
   in either direction. Budget at least four per height, plus approved retry
   allowance. Independently validate both plans and retain the digests.
   Traffic overhead is outside these counters. Use separate external limits.
5. Permit only a dedicated SSH local forward from source 127.0.0.1 port 39102
   to observer 127.0.0.1 port 39101. Require trusted host keys, no shell,
   no reverse forwarding and no agent forwarding. Keep all other ports closed.
   Run nodectl run PLAN_HASH empty on observer then source. Never use empty
   after receiving a floor. Reconnect the tunnel after dropping it at height
   four. Require the same certified target, two peer connections and matching
   floor digests. Compare against the independently trusted target.
6. For a crash restart supply the previously retained independent floor.json
   SHA-256 instead of empty. If a crash interrupted checkpoint persistence,
   require reconciliation offline. The program fails closed on mismatch.
   Reuse the same budgets and UTC end. nodectl stop revokes the plan.
   Confirm OFF and SSH withdrawal. Preserve the state and never reset limits.

Historical single-transaction TEST blocks only. This is a bounded catch-up
window. No live tail, wallet writes, public HTTPS or provider billing controls.
The desktop gateway and IPFS components need separately approved data and
commissioning. A one-machine tunnel test cannot prove Internet reachability.

## Français

Le mode tunnel relie deux pairs autorisés sur la boucle locale. Debian ouvre
la connexion sortante. Le relais multidestinataire reste séparé. Vérifier les
empreintes, les deux identités et la cible certifiée de façon indépendante.
Aucun démarrage automatique. Pour interrompre l’essai, fermer le tunnel,
exécuter nodectl stop sur les deux hôtes puis confirmer l’arrêt. Conserver les
compteurs, les preuves et les identités. Aucun paiement ni accès public.

# Community 00001 · Ubuntu custody and public settlement candidate

As of 23 December 2026 Montréal, the Founder authorizes one local Ubuntu unlock per protected operating window, automatic policy-limited signing until STOP, and no key export. The original public funding ceiling remains 100 distinct wallets at 25 TEST plus 14 fee, total 3,900 TEST. No approval to persist unlocked material or to reuse a prior descriptor. This candidate is not an activation command.

## Boundaries

* Install only from a reviewed, separately pinned revision in a new directory. Never replace the measured H45 stage in place. The private H3 launcher has spent its authorization. Reconcile all four seats and the latest authenticated checkpoint against the recovered H5 ancestry. Preserve any later admissions, journals and receipts. A discrepancy is a hold, never a reason to reset a store.
* Use a dedicated foreground Ubuntu process under the existing no-swap scope and measured owner launcher. Invoke community_window.private_process before constructing LocalOwner. The trusted protection callback must independently read back the exact run, costs and host, firewall and timer controls. It must fail on stale observations. The local unlock and sponsor binder come only from the authenticated Ubuntu custody installation. No passwords, signing keys or unlock callbacks cross the wire.
* Persist all claims and the SQLite journal on the same private local volume for every window. Reconcile unknown operations before resuming. Do not restore old journals over newer claims. The committed callback must require independent durable reports for all four original seat identities, including their current checkpoint and pending state. Advance evidence atomically before confirm. A missing acknowledgement is a hold. LocalOwner signs the exact current renewal once, then authenticates individual requests and certified seals. The sponsor and two witnesses remain local. Never expose LocalOwner or arbitrary method selection as an RPC service.
* Use PublicSeat only after authenticated read-only state comparison, with the original physical lease and measured stock service. The independent phase observer must bind the expected parent and transaction ID to the approved run, seat and height. PublicRound requires authenticated stock channels. It records the operation before admission, verifies the native certificate and requires four durable acknowledgements. No automatic retries after ambiguous submission.
* CommunityVisitorApplication accepts only the dedicated VisitorRelay on a pinned HTTPS DNS origin. Only published assets and proof objects belong at the edge. Bind the relay to an authenticated operator channel with bounded HTTP reads, a durable pre-dispatch abuse budget and no IP logging. Do not put an owner callback or vault in the edge process. Verify status locally from certified native history. The relay has no HTTP listener of its own.

## Focused offline checks

Use the verified Python and native libraries in [the recovery instructions](../browser_visitor_field/H5-RECOVERY.md). From this directory set BASELINE to the measured candidate/baseline and PROOF to the private H5 snapshot archive. The field directory supplies the existing recovery verifier and guarded round dependencies.

```bash
set -eu
for test in check_window.py check_public_seat.py check_public_routes.py; do
  "$PYTHON" -ISB -c 'import sys;sys.path[:0]=[sys.argv.pop(1),sys.argv.pop(1),sys.argv.pop(1)];exec(compile(open(sys.argv.pop(1),"rb").read(),"check","exec"))' "$BASELINE" "$PWD" "$PWD/../browser_visitor_field" "$test" "$PROOF"
done
```

Results on the authenticated runtime and retained H5 proof: the locked harness refused a second unlock, expired wall and monotonic deadlines, protection loss, clock rollback, spent claims and disagreement before unlock. The seat checks refused H4 and H5 transaction replay, an unchanged renewal and a wrong floor. The HTTP handler returned the 21 current proof objects during checkpoint validity, rejected wrong-origin writes and private routes, and stopped serving after simulated STOP. EN/FR routing tests use marker assets. The test never unlocks a real vault, creates Genesis, opens a socket, issues a grant or submits a payment.

Outstanding integration includes the measured H5 guest bootstrap, new provider plan and current protection readback, authenticated controller-to-owner exchange, durable abuse gate, production visitor assets and independent network verification. Existing H45 templates enforce private-only H3 terms and must remain unchanged. Keep public service closed until all are qualified.

## Exploitation sous garde locale

Un déverrouillage local par fenêtre protégée. Aucune exportation de clé. Les contrôles hors ligne ne constituent pas une ouverture publique. Conserver les journaux et vérifier les quatre états persistants avant toute reprise. À la perte des protections, suspendre les signatures. Ne jamais recréer la Genèse ni renvoyer une opération incertaine.

## Owner exchange and recovery

Use community_owner_pipe only on a separately authenticated, pinned, length-framed private stream. One stream per window, renew first. No browser may address this interface. The coordinator requires trusted screening before owner admission, an independently verified publication callback, a durable phase journal and reconciliation by exact ID. On missing response hold the window. Never reconnect to retry a signature.

Initialize GrantGate exactly once at the reconciled H5 floor in a dedicated owner-only directory. Reopen with initialize=False thereafter. Use reserve on the owner side after native possession and freshness checks, before signing. Its verify callback must independently enforce those checks. Preserve the database and SQLite sidecars alongside claims and admission journals using a consistent offline encrypted backup. Match every reservation against certified sponsor history and pending records before resuming. An unmatched reservation consumes the slot until reconciliation. Never delete or recreate it to unblock admission. One second global pacing is a candidate throttle only. Distinct wallets do not establish distinct persons.

Run check_owner_pipe.py and check_grant_gate.py with the pinned stock Python, baseline and this service on the isolated import path. The stream fixture checks altered responses, context, sequence, replay, ambiguous loss and preflight refusal. The storage fixture substitutes head validation and proof acceptance to isolate persistence, nonce gaps, duplicate wallet, pacing and the 100 slot ceiling. Neither exercises live signing, public abuse resistance or encrypted recovery. These components still require wiring into the measured launcher and live provider.

## H5 activation boundary

The measured Ubuntu launcher calls community_ubuntu.launch only after verifying the local paths, current descriptor, checkpoint, independent protection evidence and authenticated owner channel parameters. Use a separate new private directory for public journals. LocalOwner initializes GrantGate there at H5 before the first window claim. Retain this directory across boots. The sponsor callback verifies native proof before reserving and signing. An unmatched nonce prevents a subsequent unlock.

Construct community_cohort.Cohort with four distinct pinned devices and independently authenticated expected reports before contacting the owner. Its read-only evidence must agree with the reconciled head on every seat. After authenticated renewal the coordinator calls activate once. The existing per-seat barrier must persist consumption and verify mounts at each transition. Never substitute an H3 bootstrap, a prior schedule or a mock for these inputs.

Run check_owner_binding.py and check_cohort.py with the private H5 archive as the sole argument under the isolated stock interpreter, including the reviewed field and service import roots. The first uses inert markers for post-unlock storage. The second uses simulated read-only mounts. They exercise refusal and integration paths only. No enrolled key, new signature, writable validator or public endpoint was used. Independent disk recovery is recorded in [#188](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-8017833264). Fresh protected deployment remains outstanding.

## First public window

After authenticating both ends, use Coordinator.first_window with the retained Community-00001-H5-Proof.tgz. The Ubuntu entry receives fixed-size frames, validates the archive against the pinned digest, checks all five state commitments and independently replays the native history before permitting OPEN. Supply the retained checkpoint to first_window and the four original identity pins from the independent review to Ubuntu. The controller transfers the initial four read-only measurements, then reads all four services after each persistence step. Ubuntu records these authenticated controller reports, checks identities, pending queues and commitments and replays native certificates before acknowledging confirm. Controller measurements are operational evidence, not extra signatures. A successful stream acknowledgement alone grants no authority. Do not use this first-window entry after any advancement beyond height five.

For isolated transport verification run check_floor.py with the retained archive path using the interpreter and import roots above. The CloudShell check passed against the retained proof at sponsor nonce 2. It used an in-memory pipe. No signer ran. Run test_community_https.py with the service and native imports available for the loopback listener test. That test uses fixture assets and an ephemeral local certificate. It checked English and French paths, wrong-host refusal, malformed headers, administrative path refusal and listener closure on protection loss.

Neither result establishes live public access. Before serving, bind the real publication feed, Ubuntu persistence checks and four original seat processes. Verify fresh schedule and firewall readback, Free Plan coverage, trusted TLS and independent browser receipt verification. Preserve journal claims on any ambiguous result. Never resubmit an earlier grant or payment.


## Original private seat channels at height 5

Use community_h5_guest.expected with the authenticated review and pinned archive to derive the four report digests on the controller. Bind each original state volume separately from the independently verified provider inventory. The guest must run in a dedicated private mount namespace under the exact stock interpreter. The private validator process remains stdio-only. No visitor connection goes to a validator.

Use RemoteSeat with authenticated Frames for each seat. The guest accepts report, attach with a separately staged barrier, preflight, restore and then the native operations. The lease and device are rechecked around the transition. The preflight uses the retained read-only report because the unmodified native service has no preflight command. Never send restore twice. Treat lost confirmation as a reconciliation hold.

The archived review matched four distinct expected bindings in CloudShell. The four-channel socketpair test used simulated disk and service objects with no signing. No live mount, provider scheduling, protected owner session or public availability is attested by either check.


## Public scheduler and owner evidence

Use community_protections.arm only after pinning a fresh plan, the role, the original account inventory and the closed firewall baseline. It creates five initial jobs and independently reads them back before host startup. Keep the permission-specific backups through the window. After certificate validation, revoke port 80, verify absence, retire its jobs, and retain three exact rule-ID jobs plus the three backup jobs and the five-host STOP. community_public_guard.live now requires this complete seven-job set. Do not use the H45 private /32 script as the public launcher.

Run test_community_protections.py offline. The five- and seven-job checks rejected omitted or changed targets. Run check_public_persistence.py with the reviewed roster ZIP and original H5 proof archive under the isolated runtime. The four expected identity bindings passed and changed tip and pending queue were rejected. These checks did not start EC2 or authorize signing. A production window still requires live provider evidence, independently provisioned seat channels, authenticated Ubuntu and TLS publication.

## First public window provider and local guard

Use community_provider.Provider.start on the Mac controller with a measured certificate issuer, independent TLS probe and private append-only record callback. Start creates the initial schedules, checks live inventory and credits, starts only the gateway, restricts port 80 to validation and removes its rule and jobs before enabling HTTPS. The four private validators require the seven-job readback and an affirmative independent probe. Run test_community_provider.py for the simulated sequencing checks. Certificate failure, a disabled schedule or unsuccessful probe must leave the validators stopped.

Use community_watch.controller_watch on a dedicated authenticated stream. The independently delivered descriptor digest binds new ephemeral operational verification keys and the exact protected run. Provision the watch connection first, then the separate settlement connection. Pass protection_pin to community_ubuntu.launch. Neither channel carries any private key. The owner refuses stale samples, challenges from another request, different controls, a changed deadline or loss of protection. The 15-second refresh interval and 60-second freshness check apply to machine observations within the existing window, never to owner typing. Run check_public_watch.py with the pinned native runtime for a non-chain test of the signed control messages.

These are software checks. The Mac inventory was checked with hosts stopped. No live schedule, network exposure or settlement is established by these results.

## Block 5 delivery and gateway checks

With the measured native runtime and private field modules on the import path, run from this directory:

    python3 -B check_community_bridge.py "$H5_ARCHIVE"
    python3 -B check_public_delivery.py "$H5_ARCHIVE" public "$MEASURED_READER_ROOT"

Supply the retained five-block proof archive and original private reader directory with pinned HTML, verify.js and runtime assets separately. Keep these operator inputs out of Git. The first check exercises framed sockets and independent protection traffic. The second checks the original transaction IDs, 21 linked proof objects and 22 browser assets without sending a transaction. The historical checkpoint alone cannot authorize opening. Require renewed proof, original validator agreement, live protection readback and external HTTPS verification before announcing a link.

## Start and hold boundaries for the first public window

The old H3 settlement delivery requires renewed-h3.json. Never send H5 through that delivery or replay either private registration. On each original seat use community_guest_entry.launch under measured stock Python in a dedicated mount namespace. The control root ends with the run ID and contains a private authorizations directory. Use a second authenticated operator connection for deposit, separately from the seat command pipe. Supply Operator.barrier and Operator.phase to connect. Stop processing on any partial deposit. Preserve every claim on ambiguous termination and compare all four durable heads, pending queues and owner journals before resuming.

On a separate authenticated duplex stream use community_broker.distribute as Publication's delivery function. The edge reads its initial stage before the owner confirms, then waits for control to send the matching confirmed head after connect returns. Never serve an unconfirmed head. Refuse dispatch on lost protection. Browser verification remains mandatory. If a reply is lost, check the existing ID before taking any further action.

Run check_guest_entry.py offline. Run check_public_broker.py with the same three operator inputs as check_public_delivery.py. The retained expired witness must fail in the application feed check. Neither test starts a validator or a public listener. Live deployment still needs a measured host installer, the separate operator channel and owner process bound to the same protected window.


## Reconstruct the public software overlay

Use the source commit in public-overlay.json. From this directory at that commit, supply the service directory, its public directory and ../browser_visitor_field as the three source roots. Use the assembler and manifest from the handoff commit containing them.

    python3 -ISB "$HANDOFF/assemble_public_overlay.py" "$HANDOFF/public-overlay.json" 1880f47b7bd5fec6040b7318529ce24f334f003fd6e46762b8388c819e9821d9 "$NEW_DIRECTORY" "$PWD" "$PWD/public" "$PWD/../browser_visitor_field"

The destination must be absent. Run separately from private material. The Mac controller matched the prior 37-file set including deferred grant reservation and the pinned field helper. All 33 Python modules imported in isolation. The isolated active session and edge imported against the pinned stock runtime and field dependencies. NativeReadback verified the live five-host stopped inventory, original firewall and empty schedule group through the inherited Mac SDK socket. This was a read-only observation. This overlay supplements those dependencies. It does not replace the private inventory, authorize a host or provide a witness. Public HTTPS, validator activation and schedule readbacks remain unqualified until observed live.


## First public owner console

Use Public-Owner-Console.sh with the original owner stage as the only argument on Ubuntu. Verify the shell file independently first. It downloads 14 pinned non-secret modules and checks the local runtime and custody dependencies. It keeps the five legacy dependencies measured but imports only the original sponsor binder in an isolated namespace. This avoids the two incompatible adapter.py files sharing one Python import. Preserve the public-00001 directory. This first-window entry refuses a nonempty public journal. Never delete that directory to retry.

Wait at the descriptor prompt with the vault locked. Only use the exact fresh controller descriptor and independent digest following seven live readbacks. Verify the local policy and cutoff before OPEN. Keep all signing material local. Reconcile state and retain proof and provider closeout independently after the window.


## First window field evidence, 2026-12-23 Montréal

The Mac controller assembled a 29-file validator payload and a 728-file gateway payload. It read back the active AWS Free Plan, five original hosts, nine encrypted volumes and original firewall. The gateway required a temporary EC2 Instance Connect public-key refresh. The running first window used separate operator refreshes. The follow-up source integrates this before each new connection. Never install a permanent remote login.

Observed before the owner prompt:

- Temporary validation rule removed. External verified TLS challenge and unauthenticated denial matched the loopback certificate.
- Seven enabled jobs. One STOP targeting all five exact hosts, three removals by rule ID and three fallback removals by permission. Remaining temporary ports were public HTTPS and the two directions of restricted endpoint SSH. Scheduled STOP at 2026-12-24 04:43 UTC.
- Four native read-only seat reports matched the retained Block 5 and the controller received the independent authorization records. No public transaction or opening is certified by this observation.

Retain active.json and readback.json privately with all four read-only reports and each accepted operation. The post-cutoff observer checks EC2 and baseline rules independently before deleting only the seven exact expired jobs. A scheduled deadline or empty list alone is insufficient evidence. Require stopped.json and closeout.json and reconcile any incomplete operation before another session. The observer depends on the operator session remaining available. The AWS schedules run independently.

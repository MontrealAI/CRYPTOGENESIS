# SOVEREIGN Ω · Linux x86-64 · private TEST only

Dotty stages inside an isolated, disposable guest under a dedicated non-root account. The operator controls approvals, availability, data retention, recovery, incident response and shutdown. Keep the guest off the LAN, without workstation folders, wallets, SSH agents, production state, GPU access or public ingress. Use an encrypted private volume and separately protected backup destination. Allow no unbudgeted charges. This kit never configures a firewall, DNS, services or automatic startup.

The updated browser checks four-seat replacement from certified history. The normal staging launcher still starts its original four roles. No administrative endpoint was added. The separate seven-block rehearsal uses a test-only local driver that is excluded from this kit. Never reuse a previous kit’s volume with changed deployment hashes. Use the archived adapter for that volume.

## First start and check

Require Linux x86-64, Python 3.12+ with venv, OpenSSL CLI 3.5+, libsodium, Bash and coreutils. Use the guest's packages. Never replace the host OpenSSL. Confirm the operator ZIP hash against #184 before extracting into a new private directory. In the extracted directory run the following. Installation uses the bundled wheels offline and verifies both public histories without signing.

```bash
umask 077
bash stage-linux install
volume="$HOME/test-private-a"
bash stage-linux init "$volume"
```

Keep the terminal open. Retain the profile pin after READY separately. In another terminal in the kit directory, set the same volume path and enter the public pin when prompted.

```bash
volume="$HOME/test-private-a"
read -r -p 'Retained TEST profile pin? ' pin
bash stage-linux health "$volume" "$pin"
```

Health checks pinned local TLS, both pages, JS and CSS, the network profile, the fresh witnessed head, the certified archive and four peer status tips. It is a point-in-time check. A new payment is needed to demonstrate progress. If a block is arriving, let peers converge and check again. Do not override a mismatch.

Private preview inside the guest only. The two loopback paths are `https://127.0.0.1:8544/CRYPTOGENESIS/test/index.html` and `fr.html`. Trust only the local TEST certificate in an isolated test profile. Do not bypass certificate errors. Use disposable wallets and save their TEST recovery codes offline. Verify the profile and first block against the local deployment record. Keep one payment ID, its receipt, balances and final tip for the cold restore drill.

## Shutdown, backup and cold restore

Stop new use. Wait for pending payments to reconcile. Run health and retain the tip. In the foreground terminal press Ctrl+C once and wait for all processes to exit. No detached service is installed. Never copy a live volume or start two instances of a validator identity. The backup contains private keys. Do not post it or put it in Git.

```bash
read -r -p 'New absolute path on approved encrypted backup storage? ' backup
bash stage-linux backup "$volume" "$pin" "$backup"
read -r -p 'COLD_SHA256 from that backup? ' digest
read -r -p 'Certified TIP from the same backup? ' tip
restored="$HOME/test-private-restored"
bash stage-linux restore "$backup" "$pin" "$restored" "$digest"
bash stage-linux resume "$restored" "$pin"
```

From the checking terminal, reuse the retained values and run `bash stage-linux health "$restored" "$pin" "$tip"`. Compare the original receipt and balances before resuming intake. Stop the restored instance with Ctrl+C. Keep the old copy fenced off. Only the most recent consistent copy may be resumed. A cold backup with unresolved signing activity, divergent peer state or unknown freshness is grounds to stop and reconcile. Never roll a signing identity back to an older journal.

## Retention and limits

Every included height receives a witness checkpoint before pool reconciliation. History, individual checkpoints, grant journal and exact signed requests stay together for the volume lifetime. The browser verifies the inclusion certificate and links the payment to a live witnessed head and the pinned first block. The live head renews within the last 60 seconds of its one-hour validity. After downtime the old floor constrains replay only. New signatures and authenticated advancement precede serving. Keep public archives separate from all private volumes. Export and verify evidence before retiring a session. No conversion to SOV or validator admission.

This is a short rehearsal. The two-day loopback TLS certificate, height-64 intake cutoff, 16 grants, single-controller custody, overall request cap and bounded witness audit (512 records or 32 MiB) preclude unattended public use. No long-running availability claim. Before a longer service, qualify certificate rotation, retention and recovery across those boundaries, resource and abuse limits, custody separation, status and the reset policy. Changing a pin, origin or executable requires a new reviewed binding.

## Future interface, currently closed

Only one approved TEST HTTPS API origin on port 443 may face the wallet. Static EN/FR files belong on Pages. The reviewed gateway contract is GET /profile, /head, /proof/{64 lowercase hex transaction ID}, /bodies/{height}/{count 1–4}?certified=1 (preserve the query string for full public blocks), plus POST /accounts, /quote, /fund, /send and OPTIONS for those POST routes. Limit JSON submissions to 128 KiB. Allow only the approved Pages origin in the browser, without credentials. Enforce independent server-side quotas and abuse controls. No peer ports, raw signing, key management, recovery, status consoles or admin interfaces on the public route. Wallet keys stay in the browser.

Do not proxy this lab or forward workstation ports. A separate, approved HTTPS ingress and qualified public adapter are required. Verify from a fresh external desktop and a physical phone over cellular, including recovery, receipt after restart and same-history replay, before normal Pages publication. Stop if costs, custody or host isolation are uncertain.

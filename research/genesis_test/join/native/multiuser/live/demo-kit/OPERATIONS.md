# Single-host TEST operations · Debian 13 amd64

Use an isolated disposable guest with private encrypted persistent storage. The system image must already include systemd, Python 3.13, OpenSSL 3.5, dbus, libnss3-tools, libexpat1, libstdc++6, fonts-dejavu-core, coreutils, util-linux, tar, gzip, passwd and unzip. Both offline kits include Debian amd64 libsodium.so.23 with its licence in lib/. The native input check loads it before any signing state is created. The kit uses Chromium 158.0.8127.0, Playwright 1.62.0, Wasmtime 51.0.0 and aiohttp 3.14.5. Check wheels.lock for upstream hashes and CONTENTS.sha256 for expanded files. Use the binaries only with the bundled application in the isolated guest. No sandbox guarantee or production hardening is implied.

## Services

The root-owned installation is /opt/join-test. Only join-test may read /var/lib/join-test/chain, including all browser journals, checkpoint authenticator and witness state. The signer has its own network namespace. The separate join-room user serves only client/ on HTTPS loopback, using /var/lib/join-room/tls. The group inbox in/ holds a single intent. Only the signer writes out/. Never expose the parent directory as a website. The service checks the same genesis, certified tip, signer journals and quorum on each resume. No automatic commissioning. The relay can still serve historical proofs while the signer is stopped.

As root, after setup, use these commands.

~~~sh
cd /opt/join-test
systemctl status join-room-signer join-room
journalctl -u join-room-signer -n 20
./control stop
./control start
~~~

Wait for Renewed and verify the room digest in /var/lib/join-room/room. For a read-only pause stop just join-room-signer. Wait for Clean, run `runuser -u join-test -- ./run verify` and then `systemctl start join-room-signer` to resume. Never kill a stalled service to force a restart. On an unclean checkpoint leave signing stopped and retain the disk. Neither a proof file nor a mirror can restore signing authority.

## Backup, restore and software rollback

1. Let the final receipt verify and preserve the latest height, root, room digest and receipt independently. Run `./control stop`. Verify the printed height and CID. On a private encrypted offline volume run `./control backup /mnt/secure/latest.tar`. Keep its printed digest separately. This archive contains **all private authority**. Treat every backup as stale immediately after any subsequent signing or journal activity. Never distribute it.
2. Restore only the exact last clean shutdown after fencing the original disk and all other copies. If this cannot be established, leave writes paused. Use the identical release and original host identity. Extract as in START HERE on fresh storage and replace the setup command with `./setup --restore-only`. Check the backup against the independently recorded digest. Run `./control restore /mnt/secure/latest.tar --exclusive-latest`. Compare the verified root, height and room with the external latest record. Re-enable using `systemctl enable join-room join-room-signer` then `./control start`. Compare the old receipt before making another payment. This is a manual custody procedure. A complete rollback of a disk including its authenticator cannot be detected by that disk alone.
3. For software rollback, stop services cleanly. Reinstall only a previously verified, compatible /opt/join-test tree, its matching units and client. Keep /var/lib intact. Reload systemd with `systemctl daemon-reload`. Run the verify command above before start. Refusal means stay paused and return to the last compatible binary. Never reset a profile, restore an earlier snapshot, regenerate keys or resend an uncertain intent.

## Website and transport

The default Website.zip is served directly by the private relay. Upload the extracted ZIP at the root of a separate dedicated HTTPS origin if desired. Serve .wasm as application/wasm and extensionless proofs as raw bytes. Do not rewrite unknown paths to HTML. Preserve the archive directories and set only BACKEND in config.js to the exact canonical HTTPS relay origin, without a trailing slash. Use no third-party scripts. The relay permits one trusted site. Before the first invitation set /var/lib/join-room/site to the website origin and /var/lib/join-room/origin to the backend origin, one per file. Configure your existing trusted reverse proxy to forward the original Host to HTTPS loopback with the local certificate pinned. Then, as root, run the following commands.

~~~sh
cd /opt/join-test
X=/var/lib/join-room
./run identity "$(cat "$X/origin")" > "$X/room"
systemctl restart join-room
~~~

A new origin changes the room digest. Keep both origins stable after commissioning. The loopback certificate expires after 365 days. Rotate it while stopped, update trusted fingerprints and restart the relay. No public TLS, public hosting or operating account is supplied. CORS does not authenticate participants. Restrict access to an isolated TEST environment.

## Checking a saved receipt while the relay is offline

Keep a copy of the extracted website, your receipt link and the public JSON file from Save proof. Serve the website at an isolated static root, for example with `python3 -m http.server 8092 --bind 127.0.0.1 --directory /opt/join-test/client`. Open `http://127.0.0.1:8092/` with the original receipt fragment starting at `#receipt/`. Verify the room digest against the original independent record. Choose Verify a receipt and select the saved public proof. Compare the locally verified transaction ID with the original. Never select an encrypted wallet backup here. You can also click Verify sample #13 without a room or backup. The sample has its own archive under /archive/ and never connects to the active chain.

## Orderly guest shutdown

Use `./control reboot` or `./control poweroff` from /opt/join-test as root. The relay stops first. Its stop hook waits for the last offered request while the signer is still running. The supervisor then stops the signer, checks its private mailbox, authenticates the clean checkpoint, replays the history and checks all three journal boundaries and the last response against the closed feed. Only a successful check and sync permit the command to request guest shutdown. A failed check leaves the guest available for inspection. Do not force a reboot. These commands cannot prevent a hypervisor reset, direct administrative shutdown or loss of power.

The failed offline Ubuntu run on f7eceb0 remains on HOLD. Preserve that disk offline. See RELEASE-CHECKLIST.md in the source for the incident and acceptance criteria.

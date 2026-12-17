# Private guest · Installation privée

**Candidate for operator review.** This procedure is for a fresh, isolated **Debian 13 amd64 guest** under the designated operator. Do not run it on the Ubuntu host, an existing room, the NODE installation, a snapshot or the closed archive. No public port, public DNS, port forwarding from the Internet, external peer sharing or Pages deployment. Confirm the pinned source and [scope](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7793802711) first. Systemd boot on the intended machine remains unverified.

**Machine neuve uniquement.** Conserver toutes les anciennes installations. La VM reste privée. L’opérateur conserve la garde exclusive des signatures TEST. Ne jamais réinitialiser la chaîne, cloner les journaux ou rendre le service accessible depuis Internet.

## 1 · Confirm the guest

Use an already available, unmetered machine and storage. Allow 4 vCPUs and 8 GiB RAM as a starting point, systemd, synchronized time and at least 12 GiB encrypted durable storage with 8 GiB free after installation. Allow extra space for the OS and future growth. Disable automatic snapshot restore. Test guest autostart and clean shutdown before enrolling the demo. Do not enable host suspend during the test. Provide a private console and an operator who can pause on alarms.

Provision the release base packages plus python3-cryptography for the local directory. Use an approved local package source. The signer uses its bundled Chromium and Debian Python. The Ubuntu NODE and its Node.js version are independent.

~~~bash
sudo apt-get --no-download install python3 openssl dbus libnss3-tools libexpat1 libstdc++6 \
  fonts-dejavu-core coreutils util-linux tar gzip passwd unzip python3-cryptography
~~~

If packages are absent from the local cache, use preinstalled packages or a verified C$0 Debian source. No new hosting account. From the [build step](README.md), transfer only the five unchanged downloads, the signer-free staged directory and reviewed preflight.py and preview.conf to the guest. Keep the build tree and any rehearsal data out. Use the following layout in the ordinary guest user's home directory. Commands use Bash.

~~~bash
set -eu
ASSETS="$HOME/TEST-downloads"
STAGE="$HOME/TEST-relay"
cd "$HOME"
python3 -I -B preflight.py guest /var/lib
python3 -I -B preflight.py assets "$ASSETS"
echo "e54a2c822a0a9d88dd69839bd6084a44c605d3901f5f641bee69f42c72ed53fd  $STAGE/INVENTORY" | sha256sum -c -
echo '1a33c318a4f91c75c20fff30c27b4d99e2228e2b9cf9052e782f28e933f2ec00  preview.conf' | sha256sum -c -
(cd "$STAGE" && sha256sum --quiet -c INVENTORY)
test "$(find "$STAGE" -type f | wc -l)" -eq 40
test -z "$(find "$STAGE" ! -type d ! -type f -print -quit)"
~~~

All checks must pass. Confirm the stage contains only the listed files and INVENTORY. Verify that /opt and /var/lib are on the intended persistent disks and that the guest has no existing join-test or join-room users, services, directories or listeners. Stop on any conflict. Never clean up an existing installation to pass a check.

## 2 · One-time private installation

Only the operator may run this step. The first setup creates **new TEST keys inside the fresh guest**. It does not import earlier keys, history or wallets. No one else should use the guest. Keep the console open. If interrupted, preserve the guest and investigate the original state. Do not repeat setup.

~~~bash
set -eu
for dest in /opt/private /opt/join-test /opt/join-preview /var/lib/join-preview \
  /etc/join-preview.env /etc/systemd/system/join-room.service.d
do
  if sudo test -e "$dest" || sudo test -L "$dest"; then exit 1; fi
done
sudo sh -ec 'umask 022; tar --no-same-owner -xzf "$1" -C /opt' sh "$ASSETS/Private-Linux-amd64.tar.gz"
sudo mv -T /opt/private /opt/join-test
sudo sh -ec 'umask 022; unzip -q "$1" -d /opt/join-test/client' sh "$ASSETS/Website.zip"
sudo cp -R -T "$STAGE" /opt/join-preview
sudo chown -R root:root /opt/join-preview
sudo chmod -R u=rwX,go=rX /opt/join-preview
sudo sh -ec 'cd /opt/join-preview && sha256sum --quiet -c INVENTORY'
sudo sh -ec 'cd /opt/join-test && ./setup'
sudo /opt/join-test/control stop
sudo cat /var/lib/join-room/room
~~~

Require a verified, clean block 1 with three journals and zero pending requests. Retain the room digest and TLS fingerprint through the private operator channel. Before continuing, compare the digest and certificate with the installation record. The released TLS certificate is for localhost only. No web visitor should ever be asked to bypass a certificate warning.

## 3 · Enroll the local route once and start

Use the independently checked room digest as ROOM in this same shell. The example limits the **whole private trial to height 12**. Limit selection is a local test setting. The helper refuses a second enrollment and never reads validator profiles. The route key lives in the guest next to its version floor. It has no voting, release or financial authority.

~~~bash
set -eu
read -r -p 'Checked room SHA-256 > ' ROOM
test "$ROOM" = "$(sudo cat /var/lib/join-room/room)"
sudo install -d -o join-room -g join-room -m 0700 /var/lib/join-preview
PROGRAM=/opt/join-preview/commission/single_host/private_service.py
PIN=$(sudo runuser -u join-room -- /usr/bin/python3 -I -B "$PROGRAM" enroll-local "$ROOM" 12)
[[ "$PIN" =~ ^[a-f0-9]{64}$ ]]
printf 'ROUTE_PIN=%s\n' "$PIN" | sudo tee /etc/join-preview.env >/dev/null
sudo install -D -m 0644 "$HOME/preview.conf" /etc/systemd/system/join-room.service.d/preview.conf
sudo systemctl daemon-reload
sudo systemd-analyze verify join-room.service join-room-signer.service
sudo systemctl is-enabled join-room join-room-signer
sudo /opt/join-test/control start
sudo systemctl is-active join-room join-room-signer
printf 'https://localhost:8871/?en&net=%s\nhttps://localhost:8871/?fr&net=%s\n' "$PIN" "$PIN"
~~~

The drop-in replaces the old relay launch command. Never run a second relay against the same inbox. The original stop hook and isolated signer remain. Both local origins and the single relay stay on loopback. Only after the operator has verified the certificate and established private guest access may the printed address be opened. Use the guest's own dedicated TEST browser profile or an existing private SSH path from Ubuntu. For the latter, set GUEST to the operator's existing SSH destination on Ubuntu and forward both browser origins to loopback only.

~~~bash
ssh -NT -o ExitOnForwardFailure=yes -L 127.0.0.1:8871:127.0.0.1:8871 \
  -L 127.0.0.1:8872:127.0.0.1:8872 "$GUEST"
~~~

Check the localhost certificate against the guest fingerprint in a dedicated TEST profile. Never trust it globally. Keep 8765 private. Use this SSH session only for private operator testing. A production HTTPS authority and a replacement browser trust descriptor would require separate qualification. The local service will issue short signed route versions on demand without changing the trust anchor. Record the pin and highest observed version externally. A complete VM rollback can evade local checks.

## 4 · Verify the actual installation

- Open EN and FR in separate empty profiles. Observe the same chain. Get 100 TEST concurrently. Pay 7 and 5 respectively to bob, each with fee 9. Verify 84 and 86. Save the encrypted wallet and old receipt separately. Never publish them.
- To pause new writes use `sudo touch /var/lib/join-room/PAUSE`. Check that the balance becomes unavailable, intake returns 503 and the old receipt verifies from a clean profile. Reconcile any pending operation by its original ID. Remove **only that operator-created PAUSE file** after reconciliation and a recorded operator decision. Never remove a signer refusal marker.
- For a controlled guest reboot, first record the root, wallet result, receipt and route version privately. Use `sudo /opt/join-test/control reboot` from inside the authorized guest. Require the sealed checkpoint before shutdown. Never force a power cycle to clear a failed check. After boot verify both units, the same room, old receipt, non-regressing height and a newer valid directory.
- Restore the original wallet in an empty profile. Verify 84 and pay 5 plus 9 to reach 70. Leave the guest unattended overnight. Next day verify the same receipt again, a current certified balance and another payment without resetting state. Record timings, load, headroom, traffic, failures and original transaction IDs privately. Publish only redacted results.
- To stop use `sudo /opt/join-test/control stop`. To resume a clean installation use `sudo /opt/join-test/control start`. A lost route identity, stale journal, incomplete write, missing custody proof, or exhausted disk keeps writes paused. The stock backup does not include the add-on's directory state. Plan separate encrypted protection of route state and configuration at the same clean boundary. No backup confers authority to run a second signer. No automatic recovery from an unclean shutdown is qualified.

**Remain private.** Clock, service restart, TLS renewal, disk capacity under load, custody, physical-device use, a C$0 route, actual overnight operation and exact installation readback must be established on the designated infrastructure. No public link follows automatically.

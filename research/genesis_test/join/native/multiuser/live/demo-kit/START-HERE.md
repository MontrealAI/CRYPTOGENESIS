# SOVEREIGN Ω ∞ · START HERE · Private TEST

**Valueless TEST only.** This demo creates a fresh private four-seat room with three active signers on one host. The included 13-block history is a separate, read-only sample. No public network, signing profile or recovery secret is supplied.

**One machine for the demo.** Use an isolated Debian 13 x86-64 guest with systemd, private persistent disk, a correct clock, 8 GiB RAM and 8 GiB free space. Include Python 3.13, OpenSSL 3.5, libsodium23, dbus, libnss3-tools, libexpat1, libstdc++6, fonts-dejavu-core, coreutils, util-linux, tar, gzip, passwd and unzip in the base OS. Application dependencies are included. Use a dedicated Chromium desktop profile. The packaged headless Chromium 158 is the tested engine. Physical phones remain unqualified.

**1 · Download all five assets** into one empty directory. Compare the SHA-256 of SHA256SUMS with the release notes. This manifest lists the four remaining files. As root, run the following on the guest.

~~~sh
sha256sum -c SHA256SUMS
test ! -e /opt/join-test && test ! -e /opt/private || exit 1
tar -xzf Private-Linux-amd64.tar.gz -C /opt
mv /opt/private /opt/join-test
unzip -q Website.zip -d /opt/join-test/client
cd /opt/join-test
./setup
~~~

**2 · Open the wallet.** Setup prints a SHA-256 fingerprint. Verify it against /opt/join-test/localhost.pem before trusting that exact localhost certificate in an isolated TEST browser. From another desktop use an existing private SSH connection with `ssh -NT -L 8765:127.0.0.1:8765 user@guest`. Open **https://localhost:8765/?en** or **/?fr** there. No build or hosting account. For separate static hosting, upload Website.zip contents and set just BACKEND in config.js. See OPERATIONS.md for the relay allowlist.

**3 · Make a payment.** Watch live → Join with a wallet → Create → Get 100 TEST → Send 7 to bob → Verify. Expect 9 TEST in fees, **84 TEST remaining**, block 3 and three signatures on an otherwise unused room. Save the proof and encrypted wallet backup separately. After running `./control reboot` as root, restore into an empty profile, verify the identical receipt, then send 5 plus 9 for **70 TEST**. Never blindly resend a pending payment.

**4 · Verify independently.** On a second Debian 13 amd64 machine with Python 3.13, libsodium23 and OpenSSL 3.5, extract Proof-Mirror-amd64.tar.gz, enter mirror and run `python3 -B mirror.py`. Expect 13 blocks and 53 objects. Follow README.md to retrieve from the second provider with the primary offline. The website also verifies sample #13 while paused.

**Limits and recovery.** Across both payment phases, the largest two-second PSS samples were 1,621,965 KiB for the signer tree including validator browsers, 46,876 KiB for the relay and 407,050 KiB for one desktop wallet with its driver. These observations are not ceilings. Guided Jobs are experimental. Public governance, arbitrary contracts, crash and host-loss recovery are unqualified. Stop with `./control stop`, start with `./control start`. Roll back compatible software only, retaining the latest signed disk. If uncertain, pause. See /opt/join-test/OPERATIONS.md before backup or restore. Never rewind signing journals, clear a refusal marker or replace keys.

Native v3.3.3 TEST · 0ff0333f0d40d7dc917d8c3fd8796a3247ed76b2  
Qualified source · c90efb3ab0f0bb7a89e2908f559776d210834e67  
Package source · @COMMIT@

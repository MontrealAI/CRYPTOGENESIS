# Portable Genesis · TEST archive / Archive TEST

**No network access is needed after transfer.** This is an unsigned engineering sample. It uses the [#215 archived history](../../genesis_test/join/native/multiuser/live/continuous/commission/integrated/evidence) and the [#216 reader](https://github.com/MontrealAI/CRYPTOGENESIS/tree/e6a9839ca940667f8bb2ee30cd9f795681cfdf69/research/node-app). Neither file contains a live wallet. The archived TEST identity is not a designation of the Community Genesis.

1. Independently authenticate [SOVEREIGN-Introduction-TEST.html](SOVEREIGN-Introduction-TEST.html) first. Use a pretrusted digest or separately authenticated copy. A second download from the same account cannot establish independence.
2. Download the original [SOVEREIGN-Portable-TEST.html](SOVEREIGN-Portable-TEST.html) bytes using Download raw file. Keep it closed. Open the trusted checker locally and select the reader. It hashes the file without running it. Only open that exact unchanged file following a match. No external libraries, modules, accounts or remote resources.
3. Choose **Verify history**. Read block 7 and inspect all eleven receipts. Under **Introduce someone**, compare the history reference independently and transfer the original reader file. The checker QR represents the reader digest. The reader QR represents the archive root. Neither QR carries an executable, credentials or a network endpoint. The public JSON export is optional.
4. For assurance independent of the HTML itself, use a trusted system utility such as `shasum -a 256`, `sha256sum` or `Get-FileHash -Algorithm SHA256`. Expected digests below also require a trusted source. No self-verification or independent publisher signature is claimed.

**En français** · Obtenez l’outil de vérification par une voie de confiance indépendante. Choisissez le lecteur HTML dans cet outil avant de l’ouvrir. Vérifiez ensuite l’historique hors ligne et consultez le bloc 7. Pour présenter le projet à une autre personne, transmettez le fichier original sans modification. Comparez l’empreinte par une autre voie. Les codes QR ne contiennent que des références. Cette archive TEST non signée ne permet aucun paiement. Ne saisissez jamais de clé ou de phrase de récupération.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| Introduction | 6,131 | 153ba2e8bda9c0b39676357d6f9d4f5af3f1797421de4b140f3b5ea3195882f3 |
| Portable | 7,278,289 | c9ae5f3effd5baa643b7814b29f82e2727176bb7f73a3453174f348304cc59d7 |
| Exported history.json | 7,246,153 | b5bafddc1812515c82c1ea62560b8e3aed0c840b972b57a89437dd860ae6e391 |

## Evidence and reproduction

The compressed source SHA-256 is 2f5b15850bb46b122422a39411bb16823001f59f6a407d70a77aeb57436679ab. To reproduce the HTML history payload, decompress history.json.xz without re-serialization. The exact ASCII JSON appears between the single quotes of publicHistory. No wall clock, credentials or machine-specific data enter the package. The CSP hashes protect against incidental inline changes under an intact policy. An attacker able to replace the page can replace the policy too.

Observed in isolated V8 with equivalent SHA-256 and UTF-8 helpers and memory-backed providers. The embedded verifier checked 11 blocks, including replacement at 10, with final root bafkreidr4y6r7bisjpzagavnwgarobwhsw6v6nilhi3ikj3iuzv75jboh4. At height 7 the transaction 6585849f8ef5a27764a94d09bb02a68ee16b5164d1ce6f75f4bd9fd3a2814f41 paid Bob 7 TEST with 9 TEST in fees. The checker accepted the original file and refused a single changed byte and an empty file. Both QR matrices decoded to the intended byte streams with zero Reed–Solomon syndromes in a separate software readback. No physical scan performed.

The original source and first mirror became unavailable in sequence. A fresh receiver recovered both files from the second simulated provider. Corrupting a retained block caused rejection. No sockets, independent administrators, live endpoints or real host outages. The exact raw IPFS index is bafkreiaphebspeapfayjiqpxxgk22tbp7agt5appa5xnpdy2cp4rv5unxi over 30 blocks including the index. Keep all blocks. A generic recursive pin of the raw index cannot follow its application-specific links.

Run in this directory on Node 24 with a new output path. The commands below are supplied for independent reproduction. The host executor failed to provision, so the Node CLI, Helia reopening, Python and browser tests remain unrun.

```sh
node audit.mjs
node offline.mjs
work=$(mktemp -d)
node offline.mjs "$work/blocks"
# Optional, existing isolated Helia 7.2.1 retention installation only
node cold.mjs "$RETENTION" "$work/store" "$work/blocks"
```

Use the installed [retention module](../../genesis_test/join/native/multiuser/live/continuous/mesh/passage/retention/) in a disposable private lab with no public networking. Never point this test at an operational store. Use the [native replay](https://github.com/MontrealAI/CRYPTOGENESIS/tree/e6a9839ca940667f8bb2ee30cd9f795681cfdf69/research/node-app/native) separately for validator signatures. The offline reader checks content, historical linkage, recorded participants and accounting only.

## Direct IP access and operating limits

The offline pages have a deny-by-default CSP and do not search the Internet. introduce.mjs is a separate trusted launcher adapter for a future consenting NODE. It requires the exact pin of the directory, a separately approved origin list, a trusted clock in Unix milliseconds, the archived network root and package root. It produces HTTPS links and retries read-only raw requests through the existing gateway interface. The link fragment is only a hint. Download and authenticate before execution. Literal IPv4 and bracketed IPv6 examples in audit.mjs use documentation ranges and never make requests. No public address, route or private host has been embedded. For future releases require the independently authenticated release policy, predecessor and durable floor described [here](../README.md). Use peer gossip and relays as hints only. No live discovery integration, key rotation or anti-rollback service is claimed.

[Let's Encrypt IP certificates](https://letsencrypt.org/2026/01/15/6day-and-ip-general-availability) last 160 hours. The [Certbot workflow](https://letsencrypt.org/2026/03/11/shorter-certs-certbot) uses Certbot 5.4+ and an already approved dedicated IP, port 80 HTTP-01 webroot and TLS endpoint on 443. ip-gateway.py defaults to printing a staging plan. It does not install anything. Staging certificates are untrusted. Never bypass browser validation. An operator must separately approve issuance, public certificate transparency, challenge traffic, rate limits and the exact IP. A trusted administrator provisions the approval file, dedicated ACME account, privileged deployment hook and recurring renewal timer. Keep root-owned directories and a trusted execution path. Test renewal and reload including SAN, key match, expiry and full chain before enabling an entrance. Withdraw stale routes on failure or reassignment. No private keys belong in the archive. A direct IP visit avoids a domain lookup for the entrance. CA operations and supporting systems can still depend on DNS, trusted time and routing.

| Target | Status |
| --- | --- |
| Chrome and Edge desktop | Local file, CSP, digest, export, QR and direct TLS pending |
| Safari macOS and iOS | Same checks pending, especially local HTML opening versus preview |
| Firefox desktop and mobile | Same checks pending, including opaque file origins |
| Chrome Android | File handling and clean HTTPS test pending |

Run the field procedure in [the entrance plan](../README.md) twice with all caches empty and no founder service, including a second introduction after the first operator is removed. Capture dependency logs, old receipt, wallet creation, TEST grant and payment, native verification and next participant handoff. Any missing authority or quorum must leave writes disabled. No independent operator trial, public access, endorsement, enrollment, signing or change to the installed chain follows from this archive.

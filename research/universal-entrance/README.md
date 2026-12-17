# Universal entrance · private TEST engineering

**English** · No live wallet or volunteer download. A verified reader can be recovered after a simulated publisher disappears. This branch never starts a server. Do not enter a recovery phrase, open a port or replace a running NODE.

**Français** · Essai privé, TEST sans valeur. On peut récupérer le lecteur après la disparition simulée de sa source. Aucun portefeuille en ligne, aucune installation publique. Ne saisissez aucune phrase de récupération. Gardez les ports fermés et les NODE existants intacts.

## Reproduce offline

Use Node 24 from this directory. Only the public, sample-free receipt reader is packaged here. The two extensionless files are raw IPFS blocks. The first is an application-specific JSON index, the second is the complete HTML reader. These are not a UnixFS directory. Fetch each CID separately. Recursive pinning of the index alone will not retain its data.

```sh
root=bafkreichnyp23hyzdkpzzgrhd4dbygwaq7wbmgcpbrra3m2w7pyvis7sle
page=blocks/bafkreihclozy2lf3kysemyjv4jyelbqeseodkjblhovlgpbahh2layrfre
node trial.mjs "$page"
out=$(mktemp -d)
node build.mjs reader "$page" "$out/reader"
diff -r blocks "$out/reader"
```

Expected reader SHA-256 e25bb38d2cbb5624466135e270458604911c35242b3baab33c2039f4b0622589, 28,702 bytes. Reconstruct in a separate [#216 checkout](https://github.com/MontrealAI/CRYPTOGENESIS/tree/e6a9839ca940667f8bb2ee30cd9f795681cfdf69/research/node-app) from research/node-app with `python3 -c 'import build,sys;sys.stdout.buffer.write(build.assemble(False))' > "$PRIVATE_TEMP/reader-test.html"` using a fresh private temporary location. The assembler checks the ledger and links. The reader requires an imported sample for historical review. It cannot sign or independently certify a live payment.

Observed 33 checks in an isolated V8 harness using equivalent UTF-8 and SHA-256 helpers, matching ledger and links digests, an in-memory store, fake CID parser, synthetic directory and simulated HTTP objects. The reader was reconstructed from the pinned source in that harness. No Python, Node CLI, real Helia, HTTPS, browser or independent machine qualification in this run. Synthetic successor bafkreidtglaxoz4zoth77jgigwriqrsm7mwgbzayyaq6octo4wwfyigla4 adds a test document and repeated chunks. Four additional blocks fetched. Neither release has official authorization.

## Wallet build integration

From the repository root, use the existing [NODE static builder](../genesis_test/join/native/multiuser/live/continuous/commission/node_access/build.py) output, or the [payment links builder](../genesis_test/join/native/multiuser/live/continuous/commission/payment_links/build.py) output. Use absolute paths, immutable reviewed inputs and a new destination. The optional payment inventory digest must come from independent review.

```sh
node research/universal-entrance/build.mjs static "$STATIC_BUILD" "$NEW_BLOCK_DIRECTORY"
# Alternative build
node research/universal-entrance/build.mjs payments "$PAYMENT_BUILD" "$OTHER_NEW_DIRECTORY" "$APPROVED_PAYMENTS_SHA256"
```

Every inventory file including workers and any native verification assets is hashed and chunked. Nothing outside that inventory is copied. Runtime trust.json is separate. Supply its independently authorized bytes to the verified site before wallet boot. Never infer routes from the current host. Check all resource requests against the closed inventory and signed NODE routes in a clean browser before claiming completeness. The actual staged wallet and Pages assets were unavailable here. No wallet CID or application signing claim.

## NODE integration contract

1. The launcher must already be authentic. Obtain an independently adopted release policy from a trusted installation or external authenticated channel. The policy pins network, compatibility, exact release record CID and current application root. Release bytes use compact JSON in the issuer's exact key order. The record binds network, compatibility, root, directory CID, version, predecessor and validity window in one clock unit. The directory bytes encode [network, HTTPS origins]. Network here is a synthetic raw CID. No public Genesis choice is made.
2. Check native threshold authorization and trusted time before supplying policy. Use [wallet_update.py](../../cryptogenesis/wallet_update.py) as the reference. No signature authority or key rotation is implemented here. An independent exact pin authenticates only that one record. Never learn it from the serving mirror. Persist a monotonic release floor atomically after verification, independently of downloaded assets. Recheck policy on launch. An old receipt can remain verifiable offline after the wallet expires.
3. Call discover with independent seed readers and the current policy. It verifies the directory, retries read-only blocks from listed origins and checks expiration again. Never retry a spend through discovery. Existing native chain identity, quorum and durable payment reconciliation remain mandatory. Do not execute these returned bytes inside a shared gateway origin.
4. For **Help preserve the network / Aider à préserver le réseau**, supply an isolated Helia Light blockstore via heliaStore and an atomic persistent reserve callback. Call preserve on the admitted root with bounded readers, retain enabled and a logical byte limit. It verifies before writing, reuses valid local blocks, writes the root last and reads everything back. Budget temporary memory separately. Keep auto-GC off in this isolated store. Reopen and audit before serving. Partial writes never authorize publication.
5. Separate explicit sharing consent is required. Pass the audit result to serve with a persistent atomic payload debit and revocable share flag. Mount rawHandler only on an approved isolated block origin behind total wire, concurrency and rate limits. No wildcard content hosting, wallet execution, signer access or public routing. Per-release limits here are 128 MiB plus a 256 KiB index, 1,024 files and 256 KiB blocks. They do not constrain chain length. The host still needs durable quota accounting, retention scheduling, a trusted launcher, release floor and isolated origin provisioning. No automatic role activation.

## What a first visit can trust

**Open → Discover → Verify → Participate** / **Ouvrir → Découvrir → Vérifier → Participer**

Distribute many equivalent one-click links or QR codes through independent communities. One reachable address must reach the participant before any application code can run. An ordinary HTTPS visit trusts the selected origin for initial code, plus the link source, browser, device, DNS routing and Web PKI. A compromised page can counterfeit its own green check. Show “Website connection / Connexion au site” for this path. Reserve “Independently verified / Vérification indépendante” for an independently authenticated launcher outside the page. Keep payments disabled if the required assurance is absent.

| Path | First dependency and remaining boundary |
| --- | --- |
| Chrome, Edge, Firefox or Safari on desktop or mobile | Start with dedicated HTTPS origins. Check actual versions for secure contexts, WebCrypto, worker/Wasm support, CORS and persistent storage. No browser matrix was run. A clean browser cannot use an absent site's service worker. |
| IPFS raw blocks, local copy or community archive | Needs a reachable provider or physical copy plus an authenticated external verifier and current pin. Use isolated origins and owner-approved encrypted restoration across origins. No silent key transfer. |
| DNSLink or IPNS | DNS or an IPNS key and resolver locate candidates. Validate sequence, expiry and authority separately. A valid stale record cannot lift the release floor. |
| libp2p, WebRTC, WebTransport or relays | After boot, use authenticated peer hints, supported transports and replaceable relay reservations. Signaling, NAT traversal, UDP availability and browser support vary. Gossip only announces candidates. Fall back to HTTPS reads. |
| Future native handler | Propose a stable identifier derived from a domain-separated canonical Genesis commitment including network class and initial verification rules. Keep authority changes in certified succession proofs. A preinstalled resolver or registered handler still needs peer hints and transport. No stock browser registration assumed. |

[IPFS origin isolation](https://docs.ipfs.tech/concepts/ipfs-gateway/) · [Raw block requests](https://specs.ipfs.tech/http-gateways/trustless-gateway/) · [IPNS](https://docs.ipfs.tech/concepts/ipns/) · [Browser transports](https://libp2p.io/docs/browser-connectivity/) · [Protocol handlers](https://developer.mozilla.org/en-US/docs/Web/API/Navigator/registerProtocolHandler)

## Field acceptance remains open

Follow [#184](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7813359287). Obtain consent and enforce C$0 on independent operators and routes. Do not stop the installed chain. In an authorized trial isolate founding services from the test clients, including DNS aliases, redirects, original seeds, publisher, Pages and gateways. Record anonymized dependency logs. From two empty profiles on an independent network, use independently distributed links and a separate trust anchor. Verify app and chain, replay an old receipt, create a new wallet, receive valueless TEST, pay once and verify finality independently. Repeat after entrance loss and an authorized upgrade with encrypted recovery. Capture failed requests and proof of no cached responses. Only retire the founder host after independent custody, lawful quorum, archival reconstruction and continued settlement have all been witnessed. Record evidence in [#188](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188).

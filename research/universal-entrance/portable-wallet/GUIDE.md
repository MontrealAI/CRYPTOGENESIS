# SOVEREIGN Ω · Portable TEST wallet

**Private lab | Essai privé** · Unsigned software for review. No value, public chain, live service or protected release. Use only generated TEST identities. Never import financial recovery material.

## Try it offline

1. Authenticate the checker through a separate trusted channel. Select the wallet HTML in the checker without opening the wallet. A correct comparison proves equality to the pinned file. Someone who controls both files could replace both.
2. Save the original wallet HTML to disk and open it directly in a compatible browser. Select **Verify history**. Give the browser time to start WebAssembly and verify the native certificates. Block 7 is selected by default. The selector covers all eleven blocks, including validator replacement at 10.
3. The wallet's embedded historical sample is the original #215 evidence. Open the separate receipts copy to check the new continuity trial instead. These histories are separate. Neither supplies a current balance. A QR starting with SOV-TEST/1 identifies an archived root only.
4. The wallet's two localhost invitations describe the closed test on the laboratory device. Do not send them as public links. The URLs are meaningful only on an authorized device running the corresponding room. A new host needs a separately approved route, its own verified build and an independently distributed trust anchor.

### En français

Vérifiez d’abord la provenance de l’outil de contrôle par un moyen indépendant. Sélectionnez le fichier HTML du portefeuille dans cet outil pour le comparer à l’empreinte attendue. Deux fichiers fournis par la même source ne suffisent pas à établir la confiance.

Ouvrez ensuite le portefeuille dans le navigateur. Choisissez **Vérifier l’historique** et attendez la fin des vérifications natives. Le bloc 7 est présélectionné. La copie des reçus contient l’historique du nouvel essai de continuité. Le portefeuille présente l’exemple historique antérieur. Ces deux archives ne donnent aucun solde utilisable. Les liens locaux et les codes QR de la salle d’essai ne fonctionnent pas sur un autre appareil. Aucun service public n’a été ouvert.

## Software boundary

A single HTML file contains both browser front ends, the worker, the original TEST ledger and consensus verifier, ML-DSA-65 and SLH-DSA-SHA2-128f support, the pinned Python core, Pyodide, Wasm, standard library, packages, QR encoder and archive. No CDN or runtime package download. The worker maps its internal asset URLs to an in-memory inventory. Missing files fail locally. See NOTICES.md and WALLET-LICENCE.md.

Direct file opening selects read-only native replay. Live operation requires an authorized HTTPS origin because the wallet relies on origin-bound storage and admission controls. File origins are never allowed as payment origins. The second lab build embeds the independently pinned public session descriptor during assembly. An unconfigured template, missing or different pin or wrong origin cannot select spending mode. The launcher recognizes only the two laboratory UI origins. The original signed directory, minimum version, route expiry, proof CID checks, verified prefix, witness lease, pending-payment and encrypted backup rules are retained. Signed route metadata is a discovery input. The native worker verifies finality.

The only application data permitted in an invitation is a route and public pin. A QR does not attest the publisher. A malicious initial page can counterfeit all of its controls. No preinstalled vendor trust, protected signature, production anti-rollback authority or third-party endorsement is claimed. This uses application-specific raw IPFS blocks. The index alone is insufficient for retention. The raw-block mirrors operate in dedicated local Helia stores and never publish to the public DHT.

## Reproduce on a disposable lab machine

Use a reviewed checkout of MontrealAI/CRYPTOGENESIS at cf0931aa727965f7bd465ba8e20cd1dd742bbe05, specifically research/genesis_test/join/native/multiuser/live/continuous/commission. Follow integrated/START-HERE.md for its isolated Debian 13 amd64 build and mirror2 prerequisites. Set REPO, BUILD, APP and SCRATCH to absolute physical paths for the checkout, prepared build, verified mirror2 install and dedicated private workspace. Select the prepared Python 3.12.16 environment with Wasmtime 51.0.0, aiohttp 3.14.5 and Playwright 1.62.0. Node 24.24.0, Helia 7.2.1, OpenSSL 3.5.10 and the pinned Chromium 158 executable were used.

Run one exercise at a time as an ordinary account. The default builds the HTML and performs offline browser checks. Explicit disposable modes create a new isolated lab identity, temporary TLS trust in a private browser home and fresh TEST journals. They never resume an existing installation. Keep generated directories private. Do not run on a signer host, alter system trust, enable public forwarding, or distribute a scratch directory.

```sh
bash src/reproduce.sh build
bash src/reproduce.sh --disposable-continuity
bash src/reproduce.sh --disposable-peer
```

The first laboratory variant in src/previous uses the existing pinned trust.json response and the #215 recovery challenge. The second variant embeds its descriptor and denies trust.json requests. The reproducibility wrapper uses the original laboratory limits. It is unsuitable for indefinite operation. Each fresh run changes its pinned identity, signatures, timestamps, hashes and CIDs. Build determinism is relative to fixed inputs.

The ZIP excludes signer state, browser profiles, journals, wallet backups, passwords, TLS credentials and the external build prerequisites. Only public graphs and selected observations are appropriate for audit. This is for engineering review only.

## Verify the evidence

Use the same isolated prerequisites as above. Run from the extracted review folder. Check SHA256SUMS against an independently authenticated copy first. The recovery proof uses the published #215 audit code. The peer audit uses the installed native reader with signing disabled and checks every block against the pre-transition roster.

```sh
M="$REPO/research/genesis_test/join/native/multiuser/live/continuous/commission"
python3 -I -B "$M/quorum/challenge/audit.py" "$APP" evidence/trial.json.xz --sha256 8c45a65432afa323fe4ef9486654c478dbae23516d02a2e6578f0b6a5cdb3e58
```

Rebuild the extra archive copy from the verified continuity graph and the unconfigured second template using `python3 -I -B src/replay_copy.py Wallet.html evidence/trial.json.xz evidence/trial-ledger.json new.html`. The two archived eleven-block histories use different keys. The live peer exercise is a third isolated history. No history was promoted or joined to the Founder’s installed TEST guest.

## Remaining checks

Run clean Firefox, WebKit/Safari and Edge builds and physical phones. Browser widths here reflect desktop emulation. Use a separately authenticated application release and independent operators on approved external origins. Repeat cold discovery with a fresh device outside the founder network. Retire the host only after independent storage, custody and quorum have survived its removal. No such host retirement or installation is authorized here.

## Inspect the actual exchanged payments

Open SOVEREIGN-TEST-Peer-Receipts.html offline. Select **Verify history** and compare the transfer at block 6 with the transfer at 5. Both wallet addresses are public TEST identifiers. No private wallet material is required.

Dans SOVEREIGN-TEST-Peer-Receipts.html, choisissez **Vérifier l’historique**. Le bloc 6 présente le retour de 11 TEST. Sélectionnez le bloc 5 pour consulter l’envoi initial de 7 TEST. Les deux paiements ont coûté 9 TEST chacun. Il s’agit de reçus historiques sans valeur ni solde utilisable.

Use the same reviewed software as above to verify the compressed graph and regenerate the portable receipt view. Use the unconfigured Wallet.html from the build directory.

```sh
python3 -I -B src/audit_peer.py "$M/archive_trial" "$APP" evidence/peer.json.xz --sha256 9b24f77ecb50d9a6101859189243c71d071af1b320195feb5b9451bc0ae2be11
python3 -I -B src/replay_copy.py Wallet.html evidence/peer.json.xz evidence/peer-ledger.json exchanged.html
python3 -I -B src/check_peer.py "$BUILD/private/chromium" exchanged.html evidence/peer-ledger.json
```

All files are unsigned. Verify the distribution through an independent source before trusting any result. These SHA-256 values identify the exact review artifacts.

```
5ffb7fc5b6278923c6ef72d17fa33fa0bdb90dd32924de06b8351aee2ad7971b  SOVEREIGN-Portable-Wallet-TEST.html
a01a35b22cbdeefd89371cf01169c11f0b5526e257bff3716ce61335780805dd  SOVEREIGN-Check-Wallet-TEST.html
7c2e2caa06ee880f50fa798210aa9304a3601f191e659aca5b0858f430c7902e  SOVEREIGN-TEST-Peer-Receipts.html
b3c9b461a65d1e3a409f8ca293e7c94e40f9e2de138dbfad409ebb10e644323b  SOVEREIGN-TEST-Receipts.html
```

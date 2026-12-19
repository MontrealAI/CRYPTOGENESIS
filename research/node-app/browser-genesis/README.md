# Browser Genesis • disposable TEST only

Private engineering trial. No public route or native settlement. The isolated browser fixture starts with Alice 100 and Bob 0. Each press alternates a transfer of 3 TEST. Save the public proof and record the session fingerprint separately. End the session. Reopen and expand Verify saved proof. Supply the old fingerprint and file. The historical result is separate from the fresh balances. Anyone who controls both inputs can substitute a session. There is no freshness claim for a valid prefix. Never enter wallet material.

Essai local sans valeur monétaire. Chaque ouverture crée une nouvelle session. Enregistrez la preuve publique et conservez l’empreinte séparément. Terminez la session. À la prochaine ouverture, choisissez « Vérifier une preuve » et entrez l’ancienne empreinte avant de sélectionner le fichier. Le résultat historique ne modifie pas les nouveaux soldes.

## Reproduce

Use Python 3.12 with Playwright 1.62 and a recent Chromium supporting Web Crypto Ed25519. The optional third argument is an isolated extracted TEST3 application directory containing bin/node and app/engine/node_modules, with Helia 7.2.1. No runtime installation, package scripts or network access by the page.

```sh
python -I -B build.py /tmp/Browser-Genesis-Private-TEST.html
python -I -B trial.py "$CHROMIUM"
python -I -B trial.py "$CHROMIUM" "$EXTRACTED_TEST3_APP"
```

Two wallet and four voter workers hold temporary nonextractable signing keys. Each replays the history before accepting the next block. Three distinct votes are required. The driver requests all four and has no failure recovery. Voters serialize access to their in-memory lock. The session ends after at most 32 payments. Refreshing destroys the signers. The driver supplies initial trust and all code. No independent operators, reliable broadcast, production consensus, durable journal or native chain compatibility is implied.

The harness drives a browser offline, checks insufficient and repeated votes, altered amount, replay, wrong pin, four invalid spends and conflicting votes. It ends the session before invoking optional storage. The separate adapter copies only the public evidence into a fresh local Helia Light instance after checking replay and expected tip. A second process recovers by CID without the original export, rechecks the bytes and replays settlement. A fresh offline browser verifies the recovered file against the original session pin. No public routing, installed NODE service or live IPFS announcements. See the sibling desktop transport exercise for separately tested libp2p routes. Browser WebRTC and native protocol interoperability remain unqualified.

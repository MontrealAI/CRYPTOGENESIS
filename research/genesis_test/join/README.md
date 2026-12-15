> **Historical reduced protocol only.** Preserved at `0ca8c2b8`. Never use this prototype for a field invitation. [Current native TEST work](native/README.md) runs the pinned v3.3.3 core in browser workers. Field qualification remains open.
>
> **Prototype réduit archivé.** Ne jamais utiliser cette version pour une invitation. [Essais du protocole natif](native/README.md). La qualification sur le terrain reste ouverte.

# SOVEREIGN Ω · Join in browser
## Private JOIN-1 experiment • Valueless TEST

**One-click entry.** The generated Join-in-Browser.html opens a self-contained local lab. Select **Join in browser**, then explicitly start the four local validators. Claim 100 TEST. Pause two seats, send 7 TEST and check pending. Restore the quorum and check the recipient. Six separate browser frames share a single device and an in-page message bus. All blocks are generated on demand. The local lab uses no IPFS. The separate index.html trial uses real WebSocket connections and IPFS retrieval.

**Accès en un clic.** Ouvrir Join-in-Browser.html, puis **Rejoindre dans le navigateur**. Activer les quatre validateurs locaux et recevoir 100 TEST. Suspendre deux sièges, envoyer 7 TEST, puis vérifier la mise en attente. Rétablir le quorum et vérifier le solde du destinataire. Six cadres de navigateur partagent un appareil et un canal local. Les blocs sont créés à la demande. Seul l’essai réseau distinct avec index.html utilise WebSocket et IPFS.

## Operator quick start / Démarrage de l’essai privé

Only the infrastructure operator needs dependencies. This research branch has no production or hybrid rollout step. No secrets or provider directories belong in the repo. Use an unprivileged private workspace. Tested with Node.js 24, Python 3.12, cryptography 50, Playwright and Chromium 158. Use existing C$0 infrastructure. Fees, SOV, production accounts and payments are excluded.

```sh
npm ci --ignore-scripts --no-audit --no-fund
node provider.mjs build /tmp/join-site
export CHROMIUM=/absolute/path/to/chromium
python3 -B rehearse.py /tmp/join-run
python3 -B audit.py /tmp/join-run
python3 -B recover.py /tmp/join-run
python3 -B reader.py /tmp/join-run/h12.html /tmp/join-run/Verify-12-Blocks.html
```

Use an unused run directory. Rehearsal creates fresh browser identities, genesis, signatures and CIDs every time. The delivered evidence is one closed history. A new rehearsal must never be called its continuation.

**Ordinary participants.** Open the authenticated trial link and press Join in browser. Verify the agreed chain and checkpoint. Claim TEST and send it to a participant's displayed wallet address. The recipient address is a payment destination. No peer addresses are needed. A green quorum indicator records a recent signed response and never certifies a payment. Only the verified receipt does that. Wallet keys disappear on reload. Keep the tab open. Never deposit anything valuable.

**Participation ordinaire.** Ouvrir le lien authentifié, puis choisir Rejoindre dans le navigateur. Vérifier la chaîne et le point de contrôle convenus. Recevoir des TEST et utiliser l’adresse de paiement du destinataire. Aucun compte ni siège requis. Une réponse récente du quorum ne confirme pas un paiement. Seul le reçu vérifié fait foi. Les clés disparaissent au rechargement. Garder l’onglet ouvert. N’utiliser aucune valeur réelle.

### Commission a separate private session

1. Each approved site runs its own provider with a fresh private data directory. The supplied server binds only to 127.0.0.1. The local demonstration uses ports 18791 and 18792. An external session needs separate approved HTTPS origins with WSS forwarding, no paid overflow and an independently confirmed contact and time window. No such origins are baked into this code. Check the static app digest independently before use.
2. Four approved participants open the blank site and choose Validator and governance → Prepare a candidate. They give **only the displayed public key** to the coordinator through the approved channel. No secrets are sent. They keep these pages open. For a new test only, run the initial command below once with the four public keys. The file is created exclusively. Compare the exact roster and genesis CID through an independent channel before activation.
3. Send one authenticated link per participant. The two equivalent entry URLs use the same manifest. The alternate origin must be reachable if the first origin disappears. The initial four candidates load the link in their already open candidate panel, check their roster slot, then choose Run a TEST validator. A new tab cannot sign as a previous seat.
4. For a checkpoint, use Save public history. Validate the schema, contents and independently retained digests before pinning. The packer is an operator tool for trusted exports only. It does not authorize a history. Copy the CAR to each approved site's private import directory with a temporary name and rename atomically to a .car suffix. Check every pin and fetch independently using the manifest CIDs before distributing the new link. Never import a browser profile. Only public checkpoint, blocks, receipt map, genesis and app are intended for these CAR files.
5. For a seat change, ask each incoming observer to prepare a fresh key, select the seat and prove candidacy at the **same tip**. Give the signed public proofs to the leader. The leader enters a JSON motion of the form `{"kind":"rotate","joins":[...proofs]}`. Only one seat or all four may change. Three current seats must inspect and approve the proposal, including the exact incoming keys. Each new signer must explicitly opt in after the change. For an upgrade use `{"kind":"upgrade","version":2}` and subsequently version 3. The designated leader is the seat at current height modulo 4, numbered from zero.
6. Before a planned full pause, certify four fresh public keys from standby candidate tabs. Close all old validator tabs. Keep the non-signing standby candidates open. Verify the archived receipt on a clean browser, then activate a lawful quorum including the next leader. If the designated proposer or quorum is permanently lost without a prior handover, stop. IPFS cannot restore signing authority. Never recreate a signer from a saved profile.

**Coordination.** Chaque site autorisé conserve son propre stock Helia. Les quatre candidats préparent leur clé et communiquent uniquement la clé publique. Le coordonnateur vérifie la liste et diffuse un lien authentifié après contrôle indépendant de la genèse. Les candidats chargent ce lien dans le même onglet et choisissent Activer un validateur TEST. Avant une pause complète, faire approuver les quatre nouvelles clés à la même hauteur. Garder les candidats en attente ouverts, fermer les anciens validateurs, vérifier le reçu sur un navigateur vierge, puis activer la relève. Si le prochain responsable ou le quorum est perdu sans relève autorisée, rester à l’arrêt. Ne jamais copier de clés, de journaux ou de profils vers IPFS.

```sh
# Run each in a separate terminal for local use
node provider.mjs serve /tmp/site-A 18791
node provider.mjs serve /tmp/site-B 18792
# Once, with the four approved public keys
python3 -B invite.py /tmp/origin.json --new "$A" "$B" "$C" "$D" --origins http://127.0.0.1:18791 http://127.0.0.1:18792
# Export directory must exist
node provider.mjs pack /tmp/join-site "$EXPORT"
python3 -B verify.py "$EXPORT" "$GENESIS_CID" "$CHECKPOINT_CID"
python3 -B invite.py /tmp/origin.json --origins http://127.0.0.1:18791 http://127.0.0.1:18792 --recovery "$EXPORT" "$CHECKPOINT_CID"
```

## Exactly what runs

**JOIN-1** uses an independent TEST genesis, canonical ASCII JSON, 100,000 whole valueless units and SHA-256 domain-separated commitments. A wallet can claim 100 units once per disposable address. There is no real-world identity test or scarcity claim. Signatures are Ed25519 via Web Crypto with separate wallet, enrollment, proposal, vote and heartbeat domains. The signed leader proposes one action at a time. Honest voters verify the transaction, nonce, balance, previous tip, rules and resulting commitments. They lock one vote per height before signing. Any browser with three distinct votes from the parent roster can certify. Displayed balances and receipt IDs derive only from replay. A hold debits the payer and locks the exact transfer for subsequent release to the original recipient by anyone. No refund policy is included.

**Limits.** The four-seat experiment assumes at most one faulty signer. Fixed rotating leaders, no timeout view change, one proposal lock, no general transaction queue, no fee schedule, no PQ or hybrid signatures, no validator economics, no native Compute and no native sustained-round seals. A stalled leader, conflicting proposal lock or lost quorum can halt progress. Retry pending requests if another transaction took the slot. Version 2 adds post-execution state commitments. Version 3 also commits to the receipt map. These two known transitions do not establish general upgradeability. JOIN-1 signatures and blocks are incompatible with production. The 64-block study bound is local to this experiment.

**Custody.** Each validator key is generated as a non-exportable volatile CryptoKey. No private key or journal is sent. Origin-local IndexedDB holds public chain history and strict-durability vote locks keyed by chain, signer, height and phase. Lost signing state disarms the signer. Page lifecycle exit retires the key. Restoring ordinary persistent storage cannot recover an ephemeral signing key. Whole-process cloning, browser compromise, hardware isolation, sudden mobile suspension and OS-level snapshot rollback were not qualified. Use fresh governed replacement after uncertainty.

**Discovery.** Both outbound WebSocket connections use /mesh on the supplied origins. Frames are relayed unchanged, with no ledger, history choice, signing or transaction API in either relay. Client logic verifies and reconciles all accepted messages. Relays can observe, delay or drop messages. A reachable shared path is necessary. Behind NAT or cellular the intended path is outbound HTTPS/WSS. No port forwarding, WebRTC, TURN, DHT or inbound socket is assumed. If both relays fail, this trial loses live communication. If the link's static origin is down, use its authenticated mirror. Browser plus IPFS plus WebSocket relays is the accurate description.

**Storage.** Two local Helia Light instances use separate filesystem blockstores, pin stores and trustless raw HTTP gateways. CIDv1 raw SHA-256 blocks are listed as five roots in each CARv1. The browser verifies bytes before decoding, replays from the selected genesis and checks the independently selected height and tip. Local retained floors prevent rollback within an intact profile. No public DHT advertising, public gateway or outside pinning is used. The versioned invitation is a trust input. Authenticate it and the application outside the delivery origin. It proves a historical lower bound and cannot establish that no later history exists.

References include [IPFS in web applications](https://docs.ipfs.tech/how-to/ipfs-in-web-apps/) and [raw HTTP gateway retrieval](https://docs.ipfs.tech/reference/http/gateway/).

# JOIN-1 · Full signing recovery · isolated TEST

See [process restart, boot and recovery](OPERATIONS.md) for the separate single-host service exercise.

The current drill includes the clean-stop recovery changes from the supplied TEST patch. Its 42-file kit matched [the manifest](evidence/r4/kit.json). The earlier one-worker findings below are historical. Do not deploy these fixtures to the retired room. See [the room decision](../community/README.md).

**Essai local de reprise.** Le contrôleur, les trois signataires actifs et le navigateur témoin ont été fermés puis rouverts sur le même ordinateur. Le portefeuille a été restauré dans un nouveau contexte à partir d’une sauvegarde chiffrée. Une panne brutale ou la perte de l’hôte n’est pas couverte.

From this directory, use Python 3.12, the prerequisites in [live](../README.md), Wasmtime 51.0.0 and Chromium with persistent profiles. The successful local browser was 158.0.8127.0. Use an isolated private directory with space for browser profiles and SQLite. CHROMIUM is the absolute path to the executable. No wallet recovery, browser profiles, or signing state belong in public files.

~~~sh
umask 077
export PYTHONPATH="$PWD/..:$PWD/../..:$PWD/../../../web:$(git rev-parse --show-toplevel)"
D=$(mktemp -d)
python ../standing/assemble.py "$D/base"
python prepare.py "$D/base" "$D/r4" > "$D/kit.json"
cmp evidence/r4/kit.json "$D/kit.json"
python pins.py "$D/r4"
python -m unittest test_restart
python drill.py "$D/r4" "$D/run" --chromium-process "$CHROMIUM"
python audit.py "$D/run"
mkdir "$D/replay"
xz -dc evidence/r4/trial.json.xz > "$D/replay/trial.json"
cp evidence/r4/observations.json "$D/replay/"
python audit.py "$D/replay" | cmp - evidence/r4/native.json
~~~

The 770 files in core.zip match the native source files. [Source pins](evidence/r4/native-pins.json) record the package, selected native Git blobs and the older profile admission reference. The partial browser execution adapter remains restricted. Signatures, admission, certificate verification, state changes and settlements are independently replayed. Recovery and viewer observations are harness measurements. The evidence contains only the public signed history and the state fields used in the audit. Each new fixture generates new identities.

The first two Chromium attempts crashed before or during the first grant. A persistent WebKit attempt stopped after the grant. The successful isolated Chromium rerun closed the controller, witness and three signer browsers after block 3, refused invalid journal pins, and authenticated the original tip before signing. It restored the 84 TEST balance and original receipt with four negative backup checks. The next 5 TEST payment plus 9 TEST fee left 70. Funding locked 40 TEST. The observer missed blocks 6 and 7 and recovered both. Settlement at 9 cleared escrow. A fresh reader reverified the old payment after every prior browser closed. The loopback proof server stayed up for that drill.

## Earlier one-worker revision

The original instructions and manifests below belong to commit 512832fe8f5897bed0aadecdeb68af6b5f3c02e1.

# JOIN-1 · Private WebKit validator restart

This directory is an isolated regression for valueless TEST. No public service is started. No secrets, profiles or balances come from the [retired original](../standing/retired/README.md). Do not deploy this kit. A new test fixture cannot restore a community wallet.

**Essai privé sur un seul ordinateur.** Le test redémarre le processus de validation dans un nouveau Web Worker. Le profil du navigateur et la page du détenteur restent ouverts. Aucun transfert depuis les archives. Aucune invitation à un réseau permanent.

## Reproduce

Use Python 3.12, native Wasmtime 51.0.0, a working Playwright WebKit 26.5 installation and the [pinned reader prerequisites](../standing/RECOVERY.md). From this directory run the following with the checkout root and native modules on the import path.

```sh
export PYTHONPATH="$PWD/..:$PWD/../../../web:$(git rev-parse --show-toplevel)"
D=$(mktemp -d)
umask 077
python ../standing/assemble.py "$D/base"
python prepare.py "$D/base" "$D/kit" > "$D/kit.json"
cmp evidence/kit.json "$D/kit.json"
python -m unittest test_restart
python drill.py "$D/kit" "$D/run"
python audit.py "$D/run"
```

The drill binds to loopback only. It uses isolated browser contexts and the PR's actual post-quantum signatures, native ledger, checkpoint and settlement rules. One administrative domain controls all roles. The driver routes signed messages and explicitly triggers each observation. Only A/B/C vote in a four-seat roster. All three are needed, including restarted A. No timing or capacity result is implied.

## Exact boundary

1. A fresh browser worker generates an independent non-extractable Web Crypto HKDF key for seat A. The test derives the two suite seeds locally. No key or raw database passes through the controller.
2. After a completed certificate, verify the journal and refuse an active round or a missing member. Close SQLite and save its local files and the CryptoKey in a strict IndexedDB transaction. Disable the old worker before handing back a public state commitment and a journal digest.
3. Terminate the worker, wait for its browser lock to be released, reject an incorrect digest and reopen with the correct one. The handoff is consumed before opening the node. Errors halt the test. A new worker restores the databases, resolves the signing policy and verifies the chain, member, height, tip and state before participating again.
4. A separate guest worker is terminated and recreated. Its parent page retains the encrypted seed and local wrapping key. The fresh worker replays the prefix, checks the old payment, then signs another payment. This is a same-page recovery test. Physical device migration and imported backup files are separate tests.
5. The no-wallet viewer uses the streamed native verifier. It reads a pending transaction ID before the test driver starts consensus. The viewer changes the displayed status only after verifying the certified history. It disconnects after funding and reconnects after two more certificates. Reads of the same head must not duplicate events. The audit compares all observed IDs and receipts to independent replay.

The SQLite snapshot contains no key export. Browser-local storage and Web Locks are one trust domain. The controller keeps the current digest in memory. Loss of the entire profile, a copied or rolled-back profile, an unclean crash, hostile same-origin code and multi-host exclusivity are outside this test. A clean one-seat handoff cannot authorize standing operation. Custody of the remaining seats, witnesses and service recovery still needs commissioning. There is no cross-domain IPFS or public HTTPS test in this directory.

## Earlier findings

All histories here are unrelated private test fixtures. In [early.tar.xz](evidence/early.tar.xz) the first two numbered records retain the initial h2 stop. Native reopening refused the restored node directory permissions. The corrected worker creates private directories with mode 0700 and restores files with mode 0600. No native check was disabled. The next fixture (short.json) certified h3 with the restarted worker. See [earlier receipt IDs](evidence/precursors.json).

The third run (interrupted.json) stopped after h5 with **40 TEST still in escrow**. The viewer had already been disconnected before the h5 read. See [native replay](evidence/interrupted.json) and the [schedule correction](evidence/fix-order.diff). Nothing settled on that interrupted history. The first standalone boundary unit test lacked the worker's Path import. The test now supplies that same worker global.

Early archive SHA-256 is `28914d311e2b58ec0ac1a2a074d3bb4ffc4fbf6964e2015abb629e7e1fa2f42c`. Controller hashes for the first two runs and the interrupted run were `bfe07ce27b499eca088ddca4da49c786c70c33ea7e3053c6d3e403f01f5cdae6` and `6fc8160523e4941858bf874dd3ada151c4f9690c892b24354f39a1408f66a73a`, respectively. The recovered BrowserCrypto policy, CIDs, state transitions and certificates are replayable. Worker termination and viewer transport observations are local test observations, not facts attested by the chain.

## Completed nine-block private run

[Certificate, transaction, CID and settlement table](evidence/results.json) · [Controller observations](evidence/observations.json) · [Signed history](evidence/trial.json.xz) · [Exact worker kit](evidence/kit.json)

The viewer checked h1 and saw Pending followed by Finalized at h2–5 and h8–9. It failed to read the feed at h6 and h7 with its browser context offline, then caught both certificates on the same page before h8. A duplicate read after every successful observation added no receipts. The restored holder verified its h3 receipt at 84 TEST and nonce 1, then sent 5 plus 9 at h4 to reach 70 TEST and nonce 2. The fixture sponsor funded 40 at h5. Alice submitted, Bob approved, the sponsor accepted and Alice settled at h9.

Replay without the signing workers, from this directory with the same Python path. The observations document the instrumented client. The independent verifier re-executes the public proofs and tests their consistency with those observations.

```sh
mkdir "$D/retained"
xz -dc evidence/trial.json.xz > "$D/retained/trial.json"
cp evidence/observations.json "$D/retained/"
python audit.py "$D/retained" > "$D/replayed.json"
cmp evidence/results.json "$D/replayed.json"
```

SHA-256 of the compressed signed history is `ed82b036fcc3ef15b98506f9271afb775c531867d12b40a4d2140a6027e2df63`. The controller, client and sequence are outside the worker kit. They are pinned by this Git revision.

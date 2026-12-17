# BROWSER GENESIS · Relève des validateurs / Validator handoff

**Private, disposable TEST only. One Linux host. No public access.**
**Essai privé sans valeur sur un seul ordinateur. Aucun accès public.**

The offline #241 mini-ledger remains separate. This is a continuation of #242 with the original native JOIN worker, message formats, validator stores and replay rules. EVIDENCE.json records the earlier six-block trial. Do not use it as a pin for a fresh run.

| Height | Required observation |
| --- | --- |
| 1 | Alice sends 7 TEST to Bob. Two seats stay pending for three polls. Both reopen their existing local journals and reject a second admission of the identical envelope as a duplicate. Restore all four. A separate browser context verifies the native receipt before any NODE seat exists. |
| 2–5 | Governance replaces a, b, c, d in order. Each new process generates and proves its own keys. The old context closes before its replacement binds and replays. |
| 5 | Stop the initial web origin. A clean reader verifies the prefix before the transport test. The original proof endpoint stops after replication. A reopened Helia replica serves through a circuit relay. A new Chromium process verifies the recovered first receipt against retained pins. |
| 6 | Enroll a fresh browser customer with a sponsored 100 TEST. The new roster certifies this enrollment. |
| 7 | The customer sends 5 TEST to Alice. Verify both settlements and every transition in a fresh browser and separately without signing keys. |

The controller forwards native frames in a lab. It collects the first native seal, checks matching tips and exact envelope inclusion, and drives fault timing. The protocol orders the transaction and signs the certificate. The original browser **wallet** remains available as the disposable sponsor, governance and witness fixture. No original validator remains after block 5. A replacement static origin on the same computer serves the same files. This is neither a physical outage nor independent organizational custody. The observer uses the same rule implementation through a different crypto backend. The two transport tests exercise historical proof delivery only. No validator traffic travels over libp2p. GossipSub hints nominate archives. Receivers must verify them.

## Reproduce privately

Prepare the existing [JOIN runtime](../../../genesis_test/join/native/README.md) and the [pinned transport inputs](transport/README.md). Use the exact browser assets in viewer.sha256. The test needs a disposable unprivileged account, Chromium, Python 3.12 with Playwright, OpenSSL 3.5 and the pinned Node.js runtime. Keep only reviewed public assets in the static browser directory. Avoid running multiple Chromium suites concurrently on memory-constrained hosts. Set CHROMIUM and NODE to the executable paths.

```sh
set -eu
root=$PWD
demo=$root/research/node-app/browser-genesis/native-handoff
web=$root/research/genesis_test/join/native/web
result=$(mktemp -d)
(cd "$web" && sha256sum -c "$demo/viewer.sha256")
"$NODE" "$demo/transport/prepare.mjs"
python3 -I -B "$demo/newcomer.py" --source "$root" --browser "$CHROMIUM" --node "$NODE" --receipt "$result/native.json"
```

Retain CHAIN and SHA separately from the printed PASS line. In a detached review, independently authenticate both before using the archive. No trust is inferred from a downloaded file naming its own network.

```sh
python3 -I -B "$demo/verify_routes.py" "$result/native.json" "$result/check" --source "$root" --node "$NODE" --chain "$CHAIN" --sha256 "$SHA"
python3 -I -B "$demo/viewer.py" "$web" "$result/native.json" "$SHA"
```

**Verify history** runs the native verifier in a browser worker. Check block 1 and block 7. A loopback server supplies files to this computer only. Stop it with Ctrl+C. The viewer cannot submit payments. To package the viewer privately, use package_viewer.py with the web directory, checked archive, digest and a fresh ZIP path. Test the extracted folder with test_viewer.py followed by its path, archive digest and Chromium executable.

**Vérifier l’historique** lance le vérificateur natif dans votre navigateur. Vérifiez les blocs 1 et 7. Les blocs 2 à 5 remplacent les quatre validateurs. Au bloc 6, une nouvelle personne reçoit 100 TEST. Au bloc 7, elle envoie 5 TEST à Alice et paie 9 TEST de frais. Les soldes historiques n’ont aucune valeur monétaire. Le serveur local fournit les fichiers sur cet ordinateur seulement. Fermez-le avec Ctrl+C.

Physical devices, authentication of the first load, cellular Safari, separate operators and networks, browser suspension, Internet reachability, operational installer signing and live consensus failover require separate evidence. No existing chain or installed profile is an input.

The shared mirror stream deadline is 90 seconds. A failed prefix transport may retry once on a new replica directory. Each certified block leaves a public progress file next to the requested output. These files cannot resume a signer. For the final archive, verify_routes.py checks a cold read, direct TCP, two distinct relay identities and a one-use loopback HTTP gateway. The gateway reads the single CID from Helia and rejects repeated use. Timings cover transfer to memory after route setup. Every file is rechecked by the native verifier. All four routes use one local replica.

For diagnostics only, the viewer also supports a pinned two-block progress file. Pass 2 as the final argument to test_viewer.py for this case. The screen explicitly reports a partial run with no second payment. Never treat this as a successful handoff.

After verifying delivery and extracting the viewer, run the Chromium lifecycle test with the extracted directory and the verify_routes.py output directory.

```sh
python3 -I -B "$demo/test_resume.py" "$extracted" "$result/check" "$SHA" "$CHROMIUM"
```

This freezes the viewer for two seconds and disables connectivity. It requires a refusal when offline, then a verified retry. It stops the primary loopback origin, checks that prior results clear, then manually opens another origin with the replacement-relay copy in a fresh process. Both identities must equal the native audit. It does not suspend a validator or establish automatic browser discovery. NEWCOMER.json records one private success. Its pins are unique to that run.

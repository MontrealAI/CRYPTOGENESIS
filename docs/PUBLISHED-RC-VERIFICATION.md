# Verify the published valueless RC

The RC.6 consumer selects `sovereign-testnet-v0.1.0-rc.6`. Its verification branch starts at the independently selected immutable release commit on canonical `main`. After publication, creating or updating `verification/sovereign-testnet-v0.1.0-rc.6` starts three fresh GitHub-hosted runners with read permissions. The Linux runner obtains separate producer heads and replays native account expansion, the Wasm and Prague programs, the 159-contract storage qualification, the Prague runtime transition and Frontier Capture. [RC.4 download](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-testnet-v0.1.0-rc.4) · [Frontier Capture](PROOF-OF-FRONTIER-CAPTURE.md)

Après la publication de la RC.6, la branche `verification/sovereign-testnet-v0.1.0-rc.6` part de la révision immuable confirmée. Trois machines GitHub distinctes téléchargent et authentifient les fichiers. Linux utilise les têtes publiées séparément pour rejouer l’expansion du registre natif, les calculs Wasm et Prague, la qualification des 159 contrats, la transition Prague et la preuve de capture de frontière. [Programmabilité](UNIVERSAL-PROGRAMMABILITY-FR.md) · [Preuve de capture de frontière](PROOF-OF-FRONTIER-CAPTURE-FR.md)

Each runner compares the branch's common ancestor with `main` against the published tag, downloads the release files for its platform and authenticates the manifest against the publisher workflow, signed source commit and release branch. A separately pinned public Git commit supplies the Network 001 archive digest, chain ID, height and terminal tip.

| Runner | Work performed on downloaded bytes |
| --- | --- |
| Linux x86-64 | Entire release inventory, source and documentation reproduced from Git, OCI config and layer hashes, off-checkout wheel, installed wallet, downloaded validator ELF and historical replay. Original main-push artifacts supply separate checkpoints for rights, metered use, payments, governed evolution, programmability and monetary arithmetic. |
| macOS | Installed application bundle, off-checkout wheel, native provider diagnostics, historical replay and desktop wallet journey with local validator peers. The app uses the documented Homebrew prerequisites. |
| Windows x64 | Installed self-contained wallet, wheel with the bundle's native libraries, historical replay and desktop wallet journey with the Windows signed-certificate fixture. |

All wallets exercise valueless funding, transfer, exact retry, rotation and recovery. The Linux and macOS browser journeys start four local mTLS peers. A passing Linux replay establishes agreement with the separately obtained checkpoints and canonical code. Producing and verifying those checkpoints on the same hosting platform shares a trust dependency. The verification run creates no new financial authority.

Retain the verification-run URL and its commit together with the three `published-rc-consumer-*` job archives. The files record the immutable release ID, source, platform, digests and native observations. The Linux archive also contains the upstream producer IDs and replay results. A job may upload partial diagnostics after failure. Require three successful jobs before reporting a three-platform result.

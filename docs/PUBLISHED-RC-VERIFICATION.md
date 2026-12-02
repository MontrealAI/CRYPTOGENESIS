# Verify the published valueless RC

The RC.2 consumer selects `sovereign-testnet-v0.1.0-rc.2`. Its verification branch must start at the independently selected immutable release commit on canonical `main`. After publication, creating or updating `verification/sovereign-testnet-v0.1.0-rc.2` starts three fresh GitHub-hosted runners with read permissions. The Linux runner also fetches a separate native account head from the exact-source producer and validates the published certificates and snapshot beyond 32,768 accounts.

Après la publication de la RC.2, la branche `verification/sovereign-testnet-v0.1.0-rc.2` part de la révision immuable confirmée. Trois machines GitHub distinctes téléchargent et authentifient les fichiers. Linux vérifie aussi l’historique natif des comptes et son instantané à partir de la tête publiée séparément par le producteur. [Capacité et reprise](NATIVE-ACCOUNT-STATE-FR.md)

Each runner compares the branch's common ancestor with `main` against the published tag, downloads the release files for its platform and authenticates the manifest against the publisher workflow, signed source commit and release branch. A separately pinned public Git commit supplies the Network 001 archive digest, chain ID, height and terminal tip.

| Runner | Work performed on downloaded bytes |
| --- | --- |
| Linux x86-64 | Entire release inventory, source and documentation reproduced from Git, OCI config and layer hashes, off-checkout wheel, installed wallet, downloaded validator ELF and historical replay. Four original main-push Actions artifacts supply seven additional checkpoints for rights, metered use, payments, native evolution and monetary arithmetic. |
| macOS | Installed application bundle, off-checkout wheel, native provider diagnostics, historical replay and desktop wallet journey with local validator peers. The app uses the documented Homebrew prerequisites. |
| Windows x64 | Installed self-contained wallet, wheel with the bundle's native libraries, historical replay and desktop wallet journey with the Windows signed-certificate fixture. |

All wallets exercise valueless funding, transfer, exact retry, rotation and recovery. The Linux and macOS browser journeys start four local mTLS peers. A passing Linux replay establishes agreement with the separately obtained checkpoints and canonical code. Producing and verifying those checkpoints on the same hosting platform shares a trust dependency. The verification run creates no new financial authority.

Retain the verification-run URL and its commit together with the three `published-rc-consumer-*` job archives. The files record the immutable release ID, source, platform, digests and native observations. The Linux archive also contains the upstream producer IDs and replay results. A job may upload partial diagnostics after failure. Require three successful jobs before reporting a three-platform result.

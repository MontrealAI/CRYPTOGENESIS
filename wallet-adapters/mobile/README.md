# Native mobile wallet companion

## English

Import a verified account snapshot, inspect its exact native balance, share its chain-bound receiving address as text or QR, or prepare an unsigned transfer for the native wallet. The Android Activity and iOS SwiftUI app work offline. The phone holds public account information only. It imports a historical snapshot at a stated height. Supply the SHA-384 fingerprint obtained separately from a trusted wallet.

On a trusted desktop, run the exporter at the reviewed source revision. The input pins must have been authenticated independently. The exporter checks each native round seal and the terminal state root before it writes the selected account and the native transfer fee. Keep the fingerprint on a second trusted channel. Never use a fingerprint supplied by the same unknown sender as the snapshot.

```sh
python -m qualification.mobile_watch --history ./certified-history --pins ./trusted/terminal.json --account member --output account.watch
```

Paste the exact contents of `account.watch` and the 96-character fingerprint in the mobile app. The SHA-384 fingerprint authenticates the exported bytes. The desktop performs the native dual-family finality verification. The phone displays the account, balance and fee at the recorded head. When a newer head for the chain has been stored, older snapshots and conflicting snapshots at the same height are refused. Clearing app data clears this local history. Every accepted receiving QR encodes the same `sovereign:v1` address as the native wallet.

To propose a transfer, enter the recipient's full native address and an amount in base units. Copy the unsigned proposal into the desktop wallet's transfer-handoff importer. The wallet reconstructs it against the current certified state for review, signing and submission. No mobile key or standing authorization is created. The mobile snapshot carries the native account balance only. Device signing, portable vault recovery, live mobile sync, sponsorship selection, token/NFT/Ω Asset interfaces and physical hardware wallet operation remain separate commissioning items.

### Android

The Linux x86-64 build uses a JDK 21 runtime with the compiler module and `keytool`, Python 3.12, and pinned AAPT2, D8, APK signature tooling, Android compile-time APIs and ZXing. The build downloads public dependencies by digest. The package requests no permissions. The supported installation floor is Android 8.0 (API 26).

```sh
python wallet-adapters/mobile/android/build.py --cache ./build-cache --output ./watch-unsigned.apk
python wallet-adapters/mobile/android/qualify.py --history ./certified-history --pins ./trusted/terminal.json --cache ./build-cache --out ./new-results --account member --recipient supplier
```

The qualification command checks two clean builds, the Java reader, exact amount handling and QR decoding. It asks the native wallet to reconstruct the unsigned transfer. The sample account must have sufficient funds for one unit plus its fee. The command produces a disposable test-signed APK, checks its v2 and v3 signatures, and discards the test signing key. A production release needs owner-controlled signing, update keys, physical-device validation and authorization. The APK signature authenticates its package distribution only.

With Maven and JDK 21, run the Android API 28 Activity test against the same results. It opens the actual Activity under Robolectric, enters the public snapshot and independent pin, copies the receiving address, prepares a transfer, reopens the saved snapshot and refuses an altered snapshot.

```sh
python wallet-adapters/mobile/android/ui-test/run.py --cache ./build-cache --evidence ./new-results --recipient supplier
```

### iOS

Open `ios/SovereignWatch.xcodeproj` on a Mac with Xcode and the iOS SDK. Select the `SovereignWatch` target for an iOS 16 or later simulator. Physical installation requires an authorized signing team and provisioning profile. Compare the received address and transfer proposal against the same desktop history. Verify VoiceOver, actual QR scanning, backgrounding and rollback handling on the physical target before release.

## Français

Le compagnon mobile natif permet de vérifier un relevé historique, de consulter le solde et les frais en unités exactes, d'afficher l'adresse de réception et son code QR, et de préparer une proposition de virement non signée. Aucune clé privée n'est transférée sur le téléphone.

Sur un ordinateur de confiance, utilisez la commande d'exportation ci-dessus avec des références terminales authentifiées séparément. Le portefeuille vérifie la finalité native et la racine d'état. Transférez le contenu du fichier `account.watch` sur le téléphone et communiquez son empreinte SHA-384 par une seconde voie de confiance. L'application vérifie cette empreinte et affiche la hauteur du bloc. Elle refuse un relevé antérieur ou contradictoire pour la même chaîne tant que ses données locales sont conservées.

Pour préparer un virement, saisissez l'adresse de réception complète et le montant en unités de base. Copiez la proposition dans le portefeuille natif sur l'ordinateur. Celui-ci la reconstruit à partir de l'état certifié actuel avant la signature et l'envoi. Le paquet Android d'essai utilise une clé jetable. La publication exige une signature de distribution autorisée et des essais sur appareil. Le projet iOS exige Xcode pour la compilation, puis une équipe et un profil de provisionnement autorisés pour l'installation physique.

## Native simulator and emulator qualification

The focused watch-only workflow uses a fixed public payer snapshot from the immutable RC.5 four-validator archive. The reference job replays 14 native certificates and checks the unsubmitted one-unit handoff to the public collector account against the desktop wallet. Each native job tests the same pinned bytes. The Android API 35 emulator installs the actual Activity and an instrumentation package signed together with a disposable package key. It copies the receiving address and unsigned JSON, reopens the stored snapshot and refuses changed input. The iPhone simulator runs the shipping SwiftUI target with XCUITest. It exercises the ordinary verification interface, saved snapshot and transfer button. The host compares the actual simulator pasteboard with the reference JSON. Each platform reports its model or system fingerprint, SDK, source commit, public data fingerprint, handoff and elapsed time. The jobs retain diagnostics on failure. Physical phones, camera scanning, device signing, secure hardware custody, distribution signing, submission and store release require separate evidence.

Run the reference with the pristine public **native-readiness-4.zip** whose SHA-256 is recorded in **qualification/public-watch.json**. Both native commands require Python 3.10+. The Apple command discovers a compatible installed iPhone runtime, creates a fresh simulator and removes that simulator after the test. The Android command requires a booted disposable emulator and the Android 35 SDK/build-tools 35.0.0. It refuses a non-emulator serial. The Linux Activity test under Robolectric documented above is a separate JVM observation.

~~~sh
python3 -B wallet-adapters/mobile/qualification/reference.py --archive /path/to/native-readiness-4.zip --out /tmp/desktop-watch-reference
python3 -B wallet-adapters/mobile/qualification/ios_simulator.py --out /tmp/ios-watch-result
python3 -B wallet-adapters/mobile/qualification/android_emulator.py --sdk /path/to/android-sdk --serial emulator-5556 --cache /tmp/watch-build-cache --out /tmp/android-watch-result
~~~

The read-only CI workflow runs on a **qualification/mobile-watch-*** branch, on a pull request touching the mobile source, or by manual dispatch once present on the default branch. Public release and device references are listed below.

- [Frozen RC.5 release](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-testnet-v0.1.0-rc.5)
- [GitHub-hosted Xcode and iPhone Simulator inventory](https://github.com/actions/runner-images/blob/main/images/macos/macos-15-arm64-Readme.md)
- [Android Emulator command line](https://developer.android.com/studio/run/emulator-commandline)
- [Android instrumentation from the command line](https://developer.android.com/studio/test/command-line)

### Qualification sur simulateurs natifs

Le contrôle de référence ouvre l’archive publique immuable RC.5, vérifie 14 certificats et reconstitue la proposition non signée dans le portefeuille de bureau. Sur iPhone simulé, XCUITest pilote l’application SwiftUI, la vérification du relevé, sa réouverture et la copie du virement non signé. Le contrôle lit et rapproche le véritable presse-papiers du simulateur. Sur l’émulateur Android API 35, le processus d’instrumentation installe et exerce l’Activity, vérifie le presse-papiers, la récupération après réouverture et le refus d’un relevé altéré. Chaque essai conserve son commit, son environnement et ses résultats. Un appareil physique, sa caméra, la garde des clés et la diffusion par les boutiques exigent leurs propres essais et autorisations. Aucune opération financière n’est soumise.

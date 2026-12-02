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

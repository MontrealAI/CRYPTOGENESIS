# Participate in CRYPTOGENESIS Ω

[Français](#français)

Extract the participant ZIP. Open **START-HERE.html** in a current browser. The included view works offline without an installation or login. Keep its `participant` directory alongside the page. The four desks let you follow the original native archive, prepare a public transfer request, run a private rehearsal and reproduce the evidence.

| Desk | What you can do |
| --- | --- |
| Explorer | Move between genesis and any of the 19 native blocks. At blocks 3 and 16, inspect the retired family, quorum, exact signers and account balances. The terminal state holds 963 units in alice and 37 in bob. |
| Wallet | Select accounts and an amount at the archived head. Examine and download an unsigned, nonce-bound request. Use **Reproduce** to check it with the public verifier. For a finalized transfer on a freshly funded local network, follow **Try a live local wallet**. |
| Operate | Run the GENESIS demonstration, replay its public history and locate the signed migration rehearsal. The deployment runbook identifies the assignments, independent pins, systemd staging paths and acceptance evidence for each real operator. |
| Reproduce | Rebuild the native explorer data from the signed governed archive. Compare the output byte for byte. Inspect the external review package and record the exact revision, devices, trust assumptions and findings. |

Open the page directly from disk or serve only a public copy of the edition. The browser makes no background network requests. Opening the local wallet link is an explicit navigation to a service you started on loopback. Wallet credentials, witnesses, transport keys and validator databases belong outside any web root. The local GENESIS wallet and the archived experimental native chain have separate genesis identities.

## Reproduce the edition

1. Verify the release commit through your independent channel. The participant ZIP includes these public certificates. For a source-only checkout, unpack the EMERGENCE evidence ZIP so `evidence/chains/governed-four/` contains its public genesis, proof of possession, JSONL ledger and 19 round seals. Retain the original evidence ZIP and its checksum. The archive used for this example has SHA-256 `f957eeec2fd33b3200dda5730c050398fc2bd5b0b20af04933c4fba0f43b851c` for `ledger.jsonl`.
2. Obtain the pinned reference archives and the Linux public-verifier build prerequisites. Use the commands in the **Reproduce** desk. They set the exact two-hash chain and terminal identities and invoke the existing verifier-only SQIsign and FAEST implementations. Byte-for-byte equality with `participant/history.js` establishes reproducibility of the included view. [Reference verifier build](EMERGENCE-RESERVE.md)
3. A reviewer can reconstruct a separate public edition for another governed archive. Generate a new data file with `python3 -m qualification.participant_snapshot PUBLIC_DIR --chain-id CHAIN --tip TIP --sqisign-archive SQ --faest-archive FA --output NEW_FILE`. Keep the approved source edition and original data intact. Replace only the data in a separate copy of the edition, update the campaign-specific editorial copy and reproduction path, and review that copy before distribution.

The viewer and request draft contain public data only. The verifier checks both certificate layers and the exact final state before writing a new output file. Signer source independence, physical custody, cross-provider operation and production launch require separate evidence.

## Français

[Guide français des exploitants et des réviseurs indépendants](EVOLUTION-EXPLOITATION.fr.md)

Décompressez la distribution complète et ouvrez **START-HERE.html** dans un navigateur récent. Choisissez **Français**. Conservez le dossier `participant` à côté de la page. La consultation se fait hors ligne, sans installation et sans compte.

| Espace | Ce que vous pouvez faire |
| --- | --- |
| Explorateur | Consultez la genèse et chacun des 19 blocs natifs. Aux blocs 3 et 16, examinez les retraits, le quorum, les signataires et les soldes. Au dernier bloc, alice conserve 963 unités et bob 37. |
| Portefeuille | Préparez une demande de transfert non signée à partir de l’état final, téléchargez-la et faites-la vérifier dans **Reproduire**. Pour finaliser un transfert sur une nouvelle chaîne locale, suivez **Essayer le portefeuille local**. |
| Exploiter | Lancez l’essai GENESIS et rejouez son historique public. Retrouvez les commandes de migration native, les attributions des rôles, les engagements de confiance et les fichiers à installer sur chaque hôte autorisé. |
| Reproduire | Reconstruisez les données de l’explorateur à partir de l’archive signée, comparez les octets et accédez au dossier de révision externe. Consignez la version exacte, le matériel, les hypothèses et les résultats de l’examen. |

Le navigateur ne fait aucune requête réseau en arrière-plan. Le lien vers le portefeuille local ouvre le service que vous avez lancé sur votre propre machine. Gardez les clés et les journaux de signature hors de tout répertoire publié. Le portefeuille GENESIS local et la chaîne native archivée utilisent des genèses distinctes.

Pour reproduire l’édition, vérifiez la révision auprès de votre canal indépendant. Le ZIP de participation comprend les certificats publics. Pour une copie du code seul, décompressez les preuves EMERGENCE de sorte que `evidence/chains/governed-four/` contienne la genèse publique, la preuve de possession, le registre JSONL et les 19 certificats de ronde. Conservez le ZIP d’origine et son empreinte. Préparez les archives de référence SQIsign et FAEST et l’environnement Linux indiqué dans le guide. Les commandes de l’espace **Reproduire** vérifient les deux couches de certification et comparent les données générées octet par octet. Cet essai porte sur un hôte et des unités sans valeur. La qualification physique, les infrastructures indépendantes et l’autorisation de production restent distinctes. [Compilation des vérificateurs](EMERGENCE-RESERVE.md)


## Build and check the participant ZIP

On Linux or macOS, use a checkout containing the full independently retained commit. Supply the original EMERGENCE evidence ZIP. The packager checks its previously recorded digest and includes only the public governed-four history alongside the exact tracked source. Each entry uses a fixed timestamp and stored bytes. The release receipt binds the Git commit and tree, independently of the local timezone and compression library. The output must be a new path.

```sh
python3 -m qualification.participant_bundle --source "$RELEASE_COMMIT" \
  --evidence CRYPTOGENESIS-EMERGENCE-EVIDENCE.zip --output CRYPTOGENESIS-EVOLUTION-PARTICIPANT.zip
```

After extracting the participant ZIP, inspect `RELEASE.json` and run `sha256sum -c SHA256SUMS` on Linux or `shasum -a 256 -c SHA256SUMS` on macOS. Use an independently received release digest to authenticate the ZIP. To exercise the interface with Playwright and a locally installed Chromium, run the following from the extracted source. This optional acceptance includes four offline browser sessions and a disposable four-validator wallet network.

```sh
python3 -m qualification.participant_browser --chromium "$CHROMIUM" --live-wallet --output runs/participant-browser
```

Pour reconstruire le ZIP de participation, utilisez la révision approuvée et le ZIP de preuves EMERGENCE d’origine. La commande vérifie son empreinte et inclut le code suivi à la révision exacte ainsi que les 19 certificats publics. Après décompression, vérifiez `RELEASE.json` et `SHA256SUMS`. Obtenez séparément l’empreinte du ZIP auprès d’un canal de confiance. La dernière commande exerce les quatre parcours hors ligne et le portefeuille jetable.

From an independently obtained Git checkout, audit a participant ZIP, including each file's mode and bytes. Supply the original EMERGENCE evidence ZIP with its separately retained SHA-256. The audit compares every tracked source file against its Git blob and each public campaign file against its original, then verifies the packaged manifest. It reads the ZIP without extracting it. An extracted source distribution needs a Git object store supplied through `--repository` for this operation.

Depuis une copie Git obtenue séparément, comparez les octets et les modes de chaque fichier du code aux objets Git de la révision exacte, puis les certificats à l’archive originale. Fournissez l’empreinte SHA-256 des preuves EMERGENCE par un canal indépendant. La vérification lit le ZIP sans l’extraire. L’option `--repository` permet de désigner le dépôt Git de référence.

```sh
python3 -m qualification.participant_release_audit --source "$RELEASE_COMMIT" \
  --evidence CRYPTOGENESIS-EMERGENCE-EVIDENCE.zip --evidence-sha256 "$EVIDENCE_SHA256" \
  --package CRYPTOGENESIS-EVOLUTION-PARTICIPANT.zip
```

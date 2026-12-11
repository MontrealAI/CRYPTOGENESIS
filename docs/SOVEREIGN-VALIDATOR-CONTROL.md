# SOVEREIGN Ω Validator

## English

[Download the v1.0.0 Linux validator](https://montrealai.github.io/CRYPTOGENESIS/ecosystem/downloads.html#validator) · [Verify the files](GENESIS-PARTICIPATION-EN.md#verify) · [Network status](https://montrealai.github.io/CRYPTOGENESIS/ecosystem/status.html#genesis)

The validator runs the node. The offline console below checks evidence. Installing either one does not enroll you or authorize production operation.

The offline console replays native TEST round proofs through a checkpoint retained by a trusted operator or observer. It shows roster assignment at that checkpoint, how many verified native block certificates include the selected role’s signature, and its last recorded co-signature. The console reports historical evidence. Assess current connectivity and service health through an enrolled, current observer.

1. Launch `sovereign-validator-status` from an installed candidate wheel on a Linux graphical desktop with Python’s Tk bindings. The native verifier needs the usual project cryptographic dependencies.
2. Choose the public backup or export folder containing `genesis.json` and `seals/`. Select the checkpoint JSON you obtained through a separate trusted channel and enter the enrolled role name. The checkpoint contains the chain ID, height and certified tip and can also include the state commitment.
3. Select **Verify participation**. Use **Copy verification details** to save or share the machine-readable evidence. Select **Recover public state** to replay into a new folder without consensus keys. An existing directory is refused.

For an automated readback, use `sovereign-validator-status --evidence PUBLIC_FOLDER --checkpoint RETAINED.json --role VALIDATOR_ROLE`. Add `--restore NEW_FOLDER` to recover public state. Use `--lang fr` for the French graphical console.

For an enrolled Ubuntu TEST validator, continue to use the existing [operator installation, supervision and recovery procedure](UBUNTU-TESTNET-SERVICES.md). Public self-service admission and real-value compensation require separate qualification and authorization.

### Founding validator path

Download and verify the immutable software distribution, then install the approved validator wheel. During Genesis, open the enrollment request for that ceremony and return the public registration and proof of possession from your own signing device. The operations team binds opening and restart measurements to the founding review and delivers the verified initialization handoff. Start from the authorized Genesis and signed package. Continuing validation uses the separately witnessed checkpoint and signed commissioning receipt. Additional validators enter through the approved native admission and succession procedures. [Verify the download](SOVEREIGN-PRODUCTION-PUBLICATION.md#publish-and-verify) · [Enrollment and startup](FOUNDING-QUALIFICATION.md#genesis-control-%CF%89-protected-session) · [Continuing operation](SOVEREIGN-CONTINUITY.md)

## Français

[Télécharger le validateur Linux v1.0.0](https://montrealai.github.io/CRYPTOGENESIS/ecosystem/telechargements.html#validator) · [Vérifier les fichiers](GENESIS-PARTICIPATION-FR.md#verify) · [État du réseau](https://montrealai.github.io/CRYPTOGENESIS/ecosystem/etat.html#genesis)

Le validateur fait fonctionner le nœud. La console hors ligne ci-dessous vérifie les preuves. L’installation de l’un ou de l’autre ne vous inscrit pas au réseau et ne vous autorise pas à travailler en production.

La console hors ligne rejoue les preuves de consensus du réseau TEST natif jusqu’à un point de contrôle conservé par un exploitant ou un observateur de confiance. Elle indique l’affectation dans la liste certifiée à ce point, le nombre de certificats de blocs vérifiés portant la signature du rôle choisi et la hauteur de sa dernière cosignature. Ces preuves sont historiques. La connexion actuelle et le bon fonctionnement des services se vérifient à l’aide d’un observateur inscrit disposant de données récentes.

1. Lancez `sovereign-validator-status --lang fr` depuis un paquet wheel candidat installé sur un bureau Linux doté de Tk pour Python. Le vérificateur natif utilise les dépendances cryptographiques habituelles du projet.
2. Choisissez le dossier de sauvegarde ou d’export public contenant `genesis.json` et `seals/`. Sélectionnez le fichier JSON reçu par un canal de confiance distinct et saisissez le nom du rôle inscrit. Le fichier contient l’identifiant de la chaîne, la hauteur et le dernier bloc certifié. Il peut aussi inclure l’engagement d’état.
3. Sélectionnez **Vérifier la participation**. Utilisez **Copier les détails de vérification** pour conserver ou partager les preuves lisibles par machine. **Restaurer l’état public** rejoue l’historique dans un nouveau dossier sans clés du consensus. La restauration refuse un dossier existant.

Pour une vérification automatisée, utilisez `sovereign-validator-status --evidence DOSSIER_PUBLIC --checkpoint POINT.json --role ROLE_VALIDATEUR`. Ajoutez `--restore NOUVEAU_DOSSIER` pour restaurer l’état public.

Pour un validateur Ubuntu TEST inscrit, utilisez le [guide d’installation, de supervision et de reprise](UBUNTU-TESTNET-SERVICES-FR.md). L’inscription publique en libre-service et la rémunération de valeur réelle exigent une qualification et une autorisation distinctes.

### Parcours d’un validateur de fondation

Téléchargez et vérifiez la distribution immuable, puis installez le paquet validateur approuvé. Pendant la Genèse, ouvrez la demande d’inscription liée à la séance et retournez l’inscription publique et la preuve de possession depuis votre propre dispositif de signature. L’équipe des opérations lie les mesures de démarrage et de reprise à l’examen signé et transmet le dossier d’initialisation vérifié. Démarrez avec la Genèse autorisée et le dossier signé. La validation continue utilise le point de contrôle attesté séparément et le reçu de mise en service signé. Les prochains validateurs suivent les procédures natives d’admission et de succession. [Vérifier le téléchargement](SOVEREIGN-PRODUCTION-PUBLICATION.md#publication-de-la-version-fondatrice) · [Inscription et démarrage](FOUNDING-QUALIFICATION.md#genesis-control-%CF%89-protected-session) · [Continuité des opérations](SOVEREIGN-CONTINUITY.md)

# SOVEREIGN Ω Validator

## English

The offline console replays native TEST round proofs through a checkpoint retained by a trusted operator or observer. It shows roster assignment at that checkpoint, how many verified native block certificates include the selected role’s signature, and its last recorded co-signature. The console reports historical evidence. Assess current connectivity and service health through an enrolled, current observer.

1. Launch `sovereign-validator-status` from an installed candidate wheel on a Linux graphical desktop with Python’s Tk bindings. The native verifier needs the usual project cryptographic dependencies.
2. Choose the public backup or export folder containing `genesis.json` and `seals/`. Select the checkpoint JSON you obtained through a separate trusted channel and enter the enrolled role name. The checkpoint contains the chain ID, height and certified tip and can also include the state commitment.
3. Select **Verify participation**. Use **Copy verification details** to save or share the machine-readable evidence. Select **Recover public state** to replay into a new folder without consensus keys. An existing directory is refused.

For an automated readback, use `sovereign-validator-status --evidence PUBLIC_FOLDER --checkpoint RETAINED.json --role VALIDATOR_ROLE`. Add `--restore NEW_FOLDER` to recover public state. Use `--lang fr` for the French graphical console.

For an enrolled Ubuntu TEST validator, continue to use the existing [operator installation, supervision and recovery procedure](UBUNTU-TESTNET-SERVICES.md). Public self-service admission and real-value compensation require separate qualification and authorization.

## Français

La console hors ligne rejoue les preuves de consensus du réseau TEST natif jusqu’à un point de contrôle conservé par un exploitant ou un observateur de confiance. Elle indique l’affectation dans la liste certifiée à ce point, le nombre de certificats de blocs vérifiés portant la signature du rôle choisi et la hauteur de sa dernière cosignature. Ces preuves sont historiques. La connexion actuelle et le bon fonctionnement des services se vérifient à l’aide d’un observateur inscrit disposant de données récentes.

1. Lancez `sovereign-validator-status --lang fr` depuis un paquet wheel candidat installé sur un bureau Linux doté de Tk pour Python. Le vérificateur natif utilise les dépendances cryptographiques habituelles du projet.
2. Choisissez le dossier de sauvegarde ou d’export public contenant `genesis.json` et `seals/`. Sélectionnez le fichier JSON reçu par un canal de confiance distinct et saisissez le nom du rôle inscrit. Le fichier contient l’identifiant de la chaîne, la hauteur et le dernier bloc certifié. Il peut aussi inclure l’engagement d’état.
3. Sélectionnez **Vérifier la participation**. Utilisez **Copier les détails de vérification** pour conserver ou partager les preuves lisibles par machine. **Restaurer l’état public** rejoue l’historique dans un nouveau dossier sans clés du consensus. La restauration refuse un dossier existant.

Pour une vérification automatisée, utilisez `sovereign-validator-status --evidence DOSSIER_PUBLIC --checkpoint POINT.json --role ROLE_VALIDATEUR`. Ajoutez `--restore NOUVEAU_DOSSIER` pour restaurer l’état public.

Pour un validateur Ubuntu TEST inscrit, utilisez le [guide d’installation, de supervision et de reprise](UBUNTU-TESTNET-SERVICES-FR.md). L’inscription publique en libre-service et la rémunération de valeur réelle exigent une qualification et une autorisation distinctes.

## Bounded native TEST evidence / Preuves TEST natives par composants

In the graphical console, select the public output folder from
`qualification.component_operator reconstruct` and the independently retained
checkpoint. The console verifies the native finality proofs and recovers
public state from the same component archive.

Dans la console graphique, sélectionnez le dossier public produit par
`qualification.component_operator reconstruct` et le point de contrôle
conservé séparément. La console vérifie les preuves natives de finalité
et restaure l’état public à partir de la même archive par composants.

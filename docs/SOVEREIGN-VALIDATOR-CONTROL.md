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

## Bounded native TEST evidence / Preuves TEST natives par composants

In the graphical console, select the public output folder from
`qualification.component_operator reconstruct` and the independently retained
checkpoint. The console verifies the native finality proofs and recovers
public state from the same component archive.

Dans la console graphique, sélectionnez le dossier public produit par
`qualification.component_operator reconstruct` et le point de contrôle
conservé séparément. La console vérifie les preuves natives de finalité
et restaure l’état public à partir de la même archive par composants.

## Guardian Genesis TEST

The **TEST operations** menu includes a Linux runtime check, native key generation, detached proof approval and live observation. This successor uses the TEST proof-component profile. The RC.13 deployment kit follows its own release procedure.

- **Prepare enrollment.** Select public history and a separately retained checkpoint. Choose a private directory and a role name approved by your operator. The console generates a native signing wallet and a dedicated TLS key. Send only `enrollment-public.json` to the enrolled operator. The applicant’s native signatures bind the dedicated TLS certificate request to the role, signing policy and TEST checkpoint. Keep `wallet-1.json` and `peer-key.pem` in local custody.
- **Approve a reviewed admission.** Select the exact native `add_validator` request received through the operator’s trusted channel. The console checks the certified parent, requested role and signing policy, then exports native proof fragments. The enrolled governors and validator quorum carry out approval and certification. The request and a transport connection confer no consensus assignment.
- **Watch live participation.** Load the profile supplied through the operator’s trusted channel. The app authenticates the enrolled observer, retrieves proof components over mutual TLS and verifies the native certificate and matching live heads. It displays active participation after catching up and observing a fresh co-signature from the selected role during this live session. A broken connection clears live participation. Certified retirement takes precedence.

The profile contains `schema` set to `sovereign.guardian-live-test.v1`, the validator `role`, and a distinct `readback_peer` from the pinned `topology`. The `checkpoint` gives the independently retained `chain_id`, `height`, `tip` and optional `state_root`. Use `topology_sha256` and `ca_sha256` for the independently retained SHA-256 pins. The local paths `evidence`, `topology`, `ca`, `observer_certificate` and `observer_tls_key` can be relative to the profile. The enrolled observer uses its own mTLS transport credentials without a consensus wallet.

The installed console works with a separately supervised `qualification.component_operator` peer. The isolated qualification procedure starts five such operators and checks a certified admission, payment, temporary loss of the new signer, restart against the same signing journal, and certified retirement with keyless recovery. To run the graphical trial from a clean authenticated checkout with the candidate wheel installed, set the display and run:

```sh
python -I -m qualification.guardian_genesis NEW_OUTPUT --libcrypto /usr/lib/x86_64-linux-gnu/libcrypto.so.3 --gui en
```

Supply `--gui fr` for the French trial with a different output folder. The local file-dialog paths are supplied by the qualification driver. Public state recovery leaves validator signing custody to the operator procedure.

## Guardian Genesis TEST en français

Le menu **Opérations TEST** propose une vérification du poste Linux, la création de clés natives, l’autorisation d’une demande d’admission par preuve détachée et le suivi en direct. Ce successeur utilise le profil TEST de preuves segmentées. L’installation de la RC.13 suit sa propre procédure de publication.

- **Préparer l’inscription.** Sélectionnez l’historique public et le point de contrôle reçu séparément. Choisissez un dossier privé et le nom de rôle convenu avec l’exploitant. La console crée un portefeuille de signature native et une clé TLS distincte. Transmettez uniquement `enrollment-public.json` à l’exploitant inscrit. Gardez `wallet-1.json` et `peer-key.pem` sous votre garde locale.
- **Autoriser une admission examinée.** Sélectionnez la demande native `add_validator` exacte reçue par le canal de confiance de l’exploitant. La console vérifie le parent certifié, le rôle et la politique de signature, puis exporte les preuves natives. Les gouverneurs et le quorum de validateurs inscrits autorisent et certifient l’admission.
- **Suivre la participation en direct.** Ouvrez le profil fourni par le canal de confiance de l’exploitant. La console authentifie l’observateur inscrit, récupère les preuves sur le transport TLS mutuellement authentifié et vérifie les certificats natifs ainsi que les deux têtes observées. Elle affiche la participation active après une cosignature récente observée pendant la session. Une interruption de connexion efface le statut actif. Le retrait certifié est prioritaire.

Le profil `sovereign.guardian-live-test.v1` décrit le rôle, le pair de vérification distinct, la topologie, l’autorité TLS et leurs empreintes conservées séparément, ainsi que le point de contrôle de confiance. L’observateur utilise ses propres identifiants de transport. Les champs sont détaillés dans la section anglaise. La procédure de qualification exécute les opérations natives avec cinq processus sur un seul hôte. Utilisez l’option `--gui fr` pour exercer le parcours français.

## Run the approved TEST role as a Linux user service

In **TEST operations**, open **Manage the local TEST service**. Load the approved service profile and paste the SHA-256 received separately from the operator. The screen checks the role, the signed genesis consent bundle, peer topology, CA, TLS leaf and dedicated wallet. Choose **Install and start** to install the dedicated unit in your Linux user configuration. The native process reports readiness and watchdog progress after successful consensus polls. **Check service status** reads local service state, process ID and available memory usage. The live participation screen separately verifies current native co-signatures.

Use **Restart safely** to restart the same local role and journal. **Stop and disable** suspends the service and disables its automatic user-session start. Coordinate planned stops with the enrolled operator if the role is needed for quorum. The service starts when the Linux user manager starts. Operation across logout and boot depends on the host’s already authorized user-service configuration.

The operator supplies a JSON profile with schema `sovereign.guardian-service-test.v1`. It identifies the `identity`, `chain_id`, numeric `listen` address, `topology_sha256`, `ca_sha256`, and `libcrypto_sha256`. It includes local paths to `genesis`, `genesis_possession`, `topology`, `ca`, `certificate`, `state` and `libcrypto`. Relative paths resolve from the profile’s directory. The signer and transport keys stay under the existing private role directory. Keep the selected profile and its pinned inputs in trusted operator custody. Review updates and role migration in the enrolled operator workflow.

## Exécuter le rôle TEST approuvé comme service utilisateur Linux

Dans **Opérations TEST**, ouvrez **Gérer le service TEST local**. Sélectionnez le profil approuvé et collez l’empreinte SHA-256 reçue séparément. La console contrôle le rôle, les consentements signés, la topologie, l’autorité TLS, le certificat et le portefeuille dédié. **Installer et démarrer** ajoute l’unité à la configuration utilisateur Linux. Le service signale sa disponibilité et sa progression après les cycles de consensus réussis. Le suivi en direct vérifie séparément les cosignatures certifiées.

**Redémarrer en toute sécurité** réutilise le journal du rôle local. **Arrêter et désactiver** suspend le service et son démarrage automatique. Coordonnez un arrêt avec l’exploitant si ce rôle compte pour le quorum. Le service démarre avec le gestionnaire utilisateur Linux. Le démarrage après déconnexion ou au démarrage de la machine dépend de la configuration déjà autorisée de l’hôte.

# SOVEREIGN Ω portable Linux validator

## English

This Linux x86-64 qualification bundle supplies the native operator and keyless history verifier with its own Python, OpenSSL and libsodium. Authenticate the complete bundle against the approved release manifest and commitment obtained through an independent channel. Extract it into a directory you control. Run `./sovereign-validator doctor` to verify both native post-quantum signature families using disposable keys.

Run `./sovereign-validator verify-history --help` to use the existing archive replay and keyless restoration commands. Run `./sovereign-validator peer run --help` for the native operator options. Follow the Ubuntu operator procedure for a service on an authorized host. Provide the authenticated genesis, transport and custody material through the established enrollment process. Keep the existing signer store and journal when migrating an enrolled role.

## Français

Cette trousse de qualification pour Linux x86-64 inclut Python, OpenSSL et libsodium pour l’exploitation d’un validateur natif et la vérification de l’historique sans clés. Authentifiez la trousse complète à l’aide du manifeste de publication approuvé et de l’engagement obtenu par un canal indépendant. Décompressez-la dans un répertoire que vous contrôlez. Exécutez `./sovereign-validator doctor` pour vérifier les deux familles de signatures postquantiques natives avec des clés jetables.

Exécutez `./sovereign-validator verify-history --help` pour accéder aux commandes existantes de relecture et de restauration sans clés. Exécutez `./sovereign-validator peer run --help` pour afficher les paramètres d’exploitation. Suivez la procédure d’exploitation sous Ubuntu pour un service sur un hôte autorisé. Fournissez les éléments authentifiés de genèse, de transport et de garde par le processus d’inscription établi. Conservez le magasin et le journal du signataire lors de la migration d’un rôle inscrit.

# SOVEREIGN Ω vΩ.∞ — GENESIS TRANSCENDENCE ∞

## Validator evidence review

Use the verifier from an authenticated successor build. Open the English or French window on a workstation with Python/Tk.

```sh
sovereign-validator-status --dynamic-sov --lang en
```

Choose a public folder containing `genesis.json`, `current-witness-policy.json`, `current-checkpoint.json` and the numbered native seals in `seals/`. Enter the role, chain ID and witness policy commitment. Obtain the two trust values separately from the public folder through your enrolled operator or witness. Verification checks the fresh dual-family witness record and replays original native certificates to its exact state root.

- **Verify join** shows a certified admission and whether the role is in the current roster. A certified admission requires separate runtime, signer journal and transport readiness before voting.
- **Verify retirement** looks for an explicit certified retirement. **Verify replacement** identifies its incoming or outgoing role in the separately certified replacement.
- **Recover public state** reconstructs the verified history in a new observer directory. Signer credentials and vote journals stay in their existing custody.

Pending means the selected transition has no verified receipt or you are entering its inputs. Syncing means the verifier is replaying the selected evidence. Action needed identifies verified roster or recovery evidence with protected operational work still required. Degraded means the selected evidence failed verification. Ready and Active require verified runtime, signer and transport records. Production voting remains held pending a qualified runtime.

For a local CLI review add `--evidence DIRECTORY --chain-id CHAIN --witness-pin PIN --role ROLE --action join`. Use `retire` or `replace` for the corresponding certificate. Use `--action recover --restore NEW_DIRECTORY` for keyless recovery. Pass a previously verified `checkpoint` object saved separately as a JSON file through `--previous` to detect rollback across sessions. The window retains verified checkpoints for the current session.

## Vérification des preuves du validateur

Utilisez le vérificateur d’une version authentifiée de cette édition. Ouvrez la fenêtre en français sur un poste équipé de Python/Tk.

```sh
sovereign-validator-status --dynamic-sov --lang fr
```

Choisissez le dossier public qui contient `genesis.json`, `current-witness-policy.json`, `current-checkpoint.json` et les certificats natifs numérotés dans `seals/`. Saisissez le rôle, l’identifiant de chaîne et l’empreinte de la politique des témoins. Obtenez les deux dernières valeurs par une voie distincte auprès de l’opérateur ou du témoin inscrit. Le vérificateur authentifie le relevé récent à deux familles de signatures, puis rejoue les certificats natifs jusqu’à l’engagement exact de l’état.

- **Vérifier l’inscription** indique si une admission a été certifiée et si le rôle figure dans la liste actuelle. Une admission certifiée exige des contrôles distincts de l’environnement, du journal de signature et du transport avant tout vote.
- **Vérifier le retrait** recherche un retrait explicitement certifié. **Vérifier le remplacement** identifie le rôle entrant ou sortant dans le remplacement certifié distinctement.
- **Restaurer l’état public** reconstruit l’historique vérifié dans un nouveau dossier d’observation. Les éléments de garde et les journaux de vote restent chez leurs dépositaires.

En attente indique que la transition choisie n’a pas de reçu vérifié ou que les champs sont en cours de saisie. Synchronisation indique que le vérificateur rejoue les preuves choisies. Action requise indique que des preuves ont été vérifiées et que des opérations protégées restent nécessaires. Dégradé indique un échec de la vérification. Les états Prêt et Actif requièrent des preuves sur l’environnement, la signature et le transport. Le vote de production reste suspendu dans ce parcours.

En ligne de commande, ajoutez `--evidence DOSSIER --chain-id CHAÎNE --witness-pin EMPREINTE --role RÔLE --action join`. Utilisez `retire` ou `replace` pour le certificat correspondant. Pour une restauration sans clés, utilisez `--action recover --restore NOUVEAU_DOSSIER`. Pour détecter un retour en arrière entre deux séances, conservez séparément le champ `checkpoint` d’un relevé vérifié dans un fichier JSON et passez-le avec `--previous`. La fenêtre conserve les points de contrôle vérifiés pendant la séance en cours.

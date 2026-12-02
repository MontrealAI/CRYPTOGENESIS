# Coordinating independently authorized economic work

**Successor source · Valueless testnet · [Français](#français)**

An owner can coordinate several existing native grants under one signed objective, deadline and aggregate spending ceiling. Each grant continues to require its enrolled delegate’s signature and native admission. Signing the coordination charter records which work the owner will accept for this mission.

A leaf names a purpose commitment, a reserved `budget`, the native `grant` and its immutable `scope` commitment. A branch names its purpose, budget and an ordered list of child node commitments with reserved budgets. Compute commitments with `mission_tree.scope_id` and `mission_tree.node_id`. Every branch may name 1–32 children. Each node attaches to one parent, and one grant may appear once per mission. The sum of child reservations must fit the parent budget. The grant’s lifetime spending limit must fit its leaf reservation, including charges already incurred.

| Operation | How to use it |
|---|---|
| Review | `mission-prepare` takes `owner`, `reference`, `purpose`, `root_node`, `limit` and `expires`. It binds the root, native head and owner policy version. |
| Sign and enroll | Review the node definitions and ceiling. Run `mission-sign` in an owner-controlled terminal with `--vault`, `--key-name`, `--approval` and a new `--output` file. It prompts for the vault passphrase. Give `mission-enroll` the reviewed `statement`, `root_node` and detached `signatures`. |
| Run independent subgoals | `mission-observe` takes `mission` and one `node`. Attach parent definitions first. Update leaves, then their parents. An incomplete join returns `pending`. Every child must match the same certified tip before a parent can report spending or authorize continuation. |
| Continue | `mission-next` takes `mission`, `leaf` and a typed native `request`. It returns an unsigned proposal after evaluating the charter, leaf, expiry, native grant and cumulative budget. A proposal prepared on a previous parent must be reviewed again. Sign and submit using the existing delegate wallet. |
| Cancel | `mission-cancel-review` takes `owner` and `mission`. Sign the result with `mission-sign`, then pass `mission` and `signatures` to `mission-cancel` in each coordinator journal. To withdraw a delegate’s underlying on-chain authority, use the owner’s native `mandate-revoke`. |

Use the regular `sovereign-omega-asset` arguments `--history`, `--pins`, `--input` and a private `--journal` for coordination. Keep the archive and trusted pins under separate controls. An incomplete, stale, revoked, expired or credential-changed mission cannot produce its next proposal. Each ordinary CLI invocation independently replays the native history from genesis. A long-running application can use the same methods with an already verified history. Appending or checking a node processes at most one bounded fan-out. Checking all joins at a new tip takes work proportional to the number of enrolled nodes. Parallel preparation at one head does not guarantee simultaneous native settlement.

Actions that reached finality retain their original settlement. A mission aggregates the grant debits, including principal and fees. It does not undo completed work, assert delivery quality, pay a second reward or reserve extra currency. The coordinator journal is a private local trust boundary. Rebuild it from the signed charter, authorized node definitions, original certified history and separately retained checkpoints after local corruption. Retain and reapply any signed local cancellation.

The following commands generate a new public-key-only qualification archive, then replay it in a fresh process using the retained checkpoints. The protocol tests also exercise overspending, duplicate grant use, unsigned cancellation, stale proposals and revocation.

```sh
python -m qualification.mission_composition_gate --run --history mission-history --pins mission-checkpoints.json --output first-replay.json
python -m qualification.mission_composition_gate --history mission-history --pins mission-checkpoints.json --output cold-replay.json
```

The stock-count campaign exercises 34 actual licensed operations with one operation per reserved stage. Its conventional comparison, explicit revocation and final supply reconciliation are preserved. The last command is an unsigned structural journal workload.

```sh
python -m qualification.public_commerce run stock-history --stage-size 1 --pins stock-checkpoints.json
python -m qualification.workflow_recovery_gate --history stock-history --pins stock-checkpoints.json --budget 8 --output bounded-replay.json
python -m qualification.workflow_scale_gate --stages 1025 --per-session 16 --output structural-journal.json
```

## Français

**Code successeur · Réseau d’essai sans valeur financière**

Un titulaire peut coordonner plusieurs mandats natifs au moyen d’un objectif signé, d’une échéance et d’un plafond global de dépenses. Chaque mandat exige toujours la signature du délégataire inscrit et l’admission par le protocole natif.

Une feuille indique une empreinte d’objectif, une réservation `budget`, le mandat natif `grant` et son autorisation immuable `scope`. Une branche indique son objectif, son budget et les empreintes des enfants avec leurs réservations. Calculez les empreintes avec `mission_tree.scope_id` et `mission_tree.node_id`. Chaque branche peut avoir de 1 à 32 enfants. Chaque nœud a un seul parent et chaque mandat sert une seule fois dans la mission. La somme des réservations doit respecter le budget du parent. Le plafond à vie d’un mandat, dépenses antérieures comprises, doit tenir dans la réservation de sa feuille.

| Opération | Marche à suivre |
|---|---|
| Vérifier | `mission-prepare` reçoit `owner`, `reference`, `purpose`, `root_node`, `limit` et `expires`. L’autorisation lie la racine, le bloc courant et la version des clés du titulaire. |
| Signer et inscrire | Vérifiez les nœuds et le plafond. Exécutez `mission-sign` dans le terminal du titulaire avec `--vault`, `--key-name`, `--approval` et un nouveau fichier `--output`. La commande demande la phrase secrète. Fournissez à `mission-enroll` les champs vérifiés `statement`, `root_node` et les `signatures` détachées. |
| Coordonner | `mission-observe` reçoit `mission` et un seul `node`. Inscrivez d’abord les définitions parentes, puis actualisez les feuilles avant leurs parents. Une branche incomplète renvoie `pending`. Tous les enfants doivent correspondre au même bloc certifié pour que le parent comptabilise les dépenses ou permette la suite. |
| Continuer | `mission-next` reçoit `mission`, `leaf` et une `request` native typée. La proposition reste à signer après vérification de la charte, de la feuille, de l’échéance, du mandat et des dépenses cumulées. Réexaminez toute proposition préparée sur un parent antérieur. Signez avec le portefeuille du délégataire. |
| Annuler | Fournissez `owner` et `mission` à `mission-cancel-review`. Signez le résultat avec `mission-sign`, puis passez `mission` et `signatures` à `mission-cancel` dans chaque journal. Pour retirer l’autorisation sur la chaîne, le titulaire révoque le mandat avec `mandate-revoke`. |

Utilisez les arguments habituels de `sovereign-omega-asset`, soit `--history`, `--pins`, `--input` et un `--journal` privé pour la coordination. Conservez les points de contrôle sous une autorité distincte de celle des archives. Une mission incomplète, périmée ou révoquée, ou dont les clés ont changé, ne permet aucune nouvelle proposition. Chaque invocation ordinaire revérifie la chaîne depuis la genèse. Une application persistante peut réutiliser un historique déjà vérifié. Chaque opération locale traite un seul nœud et son nombre borné d’enfants. Actualiser tout l’arbre pour un nouveau bloc demande un travail proportionnel au nombre de nœuds. Des propositions préparées en parallèle peuvent être réglées dans des blocs distincts.

Les règlements déjà finalisés demeurent dans l’historique. La mission additionne les montants engagés et les frais des mandats. Elle ne juge pas la qualité du travail, ne verse aucune seconde récompense et ne crée aucune réserve monétaire. Le journal privé fait partie du domaine de confiance local. Après une corruption, reconstituez-le avec la charte signée, les définitions autorisées, l’historique certifié et les points de contrôle conservés séparément. Conservez et réappliquez aussi toute annulation locale signée. Les deux commandes ci-dessus génèrent une archive contenant uniquement des éléments publics et la revérifient dans un nouveau processus.

La campagne de rapprochement des stocks ci-dessus exerce 34 opérations autorisées avec une seule opération par étape réservée. Elle conserve la comparaison conventionnelle, la révocation et le rapprochement final de l’offre monétaire. La dernière commande exécute séparément une charge structurelle de journalisation, sans signatures natives.

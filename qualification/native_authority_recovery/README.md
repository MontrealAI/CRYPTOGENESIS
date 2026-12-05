# Certified native authority continuity

**PASS for one governed seat change and interrupted keyless checkpoint promotion.** A four-seat SOVEREIGN native committee accepted a Job commission and certified a validator change with three incumbent finality signatures, three separate governor approvals and both incoming validator possession signatures. The same Job had 15 test units in escrow, the same four named participants and the same acceptance specification on both sides of the change.

| Checkpoint | Certified evidence |
|---|---|
| Height 1 | Sponsor commissions the Job and locks 15 test units. |
| Height 2 | Native membership replaces `validator-0` with `validator-0-successor`. Certified accounts, Job and supply are equal across the transition. |
| Checkpoint process interruption | A separate local process receives SIGKILL when SQLite begins pruning retained seals and before the checkpoint write commits. A new process opens the database at height 2 with both old seals, no promoted base and the exact open Job. |
| Checkpoint retry | The follower promotes three authenticated pages at height 2, prunes the two redundant seals and retains the exact certified Job. |
| Heights 3–6 | The incoming validator joins the first successor quorum. The public suffix records worker evidence, reviewer approval, sponsor acceptance and one escrow settlement. The uninterrupted and restarted followers recover identical terminal state. |
| Detached readback | Full public seal replay agrees with the separately retained heads. The open and closed Job proofs and the final worker balance proof verify. |

The worker receives a 15-unit escrow payout and pays 6 test units in native computation fees across submission and settlement, ending with 20,009 units from a 20,000-unit opening balance. Sponsor and reviewer each pay 3 test units in post-handover fees. Supply remains 260,000 test units. The escrow moves from 15 to zero at settlement.

The fixture uses one local administrative host. It exercises native membership rules and keyless checkpoint recovery. The certified suffix is retained before observer recovery, so the experiment demonstrates acceptance and exact replay of previously certified successor blocks. Distributed domain split/merge, signer failover, geographically independent administration, financial activation and physical custody remain separate qualifications.

## Source comparison

The campaign used R08 preview `ff25ac190249190725da2e5c56e8d9c93b07903d`. A second two-arm run used canonical main `3dc9812dacf9587ade1e024d2c55e30bbde80f24` against the same public seals. The two reports matched after removing the source identifier. The 13 directly examined recovery, Job, consensus and proof files were byte-identical across these source trees.

Current PRs #42 through #45 were read at their reconciled heads. Their `cryptogenesis` and `sovereign_compute` trees match canonical main. The range, local authority-fence and one-shot witness research modules in #42–44 are byte-identical to the previously audited objects. The #45 researcher module changed to partition and verify pages under both count and wire-byte limits. These research profiles remain separate from the native workflow exercised here.

## Reproduce

Use Python 3.12 or later, OpenSSL 3.5 with usable `libcrypto.so.3`, and the pinned dependencies of the exact source checkout. Use separate empty working paths for certification and each recovery exercise. A fresh run generates new disposable keys, certificates and head commitments. The retained pin copy in this example exercises the verification interface. A recipient should supply an independently authenticated copy of the expected heads.

```sh
python recovery.py --source /path/to/exact-source certify /path/to/fresh-sealed
cp /path/to/fresh-sealed/retained-pins.json /path/to/separately-retained-pins.json
python recovery.py --source /path/to/exact-source qualify /path/to/fresh-sealed /path/to/fresh-trial \
  --pins /path/to/separately-retained-pins.json
python recovery.py --source /path/to/exact-source verify /path/to/fresh-sealed \
  --pins /path/to/separately-retained-pins.json
```

Use `--library /absolute/path/to/libcrypto.so.3` before the subcommand when the library differs from the fixture default. `qualify` runs the interruption only against its own disposable isolated follower process. A supplemental public archive may include the signed certificates, witness policy and data required to run `qualify` or `verify` without creating keys.

To requalify a later candidate, retain its full Git commit through the review channel before running the campaign. Supply `--expected-source "$EXPECTED_SOURCE"` before each subcommand and use a clean checkout at that commit. The interrupted child checks the same source pin. Keep the original `protocol.json` registration and compare the new receipt within the same local fixture scope.

## Résumé français

Une transition de siège a été certifiée par le quorum sortant et trois gouverneurs. Le validateur entrant a fourni les deux preuves de possession postquantiques requises. Le mandat natif a conservé ses parties, son cahier des charges et ses 15 unités d’essai sous séquestre. Un processus observateur a été arrêté avant la validation de son point de contrôle dans SQLite. Après redémarrage, il a retrouvé les deux certificats conservés et le mandat intact. Une reprise a installé les trois pages authentifiées. Les deux observateurs ont obtenu le même état final certifié. Le paiement de 15 unités a été réglé une fois et l’offre totale est restée à 260 000 unités d’essai.

Utiliser les commandes ci-dessus avec une révision source exacte. Pour vérifier un dossier conservé, fournir à `--pins` un point de contrôle authentifié obtenu par un canal indépendant. L’essai se limite au remplacement légitime d’un siège et à la reprise d’un observateur sans clés.

Pour vérifier une révision ultérieure, retenir d’abord son identifiant Git complet par le canal de revue. Utiliser une copie de travail propre et transmettre `--expected-source "$EXPECTED_SOURCE"` avant chaque sous-commande. Le processus interrompu vérifie lui aussi cette empreinte. Conserver l’inscription d’origine et les limites de l’essai local.

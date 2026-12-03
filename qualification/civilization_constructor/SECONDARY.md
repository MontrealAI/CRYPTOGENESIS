# Direct control and changed construction procedure

The original two-box C/D method and its enrolled prompt remain unchanged. After preparing the actual sale-funded pair, the controller can enroll two additional empty workspaces.

```sh
extra=qualification/civilization_constructor/arms.py
driver=qualification/civilization_constructor/matched.py
python -B "$extra" prepare "$PAIR"
python -B "$driver" begin "$PAIR/comparisons/B"
```

B receives only the original public task, example, training archive and source commitments. Its fresh role reads `/inputs/DIRECT-TASK.md` and builds its own self-contained solution in `/work`, following the public interface under the same resources. It records decisions and actual cost for a common seal. Its role message does not describe inherited methods, E's procedure or other candidates. The starting instant belongs immediately before the fresh, independent assignment. Use `matched.py seal` and `matched.py verify` for B.

E receives D's exact retained scientific input with the same baseline prompt, software and budgets. Its separately pinned extra instruction is an ordered construction procedure. Use the ordinary D role message and add the direction to read and follow `/inputs/PROCEDURE-E.md` after the baseline prompt, calling the four external phase checkpoints below at the end of their numbered stages. The original role can run the outer phase recorder as a custody action. It executes the specified scientific checks through the same isolated tool process.

```sh
box="$PAIR/comparisons/E"
python -B "$driver" begin "$box"
python -B "$extra" phase "$box" witness
python -B "$extra" phase "$box" draft
python -B "$extra" phase "$box" adverse
python -B "$extra" phase "$box" revision
python -B "$extra" seal-e "$box"
python -B "$extra" verify-e "$box"
```

`phase` exports the actual tested code, commanded public test, JSON result, timing, CPU and SHA-256 commitments into an independently retained checkpoint. An adverse check must run on the still-enrolled draft. The final record shows whether it actually changed, and the final program must match the last reviewed source. The operator retains each external phase directory and the common seal. The preregistered E/D secondary outcome compares exact recovery quality, fully charged aggregate costs and the paired runtime measurements. The independent evaluator applies its registered multiplicity correction and reports all observed outcomes.

## Comparaison directe et procédure révisée

Le contrôle direct B reçoit les quatre fichiers publics d’origine et un espace neuf. Il suit la consigne publique sans donnée héritée. Son horloge est lancée immédiatement avant l’attribution de la tâche. La commande de scellement du lanceur ordinaire conserve ses sources, ses décisions et ses ressources mesurées.

E reçoit les mêmes octets scientifiques que D, y compris son parent authentifié. Le seul changement expérimental est la méthode de construction. La consigne versionnée exige un témoin public avant le programme, un premier programme exécuté, une recherche publique de contre-exemple sur cette version, puis un examen et une éventuelle révision. L’outil conserve les quatre engagements chronologiques et leur coût. La comparaison E/D utilise les critères secondaires préenregistrés et leur correction statistique. Les résultats confidentiels restent sous le contrôle de l’évaluateur indépendant.

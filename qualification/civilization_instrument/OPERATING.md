# Recover three authenticated native evidence files offline

This open specimen is a one-receiver exercise. The field team already holds the first signed cross-domain block. It wants the second signed block, the cross-domain head and the separately enrolled 32,776-account history head. Its receiver uses the byte lengths and SHA-256 commitments in the original training manifest. The three requested objects total 332,029 bytes.

| Open operating condition | Source actually read | Response body | Framing | Total bytes |
|---|---|---:|---:|---:|
| Signed first block already held | Stored Zstandard delta | 222,443 | 101 | 222,544 |
| First block absent, or stored-delta offer disconnected | Independent Zstandard service | 228,171 | 157 | 228,328 |
| Supply witness, objective of fewest requests | Literal public archive | 332,067 | 311 | 332,378 |
| All three requested objects already held | Local files | 0 | 0 | 0 |

The first two routes and the literal supply witness each took one modeled range request. The local receiver read the actual representation bytes, authenticated accepted source members and checked the complete reconstructed files. Framing and source availability come from the declared transport fixture. The single-receiver planner also refused the order when its budget was set one byte below 222,544. The separate custody, payment and operating-rights decisions belong to the native commissioning history.

## Run the public specimen

Use Python 3.12 with NumPy 2.3.5, SciPy 1.17.0 and Python zstandard 0.25.0. Start in the repository root with the two named executable files and the training archive at their published hashes. The commands create a new local directory. The receiver exercises actual file writes and reads in temporary storage. Its stable outputs retain the plans, charges and three final file digests.

```sh
run_dir="$(mktemp -d)"
src=qualification/civilization_instrument
evidence=evidence/civilization-instrument

sha256sum "$src/parent/solution.py" "$src/supply/supply_witness.py" "$evidence/training-objects.zip"
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B -m qualification.civilization_instrument.public_trial "$run_dir"
cmp "$run_dir/public-parent-case.json" "$evidence/parent/public-parent-case.json"
cmp "$run_dir/public-parent-operation.json" "$evidence/parent/public-parent-operation.json"

python -I -B "$src/parent/solution.py" --case "$run_dir/public-parent-case.json" --output "$run_dir/least-bytes.json"
python -I -B "$src/supply/supply_witness.py" --case "$run_dir/public-parent-case.json" --output "$run_dir/available-supply.json"
cat "$run_dir/least-bytes.json" "$run_dir/available-supply.json"
```

| File | SHA-256 |
|---|---|
| Parent planner, `parent/solution.py` | `c3b7b2a877ead17c676248eb26a6afeacc512475f2f41ee62482c02ebd668535` |
| Supply witness, `supply/supply_witness.py` | `28bf5e74d37e32a62c5d2a27097bbce18be53360d13a7bbd4a2dcd65cc22f90a` |
| Public originals, `training-objects.zip` | `a34fcc342dfa12323dfe0141c2d84df76f81f68cc52e6fa71eca06f9a9411088` |
| Original object commitments, `training-sources.json` | `d1f787dd5f85354761021b2de214d577a31676388d5526e7c5c656d5fd9c7ba8` |

For another enrolled one-receiver order, pass its case JSON to either executable. The planner consumes a previously authenticated inventory and returns source names, byte offsets, lengths and the receiver. The physical operator checks the owner’s object sizes and digests against its independent checkpoint enrollment, verifies its local dictionary file, charges the complete selected range and framing against both limits, decodes each response and compares every whole output with the owner’s original commitment. A claimed infeasible plan reports every initially missing target so an independent operator can check the refusal. The interface admits 16 targets and 16 source offers with up to 12 members each. A fresh availability or holdings inventory requires a fresh plan.

# Récupérer trois pièces justificatives natives hors ligne

L’équipe de validation détient déjà le premier bloc signé de l’historique interdomaines. Elle demande le deuxième bloc signé, le point de contrôle interdomaines et le point de contrôle de l’historique distinct à 32 776 comptes. Ces trois fichiers totalisent 332 029 octets. Le récepteur utilise les tailles et empreintes SHA-256 inscrites au registre d’origine.

| Conditions de l’essai public | Source lue | Corps de la réponse | En-tête | Total en octets |
|---|---|---:|---:|---:|
| Premier bloc signé disponible localement | Différentiel Zstandard stocké | 222 443 | 101 | 222 544 |
| Premier bloc absent ou source différentielle indisponible | Service Zstandard indépendant | 228 171 | 157 | 228 328 |
| Témoin de disponibilité minimisant le nombre de requêtes | Archive publique en clair | 332 067 | 311 | 332 378 |
| Trois fichiers demandés déjà disponibles | Fichiers locaux | 0 | 0 | 0 |

Chaque route distante utilise une seule requête de plage simulée. Le récepteur local a lu les représentations réelles, contrôlé les octets reçus, puis vérifié chaque fichier reconstitué dans son intégralité. Le coût des en-têtes et la disponibilité des sources proviennent des conditions de transport déclarées. Avec un budget de 222 543 octets, le planificateur a refusé la commande. L’historique natif de la mission consigne séparément les décisions de garde, de paiement et de droit d’exploitation.

Exécuter les commandes ci-dessus depuis la racine du dépôt avec Python 3.12, NumPy 2.3.5, SciPy 1.17.0 et le module Python zstandard 0.25.0. Le tableau SHA-256 identifie les deux exécutables et les octets d’origine. L’essai écrit et relit les fichiers effectivement récupérés dans un répertoire temporaire. Les résultats conservés donnent les plans, les coûts en octets et les trois empreintes finales. Les deux commandes `cmp` doivent réussir. Le premier plan sélectionne `stored-delta-service` et le second `literal-archive` pour le cas fourni.

Pour une autre commande homologuée, transmettre son inventaire JSON à l’exécutable voulu. L’opérateur vérifie l’inventaire et les engagements du propriétaire à partir d’un point de contrôle obtenu indépendamment. Il authentifie son dictionnaire local, impute les plages entières ainsi que les en-têtes aux deux plafonds, décode les réponses et vérifie la taille et l’empreinte de chaque fichier. Un refus indique toutes les pièces demandées qui manquaient au départ. L’interface accepte un récepteur, 16 cibles et 16 sources comprenant chacune jusqu’à 12 entrées. Une modification des fichiers détenus ou de la disponibilité des sources exige un nouveau calcul.

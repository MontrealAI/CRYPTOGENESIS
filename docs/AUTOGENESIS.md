# AUTOGENESIS · Offline assurance / Vérification hors ligne

The exact [EVOLUTION original archives](../evidence/EVOLUTION-hosted-originals.zip) now live in the research checkout. SHA-256 is `d30c4e6c4483f7bb02b542c5f08475925b013850f174121af273b1f239accf16`. The ten originals cover the complete nanoda requalification, both detached audits, the libsodium transfer, and the routing experiment and final routing check. The [retained inventory](../evidence/evolution-hosted-inventory.json) binds each original to a specific GitHub artifact ID, workflow and source commit. The earlier [93 EMERGENCE originals](EVOLUTION-ARCHIVE.md) keep their independent archive and inventory.

## Reproduce offline

Open [START-AUTOGENESIS.html](../START-AUTOGENESIS.html) in the bilingual package. From its root, run the following with Python 3.12 or later. Authenticate the repository revision and the inventory SHA-256 through a channel independent of the packet.

```sh
pin=1bfceb417a25e063a0005054f61687013c60fa95370e85f9c844c88ed5176ed2
python3 -m qualification.evidence_packet --inventory evidence/evolution-hosted-inventory.json \
  --inventory-sha256 "$pin" pack evidence/EVOLUTION-hosted-originals.zip /tmp/evolution-review.zip \
  --byte-budget 1170000 15458394768 15458777079 15463619293 15465235562 15467080528
python3 -m qualification.evidence_packet --inventory evidence/evolution-hosted-inventory.json \
  --inventory-sha256 "$pin" review-evolution /tmp/evolution-review.zip \
  --published evidence/nanoda-requalification.json
```

The five-original packet is **1,163,885 bytes**. The detached verifier checks the original artifact digests, file inventories, theorem identities, axiom records, paired input hashes and controls. The AUTOGENESIS exercise rechecked the retained proof evidence without networking. A fresh Lean and nanoda replay is a separate operation under the [EVOLUTION procedure](EVOLUTION-REQUALIFICATION.md). For the public ledger exercise, run `python3 -m cryptogenesis.historical_compat` with OpenSSL 3.5 or later and libsodium. The offline check verified five signed histories and 39 blocks. [Offline verification](../evidence/autogenesis-offline-verification.json)

The original governed migration participant release URL is unavailable. The bilingual AUTOGENESIS distribution supplies the detached EVOLUTION proofs and the five original signed GENESIS and REGENESIS archives for reproduction. The existing native explorer and wallet remain accessible from the start page, using their recorded snapshot and local valueless wallet instructions. A fresh native migration campaign and a browser qualification of this package were outside the verified scope of this run. Independent operation, custody and production admission retain the authority set in the operator runbook.

## Construction and transfer experiment

The unresolved problem was offline access to specific assurance evidence after hosted artifact expiry or under a constrained transfer budget. The engine identified the original artifacts required by the requested workflow scope. It tested staged and streaming assembly under HARNESS, selected a recipe through SUCCESSOR, published the result in Graph, and stored and retrieved the recipe through the Flywheel. The worker could choose only from the reviewed operations. It had no signing or publication authority.

The [acceptance contract](../qualification/autogenesis_contract.json) fixed the selected IDs, byte budgets, five repetitions and promotion rule before the comparison. The study compared the retained recipe with conventional streaming using independently enumerated checklists. The unchanged full-vault approach could not fit the same budgets. The detached verifier checked the resulting packets against the anchored inventory. The confirmation cases were fixed separately from the training case, with no external or blind evaluator. [Raw timings and provenance](../evidence/autogenesis-transport-qualification.json)

| Confirmation scope | Packet | Whole archive | Result |
| --- | ---: | ---: | --- |
| Earlier formal proof evidence | 252,373 B | 158,513,920 B | Byte-identical to the reference. The original detached reviewer reproduced all 385 historical proof and axiom records. |
| Native Arm64 receipts | 4,978 B | 158,513,920 B | Byte-identical to the reference. Preserves the original hardware evidence for review. |
| Signed-archive provider transfer | 16,699 B | 1,198,593 B | Byte-identical to the reference. Preserves the original provider comparison. |

The streaming recipe beat staging in the development run. It produced identical bytes to the strongest conventional method on all three confirmation scopes. The retained recipe did not meet the 10 percent CPU improvement threshold across the three confirmation scopes. The conventional method stays the default. This establishes **bounded construction and transfer**. It leaves autonomous problem discovery, improvement of the inventor and recursive improvement unestablished. No separately metered frontier-model baseline was run. The report retains execution costs. Authoring effort and model inference costs were outside the measurement.

To repeat the comparison, obtain the two original vaults and use `python3 -m qualification.frontier_checkout` to stage the five pinned FRONTIER sources. The group names and the archive bytes are inputs to the experiment.

```sh
python3 -m qualification.autogenesis_evidence_study \
  --frontier-source /path/to/frontier-pinned \
  --evolution evidence/EVOLUTION-hosted-originals.zip \
  --emergence /path/to/EMERGENCE-hosted-originals.zip \
  --out /tmp/autogenesis-review
```

## Reproduction hors ligne

Ouvrez [START-AUTOGENESIS.html](../START-AUTOGENESIS.html#fr) et choisissez le parcours français. La trousse conserve dix archives originales d’EVOLUTION et permet l’examen hors ligne. Obtenez l’empreinte de l’inventaire et la révision du code par un canal indépendant. Exécutez les commandes anglaises ci-dessus depuis la racine, avec Python 3.12 ou ultérieur. Le vérificateur contrôle les cinq archives de la requalification, les engagements des fichiers, les cinq théorèmes du consensus, les 385 énoncés, les axiomes et les contrôles enregistrés.

Avec OpenSSL 3.5 ou ultérieur et libsodium, `python3 -m cryptogenesis.historical_compat` vérifie les cinq historiques publics signés et leurs 39 blocs. L’explorateur natif présente l’instantané de recherche. Le rejeu complet de sa migration nécessite les certificats originaux de ce scénario. [Résultats hors ligne](../evidence/autogenesis-offline-verification.json)

La recette conservée a produit les mêmes fichiers que le spécialiste sur trois nouveaux périmètres, dont des reçus Arm64 et les preuves de changement de fournisseur. La recette n’a pas atteint le seuil de réduction du temps processeur de 10 % sur les trois cas. La construction et le transfert sont vérifiés dans ce périmètre. L’amélioration récursive, la garde de production et l’exploitation souveraine restent soumises à leurs propres critères.

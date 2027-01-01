# Restoring two damaged records · Rétablir deux fichiers endommagés

**Decision.** Use direct retrieval when the archive is reliably online. For mandatory offline recovery, keep the qualified compact packets for their bound ranges. Keep a separate backup where more than two records or the recovery data itself could disappear. No buyer, contract, exclusive rights or cash collection arose from these tests.

**Décision.** Si les archives demeurent accessibles en ligne, privilégier le téléchargement des seuls fichiers manquants. Lorsque le rétablissement hors ligne est essentiel, conserver le fichier de réparation à part. Prévoir une sauvegarde distincte pour toute perte de plus de deux fichiers ou du fichier de réparation lui-même. Ces essais n’établissent aucune vente ni aucun transfert de droits réels.

## Reproduction

Use the supplied original inputs or restore them from the extracted Productive-Economy-v1.zip. The input files are public evidence and public source code. The tool treats them solely as data. No program in inputs is executed. Run the commands in this directory with Python 3.12.16, zlib 1.4 and the zstd 1.5.7 command for comparisons. Codec versions matter for byte identity. Check the release inventory from a trusted source.

```sh
# Only if inputs is absent
python3 -B prepare.py /path/to/extracted-v1
python3 -B extension.py /path/to/extracted-v1

# Rebuild and independently test one original packet
python3 -B range.py B emit B.repair
python3 -B check.py B B.repair
python3 -B range.py B restore B.repair --input /path/to/survivors --output /path/to/new-directory

# E uses the subsequent bzip2 method
python3 -B alternative.py emit E --packet E.repair
python3 -B alternative.py restore E --packet E.repair --input /path/to/survivors --output /path/to/new-directory

# Recompute the evidence
python3 -B benchmark.py --verify
python3 -B alternative.py compare > repeated-challenger.json
python3 -B next.py > repeated-next.json
python3 -B e_cost.py > repeated-timings.json
python3 -B choose.py > repeated-cost.json
cmp cost.json repeated-cost.json
```

Choose a fresh packet filename and output directory. Supply only unaffected members of the selected batch or its damaged files. The output comprises the complete restored batch. The repair command consults its own approved inventory, the supplied surviving files and packet. It does not consult the original input directory. The approval inventory and the surviving packet must be retained. Do not use these tools to recover secrets, keys or unrelated records.

**Mode d’emploi.** Choisir la tranche correspondant au fichier de réparation. Dans le dossier des fichiers restants, ne mettre que les fichiers de cette tranche. Choisir un dossier de sortie qui n’existe pas encore. Vérifier l’empreinte de chaque fichier reconstitué à l’aide du registre d’origine. Cette opération ne vérifie pas les signatures d’une chaîne de blocs.

### What changes across generations

| Work | Evidence | Interpretation |
|---|---|---|
| A | Original 11 public records through H05 | Known development material. A stronger Zstandard equal-row control saves 884 bytes over the delivered method. |
| B and C | 19 disjoint public qualification, execution and HARNESS source files | Frozen code reused on two further orders. Unequal rows save 5,481 bytes relative to the same zlib codec with equal rows. |
| B and C again | Same files, bzip2 instead of zlib | Retrospective choice only. Packet size falls from 39,585 to 36,114 bytes. Testing consumes more CPU. No amendment to a receipt. |
| E | 7 disjoint wallet and browser modules | The preselected bzip2 method saves 1,662 bytes over the zlib arm with matched acceptance. No further order or payment. |

A, B and C have their own original delivery identifiers in the new native trial. The adverse native order D is excluded from productive counts. E is the separate technical follow-up. The manifests in terms.json and next-terms.json record the finite selection rules and exact inputs. These are deliberately distinct public source cohorts, with no claim of random customer sampling or blind discovery. The reviewer uses independent parity arithmetic and tests the production decoder. Verification by a separate party with economic control is still unproven. A second implementation in e_cost.py independently reconstructs both E arms, alternating run order for three paired trials. Exact output comparisons exclude timing observations, which depend on the host. choose.py intentionally uses archived measured timings.

### Mechanism and bound

Each original is verified by size and SHA-256 before compression. The first redundancy row is bytewise XOR. The second is an ordinary weighted parity row over the same bytes. The rows need only the lengths of the largest and second largest compressed records. Above the second length only a single source can contribute. The decoder tries the two possible owners of the remaining suffix and accepts only an exact match, including deterministic re-encoding. No holder may change the inventory. All one- and two-record losses were tested, with additional corruptions, partial files and adverse cases.

For arbitrary independent fixed-length byte strings, two unknown members can vary over all byte combinations even when every other member is fixed. A lossless repair payload then needs at least the sum of the two greatest lengths. The two rows meet that simple bound plus eight framing bytes. This bound treats fingerprints only as external integrity checks. It is no lower bound for structured or mutually dependent sources, alternative compression, fresh network retrieval or the cost of delivery. No claim of a new coding theorem is made.

### Costs and reasons to decline

The full-backup controls concatenate the original files in inventory order before compression, using known lengths for splitting. They tolerate additional damage and can be cheaper to maintain. The fixed-row controls encode actual compressed streams under a shared padding rule. Only the commissioned and explicitly retested alternative paths have full fault-suite results. Every compressed direct pair download was smaller than the corresponding offline packet. A packet is useful when ordinary access fails. No customer was surveyed.

For E, the median CPU cost of building and fully checking the packet was 1.840424 s with zlib and 2.725235 s with bzip2. With both tools installed, the difference is offset at C$150.10 per decimal GB for one copy under the conditional host and energy rates in cost.json. For N identical copies of one checked update and tariff T, the monetary gain before any other costs is N × 1,662 × T / 10⁹ minus differential CPU cost. The initial-installation sensitivity also charges one uncompressed extra script, the recorded challenger and comparison work and a hypothetical C$2 adaptation expense. It assumes one updated operator. If every recipient instead needs that extra 5,478-byte file, the traffic saving reverses. No audience size is inferred.

The sensitivity is a marginal comparison with common support, rights and service assumptions. The C$2 amount is an illustrative surcharge, not a measured development budget. Unpriced acquisition, delays, retries, compensation, liabilities, human work, adaptation, operational support and other missing costs remain unknown. In their absence and without a funded buyer, the commercial decision is abstention. No threshold is a forecast, an obligation or a valuation.

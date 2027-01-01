# Recovery supplement 1 · Public TEST-Y records

**Purpose.** A participant holding an extracted batch and its separate recovery shard can restore any single lost or damaged record locally. The shard costs extra bytes. It does not repair a lost compressed archive or replace the source manifest.

**Before production.** Keep all requirements in acceptance.md and the exact work.json inventory. For each of H05, H10 and H15, supply one raw shard. Its length is the maximum member length of its batch. Each byte equals the XOR of corresponding bytes of all files in that batch, with missing trailing bytes treated as zero. A missing, shortened or altered member counts as a loss. All member identities must be checked against the pinned inventory. A valid intact input returns unchanged content.

**Independent acceptance.** Reconstruct the expected shard separately, then exercise the producer's restore(batch, shard, files) against every single erasure, every single altered record, every truncation, all two-erasure and two-corruption pairs and all mixed pairs. Require byte-exact reconstruction of the entire inventory with zero or one loss. Require ValueError with two losses, with unexpected input names or with an altered or truncated shard. The repair output is a complete dictionary of basename to bytes. No account, payment, new signature, network or external beneficiary is involved.

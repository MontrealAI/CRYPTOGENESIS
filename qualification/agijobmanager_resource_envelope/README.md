# Native Prague code-deposit resource envelope

**The released RC.8 profile refused the 24,537-byte deployment control at its 2,000,000-gas limit.** A standalone Prague run of that same control succeeded at 6,000,000 declared gas and used 4,913,167 gas. The successful CREATE also returned the entire runtime, which is 8,153 bytes above the native worker receipt's 16,384-byte output bound. This establishes a second resource constraint independent of the application-specific constructor policy.

The workload copies a STOP-only runtime from its initcode. It has no chain, token, merchant or privileged business logic. Governed profile admission preceded four actual native deployments signed by both post-quantum families. A separate process replayed the five native certificates and verified two portable runtime proofs. The two reverts left EVM state unchanged. The certified native fees and owner nonces advanced and supply was conserved.

| Runtime | RC.8 at 2M gas | Native charged TEST | Standalone Prague at 6M gas |
|---:|---|---:|---|
| 64 B | Deployed, 12,828 gas | 2,000,080 | Deployed, 12,828 gas |
| 9,950 B | Deployed, 1,992,070 gas | 2,009,966 | Deployed, 1,992,070 gas |
| 10,000 B | Reverted, 2,000,000 gas | 2,010,016 | Deployed, 2,002,085 gas |
| 24,537 B | Reverted, 2,000,000 gas | 2,024,553 | Deployed, 4,913,167 gas; returned 24,537 B |

All reference cases at 2M gas matched the native outcomes. The reported fees are signed valueless amounts charged by the native rules. They differ from gas consumed. The fresh local keyless replay took 5.019 seconds wall, 3.816 seconds user CPU and 1.089 seconds system CPU. A supplemental timeout fault injection returned `WorkerUnavailable` before a certified application outcome existed. An unchanged retry went through the real isolated worker and returned the expected 64-byte runtime.

## Exact source review

The authentic PR #61 preflight ran from `2896a4323f18078534bd74b700800b3cda27c695` and checked all four original Git blob commitments and nine controls. It identifies the published 24,537-byte runtime, a code-only gas floor of 4,907,400, and a 2,907,400-gas deficit at the RC.8 cap. Its verdict remains `STATIC_PREFLIGHT_ONLY`. The newly observed results concern a matched size control, with the no-policy constructor explicitly separate from the original application's constructor and compiled bytes.

| Boundary | Exact RC.8 sources |
|---|---|
| Message and code | 2,000,000 gas, 49,152 bytes input/initcode, 24,576 bytes deployed runtime. [Adapter limits](https://github.com/MontrealAI/CRYPTOGENESIS/blob/4c0d79cc1a5766e151ebe001aa6554a8da9dffe5/sovereign_compute/evm.py#L16-L24) |
| Legacy and sparse state | Legacy full-state execution admits 16 EVM records and 96 slots per EVM record. Sparse execution caps one operation at 128 distinct fetched addresses and 24 materialized or changed records. Per-contract slot and code bounds still apply. Sparse global application growth consumes one page and 65,536 reserved bytes per EVM record under the admitted storage profile. [Legacy world](https://github.com/MontrealAI/CRYPTOGENESIS/blob/4c0d79cc1a5766e151ebe001aa6554a8da9dffe5/sovereign_compute/evm.py#L97-L117) · [Sparse limits](https://github.com/MontrealAI/CRYPTOGENESIS/blob/4c0d79cc1a5766e151ebe001aa6554a8da9dffe5/sovereign_compute/prague.py#L19-L22) · [Storage reservation](https://github.com/MontrealAI/CRYPTOGENESIS/blob/4c0d79cc1a5766e151ebe001aa6554a8da9dffe5/cryptogenesis/state_pages.py#L28-L72) |
| Return and logs | 16,384 binary return bytes, up to 64 worker logs, up to four topics each, and 8,192 bytes for the canonical aggregate log representation. The CREATE result is subject to the same output length check. [Legacy worker](https://github.com/MontrealAI/CRYPTOGENESIS/blob/4c0d79cc1a5766e151ebe001aa6554a8da9dffe5/sovereign_compute/evm_worker.py#L66-L80) · [Sparse worker](https://github.com/MontrealAI/CRYPTOGENESIS/blob/4c0d79cc1a5766e151ebe001aa6554a8da9dffe5/sovereign_compute/prague_worker.py#L141-L154) |
| Isolation and time | 512 MiB process address-space limit, 12 CPU seconds, 17-second supervisor deadline in both Prague adapters. Native deterministic reverts follow bounded execution results. Local worker unavailability is a separate error. [Legacy adapter](https://github.com/MontrealAI/CRYPTOGENESIS/blob/4c0d79cc1a5766e151ebe001aa6554a8da9dffe5/sovereign_compute/evm.py#L140-L159) · [Sparse worker limits](https://github.com/MontrealAI/CRYPTOGENESIS/blob/4c0d79cc1a5766e151ebe001aa6554a8da9dffe5/sovereign_compute/prague_worker.py#L170-L181) |
| Block and peer accounting | Existing Prague actions are issued as single-message native transactions. The separate native ordered Compute batch requires its signed count, bytes and aggregate fuel envelope. Native JSON is bounded at 2 MiB, 20,000 items, nesting depth 24, and 262,144 characters per string. The block body leaves 192 KiB under the codec maximum for its envelope. Local qualification admission applies a 192 KiB non-transfer envelope cap. [Native transaction rules](https://github.com/MontrealAI/CRYPTOGENESIS/blob/4c0d79cc1a5766e151ebe001aa6554a8da9dffe5/cryptogenesis/ledger.py#L525-L553) · [Native codec](https://github.com/MontrealAI/CRYPTOGENESIS/blob/4c0d79cc1a5766e151ebe001aa6554a8da9dffe5/cryptogenesis/codec.py#L13-L17) · [Local admission](https://github.com/MontrealAI/CRYPTOGENESIS/blob/4c0d79cc1a5766e151ebe001aa6554a8da9dffe5/qualification/live_admission.py#L28-L55) |

The compact receipt prototype binds a successful creation to the deployed address, exact length and native code commitment only after the returned runtime matches the proof-authenticated state. It produced 284- and 286-byte compact JSON objects for two certified deployments and refused mismatched runtime bytes. The separate 24,537-byte reference deployment could produce a matching compact commitment. A future governed runtime would need to admit that receipt format explicitly, preserve historical receipt replay, support full runtime retrieval and retain independent bounds on ordinary call and revert data. No production code, receipt, gas limit, signing rule or authority changed in this qualification.

## Reproduction

Install pinned Prague dependencies from the exact RC.8 checkout. Use separately authenticated retained checkpoints. Public evidence includes bound genesis, certificates, code proofs and cold readback. The original four preflight input blob identities appear in the static receipt.

```sh
python qualify.py --source /path/to/exact-RC8 reference
python qualify.py --source /path/to/exact-RC8 interruption
python qualify.py --source /path/to/exact-RC8 verify evidence/native-02 \
  --pin evidence/retained-native-head.json
python qualify.py --source /path/to/exact-RC8 certify /path/to/fresh-native
```

## Résumé français

Le profil RC.8 a effectivement refusé le déploiement témoin de 24 537 octets avec une limite de 2 000 000 de gaz. Le même code d’essai, dépourvu de politique de chaîne ou de jeton, a réussi dans Prague autonome avec une limite de 6 000 000 et une consommation de 4 913 167. Le moteur a retourné les 24 537 octets du code déployé, soit 8 153 octets de plus que la limite native des données de retour. Le rejeu indépendant des cinq certificats valide les deux preuves de code et le rapprochement des frais, des nonces et de l’offre. Un prototype de reçu compact vérifie le lien avec le code authentifié. Le profil de production conserve ses limites et ses règles. La qualification complète d’AGIJobManager et l’admission gouvernée d’un nouveau profil sont des travaux distincts.

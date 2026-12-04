# Certified-time OpenZeppelin TimelockController

**PASS for a 17-TEST timed release on SOVEREIGN Prague v4.** The original MIT-licensed OpenZeppelin 4.9.6 TimelockController was compiled unchanged and deployed through certified native dual-family authorization. The contract used its existing payable funding, scheduling and execution interfaces. Its 7,492-byte deployed runtime matched the compiler bytes exactly.

| Certified height | Unix second | Operation | Outcome | Native principal |
|---:|---:|---|---|---:|
| 5 | 1,796,400,008 | Deploy | Success | 0 locked |
| 6 | 1,796,400,009 | Fund | Success | 17 locked |
| 7 | 1,796,400,010 | Schedule with a ten-second delay | Success | 17 locked |
| 8 | 1,796,400,019 | Execute one second before the deadline | Reverted | 17 locked |
| 9 | 1,796,400,020 | Execute at the exact deadline | Success | 17 credited once |
| 10 | 1,796,400,021 | Repeat the operation | Reverted | 0 additional credit |

The standard ABI returned the scheduled timestamp 1,796,400,020. Both refused calls preserved EVM state and returned the exact standard operation-not-ready error. The settlement emitted the expected ordered event and the operation became done. The recipient's native balance rose from 20,000 to 20,017 TEST. The chain conserved 60,260,000 TEST. The operator paid 10,008,981 valueless native units in total signed fees, including deployment and both reverted attempts.

Keyless replay verified all ten certificates, the exact signed inputs, state roots, operation states, terminal contract proof and recipient balance proof. Eleven imported source files matched the integrity-pinned original npm release. Independent compilation reproduced the identical compiled artifact. The run used one administrator and explicitly supplied times on a valueless sealed fixture. Live UTC observation, geographic administration, production deployment and economic viability remain outside this result.

## Reproduction

Authenticate the expected head independently and verify `SHA256SUMS`. The tested source is local commit `70c7108b7dffb8efdaac259c203223412c7e3829` with tree `e6c8d637e51f876bf2cbd2cf704eb440ff186c9e`, byte-identical to the public temporal PR head `195fe3fe354faa3ace594886279839cbc6cdbaed`. The guarded runner accepts either exact commit with the same authenticated tree. Use Python 3.12 or later and the exact repository Prague dependencies. Install Node dependencies from the included lock.

```sh
sha256sum -c SHA256SUMS
python qualify.py --source /path/to/exact-time-source verify evidence/native-01 \
  --head /path/to/separately-authenticated-head.json
npm ci --ignore-scripts
python qualify.py --source /path/to/exact-time-source certify fresh-fixture \
  --node-modules "$PWD/node_modules" --lock "$PWD/package-lock.json"
```

## Résumé français

Le contrat TimelockController d’OpenZeppelin a été déployé sans modification dans le profil natif Prague v4. Le mandat a verrouillé 17 TEST et fixé sa libération à la seconde Unix 1 796 400 020. L’exécution une seconde avant l’échéance a échoué. À l’échéance exacte, le compte destinataire a reçu 17 TEST une seule fois. Le rejeu sans clés a vérifié les dix certificats, les preuves du contrat et du bénéficiaire et la conservation de l’offre native. Les dates ont été fournies au banc d’essai local et les unités étaient fictives.

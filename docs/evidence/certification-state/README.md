# Local proposal execution reuse

Each ledger keeps at most one checked proposal for its current parent. Reuse requires identical canonical proposal bytes, the same parent state and the same cryptographic backend. A local fork copies the candidate and continues to enforce the required vote and quorum checks. Independent recovery starts with a cold ledger. The pinned direct-round verifier is byte-identical to its original source.

On the ordinary, 14-operation ERC-4626 workload with the same in-memory OpenSSL backend and REVM worker, the median of three signed lifecycles moved from 4.072 s to 3.796 s. Ledger executions fell from 152 to 57 across setup and the lifecycle. The subprocess OpenSSL measurements and the exploratory candidate are retained in the raw record. Geth ran the same 14 application outcomes at a 0.458 s median on this host, with its own authentication and finality boundaries. [Evidence](local-certification.json)

An authenticated public RC.12 installation replayed all 19 candidate certificates and all 14 application receipts without keys. The candidate separately replayed the previously hosted native archive. The local runs passed 48 ledger, round and account checks and 12 Stellar source and escrow checks. A first attempt to edit the pinned legacy verifier failed its source-integrity check. The final implementation keeps that historical file intact and reuses checked state through the ledger.

The first hosted Stellar run identified two historical readers whose transitive source hashes require explicit enrollment. The candidate adds its own exact source profiles alongside the retained profiles. It reproduced the original pinned domain receipt, with its own measured elapsed time. [Stellar replay](stellar-domain-replay.json)

To reproduce the ordinary comparison on two exact source checkouts, use the authenticated standard fixture directory and REVM worker from the [hosted vault qualification](https://github.com/MontrealAI/CRYPTOGENESIS/actions/workflows/revm-vault-comparison.yml). Run the same probe with each checkout on `PYTHONPATH`, the same selected OpenSSL library and separate output directories. The probe reports inclusive timings and execution counts. The timing categories can overlap.

```sh
PYTHONPATH="$source_checkout" "$python" "$probe" "$standard_fixture" "$worker" "$new_output" \
  --libcrypto "$verified_libcrypto" --repetitions 3
```

## Français

Chaque registre conserve au plus une proposition déjà exécutée pour son parent courant. La réutilisation exige les mêmes octets canoniques, le même état parent et le même moteur cryptographique. La vérification des votes et du quorum reste obligatoire. Le temps médian passe de 4,072 s à 3,796 s pour le scénario ERC-4626 ordinaire dans les mêmes conditions. La vérification sans clés depuis RC.12 a reproduit les 19 certificats et les 14 reçus applicatifs. Les mesures locales de Geth suivent ses propres règles d’autorisation et de finalité.

# Capacity Ω — native wallet and projected RPC
## Scope / Portée

Research only, production HOLD. Actual installed, signed native TEST execution with synthetic reviewed capacity and a single administration. No real SOV or live change.

The historical static 2M ceiling was still embedded in the wallet's native intent and projected RPC code even after v7 introduced an admissible signed resource envelope. Both paths now derive their admissible ceiling from the same native rules. The wallet controls and validates resource reservation independently; no application may inject a reservation, and typed Ethereum envelopes remain refused rather than silently reinterpreted.

Dans le laboratoire TEST signé, le portefeuille et le RPC projeté utilisent la capacité autorisée par les règles natives v7, sans limite arbitraire de 2M héritée. Le résultat ne constitue ni une qualification du réseau public, ni une compatibilité complète avec les transactions Ethereum signées.

## Reproduce / Reproduire

Exact local runtime tree `a1486ea04036d3a0135529a4692b17b77c7a23f0` before adding these three research-only files; local commit `50f25458688909d430f7ad46f3fe6250f98713b9`. Installed wheel SHA-256 `e44d237abdd62096597293d2adf4776bb48cd9e71d145ee497fcf0fc16a0c49f`. Use the same runtime source, pinned dependencies and OpenSSL 3.5+ on Linux. Fresh identities produce a distinct TEST Genesis, so do not expect identical fresh roots.

```sh
python -B research/capacity_omega/native_wallet_rpc_v7_test.py --source <exact-source> --output <new-test-directory>
```

Actual qualification: eight certified blocks, 4M gas reservation, exactly 2,024 gas consumed by small CREATE, exact 4M static call returning integer 1. Eleven refusal cases including missing quorum, application resource injection, cross-domain identity, a typed envelope and excessive reservations. Separate cold process independently reconstructed H8 and total supply 100,260,000 TEST units (zero decimals, isolated fixture). This is **not** 4M gas consumed or a field benchmark.

Independent source gates retained historical producer identity and accepted only an exact additive reader closure. Domain 135, state 178 dependency members; 652/652 exhaustive gate checks in separate review. Root re-executed four state plus ten domain regressions, including actual historical signed SQLite replay, all PASS. No changed old producer digest or silent universal allowlist. The prior combined and finite reader closures remain usable only with their original exact RPC bytes. Actual installed source replay, independently reconstructed receipts and scope restrictions matter more than a count of passing tests.

The historical C1 and Integration 06 experiments remain separate immutable source-bound research. The native wallet correction is not a constitutional adoption. Public participant admission, actual independent custody, maximum measured distributed capacity, general Ethereum envelope compatibility, and final integrated qualification remain open.

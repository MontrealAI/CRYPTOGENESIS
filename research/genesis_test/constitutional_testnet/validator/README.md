# RC9 Linux validator and wallet rehearsal

Use only these scripts and the pinned, valueless TEST wheel. They accept no signer, live peer address or standing authority. Each installation is fresh, private and temporary. None enrolls a production validator. The constitutional fixture uses `sovereign.constitutional-test.rehearsal.v888.1` and its pinned parity register. It confers no R3.11 adoption, LIGHT continuity, external consent or authority over financial SOV.

The RC7 recipe and checks stay unchanged. The new installer extracts the RC9 wheel into a private runtime using the original operator's inventory layout, checks the wheel, helper hashes, package version and actual import locations, then invokes the original service code. The service scope string remains `disposable-constitutional-rc7`. No Kubo transport or equivalent is claimed. The local work covers a gap between the RC7 validator workflow and RC9 installation plus observer checks.

## Inputs

Run as a non-root user on Linux x86-64, CPython 3.12, OpenSSL 3.5 CLI, libcrypto.so.3 with ML-DSA-65 and SLH-DSA-SHA2-128f, libsodium.so.23, SQLite and IPv4 loopback. The supervised path also requires Unix-domain sockets and peer credentials. No pip or network download. Work in an isolated Linux environment with no live wallet, signer, deployment credentials or external routes.

Use an independently reviewed checkout for `CHECKOUT`. The helper pins match `122573cdf3c5ae655adff2cdb4efba3cd9d3f681` under `research/genesis_test`. Required inputs are `rc7_validator/{node,rehearsal}.py` and `constitutional_testnet/{authority_drill.py,constitution-parity-register.json}`. The optional wallet test also reads `rc7_validator/wallet_roundtrip.py`. Verify the RC9 wheel independently. Its expected SHA-256 is `785925266c7e47f359e506531ecd0d9a6faed6cf8995e5cb2e149cbc4dd3ceaa`. Set `LAB` to this directory and `WHEEL` to the local wheel path. Each generation command creates a different ephemeral origin and TEST receipts. Use a new output path for each run.

## Primary supervised validator test

```bash
set -euo pipefail
umask 077
ulimit -c 0
python3 -ISB "$LAB/rehearse.py" "$CHECKOUT" "$WHEEL" "$PWD/supervised" --run-disposable-test
```

This invokes the unchanged `Fleet` and `play`. It exercises ten journal-backed local software brokers, enrolled transport and explicit mutual TLS discovery, restart by the supervisor, two-seat minority hold, recovery of interrupted intake, same-height witness renewal, rejection of an unapproved replacement, retirement, incoming possession, successor sync, encrypted broker restoration using the existing signing journals and a successor quorum. The final TEST proof uses local storage and a fresh keyless reader after peer shutdown. A failed broker startup is a HOLD. There is no fallback to software-key mode in this command.

## Separate software-key integration tests

```bash
python3 -ISB "$LAB/peer_fixture.py" "$CHECKOUT" "$WHEEL" "$PWD/software" --run-software-test
python3 -ISB "$LAB/wallet_fixture.py" "$CHECKOUT" "$WHEEL" --run-software-test
```

The first test starts four real loopback mTLS processes through the wheel's `LiveNetwork`, then a fifth replaces one of them. The driver independently verifies all role consents before startup. The fixture supplies disposable in-process signing keys. It reopens a killed peer while only two voters are available. It checks a pending transfer, a denied duplicate after settlement, two signed witness observations at H1, founder permission, refusal with only two governors, three-governor approval, successor catch-up, post-change finality and return of an offline survivor. The H1 and H4 transfers are 7 and 11 TEST atoms with 9 atoms in fees each. The issuer's 36-atom debit includes both fees. Total supply remains 10^18 TEST atoms.

The second command runs the unmodified wallet integration exercise. It creates a separate temporary H3 history and returns a summary. This covers four-peer disk restart, three desktop HTTP sessions, lost acknowledgement, prevention of a second send, change of intake seat and local verification of all receipts. It does not qualify a browser, independent custody, a second physical device or the supervisor.

## Verify retained H4 evidence

Set `PROOF` to the directory containing `history/`. Supply the independently retained anchor SHA-256 as `PIN` to a new installation. The reader consumes ten public files. It ignores the producer's summary, authenticates the signed history at its historical issuance time, checks the two earlier H1 witness bundles and enrolled roles, and restores an empty SQLite store without signing keys.

```bash
python3 -ISB "$LAB/rehearse.py" "$CHECKOUT" "$WHEEL" "$PROOF" --verify "$PIN"
```

The historical receipts cannot establish current freshness, controller independence or continuous availability. The proof does not encode the process supervisor, admission queue or host lifecycle. Reproduce those observations by running the appropriate integration test. Neither suite qualifies cross-host exclusive signing, independent administration, IPFS, public deployment or a release.

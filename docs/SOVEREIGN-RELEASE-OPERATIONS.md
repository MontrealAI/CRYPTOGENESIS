# SOVEREIGN Ω release operations and qualification

Use [the native operating handoff](SOVEREIGN-MAINNET-IMPLEMENTATION.md) for transport, independent witnesses, fixed-supply monetary rules and signer continuity. Use the [English wallet guide](WALLET-EN.md) or [guide français](WALLET-FR.md) for desktop installation, verification and recovery.

## Capacity and admission

New sustained genesis ceremonies can sign a `native_batch` object with `max_transfers` and `collect_ms`. The maximum transfer count is between 2 and 64 and the maximum collection delay is 5 seconds. The payload budget is 256 KiB, with headroom for the repeated candidate and PQ quorum signatures in round progress. Each batched transfer has a distinct sending account. Governance, account sponsorship, key recovery and other control operations still occupy their own block. Previous genesis documents keep their original single-intent rule.

The verified relay offers a wave of signed intents over the same authenticated operator-local bridge and independently verifies certified inclusion for each envelope. Use the optional [native admission systemd drop-in](../deploy/sovereign-admission-native.conf) when serving a live native mirror. Expose only the public head and seal directory to the gateway and relay operators. The certified native suffix keeps the keyless gateway view current beyond the separate witness checkpoint.

Measure the intended load with the [matched valueless harness](../qualification/launch_capacity.py). Provide funded account count, simultaneous distinct senders, peak transfer and sponsored registration rates, acceptable p95 finality and validator count. Compare a fixed workload and runtime across the old and new profiles. The harness reports observed inclusions and latencies instead of claiming throughput from the configured maximum. Its transfer-only control does not qualify sponsored registration load or sustained production capacity. Use the approved production topology and observed operator costs to assess coverage of the native fee and compensation rules.

## Exact installation package

```sh
make release
export SOURCE_DATE_EPOCH="$(git log -1 --format=%ct)"
python -m pip wheel --no-deps --no-build-isolation --wheel-dir dist .
python -m qualification.wallet_package --source "$(git rev-parse HEAD)" \
  --epoch "$SOURCE_DATE_EPOCH" --wheel dist/cryptogenesis_omega-0.1.0-py3-none-any.whl
(cd dist && sha256sum -c SOVEREIGN-WALLET-*.tar.gz.sha256)
```

Use the pinned CI build tools recorded with the release. The source archive, wheel, desktop installer and shell scripts remain independently buildable. Reproduce the wheel from an exact checkout and the extracted source. The package includes its checksum and application installation metadata. Reproducible builds remain separate from independently signed distribution approvals.

The valueless installed user-journey harness lives at `python -m qualification.wallet_journey --help`. It drives the installed Linux application against four live mTLS native processes. It checks profile import, account creation and sponsorship, QR round-trip, exact fee review, interrupted delivery and exact retry, certified inclusion, backup restoration, key rotation and prepared recovery after the original key file is removed. A separate French mobile-size test checks the responsive browser experience. Preserve the signed histories, exact checks, local and hosted build manifests, screenshots and adverse outcomes with the source revision.

## External dependency and activation register

| Dependency | Current software boundary | Required before affected production use |
| --- | --- | --- |
| Launch workload | Signed batches, bounded queue and capacity comparison are implemented. | Owner-approved account and transaction mix, finality objective, production topology and independently administered load measurement. |
| Cryptographic regeneration | Existing PQ signing, governed key and seat rotation, prepared recovery, isolation of reserve research and a two-family production floor. | A third eligible signing family, independently reviewed provider and device support, compiled protocol integration and authenticated enrollment before governed family retirement. |
| Device custody | Pinned signer-provider route, contextual phase authorization and durable signing journal. | Physical PQ hardware, separate operator enrollment, rollback and continuity drills. |
| Network and history | Native mTLS, keyless HTTP edge, separately pinned witnesses, certified pages, replay, renewal and pruning. | Separate operator and witness administrations, offsite recovery drills, independently held archive copies, production DNS and certificates. |
| Validator economics | Exact native fees, fixed supply, basis-point payout and audited local accounting. | Authorized private allocations, actual operating costs, verified demand and a sustainable payout policy. |
| Wallet distribution | Portable Linux installer, source scope licence, PQ release-quorum verifier and retained rollback floor. | Independent release authorities, first trusted production pin, package distribution endpoint and independent desktop security review. |
| Mobile wallet | Responsive bilingual browser experience has a separate test. | A native mobile application still requires a target-specific local verifier and custody integration, platform builds, on-device qualification and authorized distribution. |
| MetaMask and Ledger | Read-only Snap package and host device transcript package. | Vendor runtime tests and authorized Snap publication. A Ledger device app, secure-element integration, physical testing and vendor review remain pending. |
| Financial activation | Financial startup still checks the exact chain, source, topology and external evidence commitments against its separately pinned authorizers. | Independent audit and acceptance of the exact release, approved private ceremony inputs and explicit owner authorization. |

No extension receives the power to sign owner transactions, change native policy or determine consensus. The core and wallet operate without external intelligence, external financial settlement or commercial wallet providers.

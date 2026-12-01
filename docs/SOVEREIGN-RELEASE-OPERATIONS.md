# SOVEREIGN Ω release operations and qualification

Use [the native operating handoff](SOVEREIGN-MAINNET-IMPLEMENTATION.md) for transport, independent witnesses, fixed-supply monetary rules and signer continuity. Use the [English wallet guide](WALLET-EN.md) or [guide français](WALLET-FR.md) for desktop installation, verification and recovery.

## Capacity and admission

New sustained genesis ceremonies can sign a `native_batch` object with `max_transfers` and `collect_ms`. The maximum transfer count is between 2 and 64 and the maximum collection delay is 5 seconds. The payload budget is 256 KiB, with headroom for the repeated candidate and PQ quorum signatures in round progress. Each batched transfer has a distinct sending account. Governance, account sponsorship, key recovery and other control operations still occupy their own block. Previous genesis documents keep their original single-intent rule.

The verified relay offers a wave of signed intents over the same authenticated operator-local bridge and independently verifies certified inclusion for each envelope. Use the optional [native admission systemd drop-in](../deploy/sovereign-admission-native.conf) when serving a live native mirror. Expose only the public head and seal directory to the gateway and relay operators. The certified native suffix keeps the keyless gateway view current beyond the separate witness checkpoint.

Measure the intended load with the [matched valueless harness](../qualification/launch_capacity.py). Provide funded account count, simultaneous distinct senders, peak transfer and sponsored registration rates, acceptable p95 finality and validator count. Use `--sponsorships-per-wave` for mixed waves and size the sender population independently of the validator count. Both profiles must certify the same transaction mix and account for the same fees. Use an independent deployment on the approved production topology to qualify sustained performance and measure operator costs against native compensation.

Serve `/v1/sync/body/<height>` from a public archival seal directory for wallet history that precedes the signed state checkpoint. The wallet validates each body against its authenticated descendant and checks the genesis pointer before marking the history complete. Archival retrieval updates a separate local table. The previously verified state remains available if an archival page is missing or inconsistent. Independent operator recovery requires complete native seals and detached replay.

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

The valueless installed user-journey harness lives at `python -m qualification.wallet_journey --help`. It drives the installed desktop application against four live mTLS native processes. It checks profile import, account creation and sponsorship, QR round-trip, historical inclusion before the checkpoint, imported transfer review, exact fee review, interrupted delivery and exact retry, certified inclusion, backup restoration, key rotation and prepared recovery after the original key file is removed. The French mobile-size check exercises the responsive browser. Preserve signed histories, exact checks, local and hosted build manifests, screenshots and adverse outcomes with the source revision.

## External dependency and activation register

| Dependency | Current software boundary | Required before affected production use |
| --- | --- | --- |
| Launch workload | Signed batches, bounded queue and capacity comparison are implemented. | Owner-approved account and transaction mix, finality objective, production topology and independently administered load measurement. |
| Cryptographic regeneration | Existing PQ signing, governed key and seat rotation, prepared recovery, isolation of reserve research and a two-family production floor. | A third eligible signing family, independently reviewed provider and device support, compiled protocol integration and authenticated enrollment before governed family retirement. |
| Device custody | Pinned signer-provider route, contextual phase authorization and durable signing journal. | Physical PQ hardware, separate operator enrollment, rollback and continuity drills. |
| Network and history | Native mTLS, keyless HTTP edge, separately pinned witnesses, certified pages, replay, renewal and pruning. | Separate operator and witness administrations, offsite recovery drills, independently held archive copies, production DNS and certificates. |
| Validator economics | Exact native fees, fixed supply, basis-point payout and audited local accounting. | Authorized private allocations, actual operating costs, verified demand and a sustainable payout policy. |
| Wallet distribution | Linux installer, reproducible macOS evaluation bundle, open wallet source, PQ release-quorum verifier and retained rollback floor. | Independent release authorities, first trusted production pin, distribution endpoint, independent desktop security review and Apple Developer ID signing and notarization for public macOS distribution. |
| Windows x64 wallet | Per-user installer and Start menu link, a pinned embedded runtime, private directories with Win32 access checks, memory-only post-quantum signing and the same verified wallet workflow. | Exact-source Windows acceptance evidence, independent desktop security review, approved public release signature and authorized distribution. The Windows wallet trial uses real valueless native certificates from an in-process fixture. |
| iOS and Android | Shared wallet, memory-backed cryptographic adapter and verification source, with separately tested responsive browser views. | Native platform application, isolated custody and verifier integration, installers, physical device qualification and authorized distribution. |
| MetaMask and Ledger | Snap preview and unsigned file handoff to explicit native authorization, plus host device transcript adapter. | MetaMask runtime tests and authorized Snap publication. Ledger device app compilation and independently reviewed PQ secure-element integration, physical testing and vendor review. |
| Financial activation | Financial startup still checks the exact chain, source, topology and external evidence commitments against its separately pinned authorizers. | Independent audit and acceptance of the exact release, approved private ceremony inputs and explicit owner authorization. |

No extension receives the power to sign owner transactions, change native policy or determine consensus. The core and wallet operate without external intelligence, external financial settlement or commercial wallet providers.

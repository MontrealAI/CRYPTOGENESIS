# SOVEREIGN Ω release operations and qualification

Use [the native operating handoff](SOVEREIGN-MAINNET-IMPLEMENTATION.md) for transport, independent witnesses, fixed-supply monetary rules and signer continuity. Use the [English wallet guide](WALLET-EN.md) or [guide français](WALLET-FR.md) for desktop installation, verification and recovery.

## Capacity and admission

New sustained genesis ceremonies can sign a `native_batch` object with `max_transfers` and `collect_ms`. The maximum transfer count is between 2 and 64 and the maximum collection delay is 5 seconds. The payload budget is 256 KiB, with headroom for the repeated candidate and PQ quorum signatures in round progress. Each batched transfer has a distinct sending account. Governance, account sponsorship, key recovery and other control operations still occupy their own block. Previous genesis documents keep their original single-intent rule.

The verified relay offers a wave of signed intents over the same authenticated operator-local bridge and independently verifies certified inclusion for each envelope. Use the optional [native admission systemd drop-in](../deploy/sovereign-admission-native.conf) when serving a live native mirror. Expose only the public head and seal directory to the gateway and relay operators. The certified native suffix keeps the keyless gateway view current beyond the separate witness checkpoint.

Measure the intended load with the [matched valueless harness](../qualification/launch_capacity.py). Provide funded account count, simultaneous distinct senders, peak transfer and sponsored registration rates, acceptable p95 finality and validator count. Use `--sponsorships-per-wave` for mixed waves and size the sender population independently of the validator count. Both profiles must certify the same transaction mix and account for the same fees. Use an independent deployment on the approved production topology to qualify sustained performance and measure operator costs against native compensation.

Serve `/v1/sync/body/<height>` from a public archival seal directory for wallet history that precedes the signed state checkpoint. The wallet validates each body against its authenticated descendant and checks the genesis pointer before marking the history complete. Archival retrieval updates a separate local table. The previously verified state remains available if an archival page is missing or inconsistent. Independent operator recovery requires complete native seals and detached replay.

### Account registration above 1,024

Start with a fresh output directory. Retain the terminal head separately and give the verifier an authenticated copy of it.

```sh
python -m qualification.account_capacity certify account-history --head retained-head.json
python -m qualification.account_capacity verify account-history --head retained-head.json
```

The fixture opens 704 disposable accounts and certifies 323 sponsored registrations, each with the new owner's proof of possession. The last owner spends from account 1,027. A fresh verifier replays all 324 three-of-four dual-signature certificates, checks fees and supply, restores the account pages and verifies the wallet balance on page 65 against the retained head. It also rejects a modified balance. This single-host run exercises account growth and accounting. The configured 32,768-account limit, sustained network throughput and independent validator operation require separate measurements.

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

## Founding release asset inventory

Use [the production publication workflow](SOVEREIGN-PRODUCTION-PUBLICATION.md) to authorize and publish the immutable founding software. Retain its exact `release-manifest.json` in the later SOV founding package alongside the independently authenticated genesis, constitution and acceptance evidence. Protected founding decisions bind those same bytes to the specific SOV chain and topology.

After the protected founder decisions, run `python -m qualification.founding_publication verify` with the pinned SOV genesis, exact source, admitted founding package, independently downloaded production directory, and its independently retained `--publication-policy-pin`. The verifier authenticates both quorums and checks that the published and founding manifests have identical bytes. Retain its keyless readback alongside the canonical qualification evidence. For a standalone SOV rehearsal, `founding_publication prepare` still builds a genesis-bound rehearsal inventory from a curated local asset directory.

## External dependency and activation register

| Dependency | Current software boundary | Required before affected production use |
| --- | --- | --- |
| Launch workload | Signed batches, bounded queue and capacity comparison are implemented. | Owner-approved account and transaction mix, finality objective, production topology and independently administered load measurement. |
| Cryptographic regeneration | Existing PQ signing, governed key and seat rotation, prepared recovery, isolation of reserve research and a two-family production floor. | A third eligible signing family, independently reviewed provider and device support, compiled protocol integration and authenticated enrollment before governed family retirement. |
| Device custody | Pinned signer-provider route, contextual phase authorization and durable signing journal. | Physical PQ hardware, separate operator enrollment, rollback and continuity drills. |
| Network and history | Native mTLS, keyless HTTP edge, separately pinned witnesses, certified pages, replay, renewal and pruning. | Separate operator and witness administrations, offsite recovery drills, independently held archive copies, production DNS and certificates. |
| Validator economics | Exact native fees, fixed supply, basis-point payout and audited local accounting. | Authorized private allocations, actual operating costs, verified demand and a sustainable payout policy. |
| Wallet distribution | Linux installer, reproducible macOS evaluation bundle, open wallet source, PQ release-quorum verifier and retained rollback floor. | Independent release authorities, first trusted production pin, distribution endpoint and independent desktop security review. Apple Developer ID signing and notarization apply to the optional notarized macOS distribution path. |
| Windows x64 wallet | Per-user installer and Start menu link, a pinned embedded runtime, private directories with Win32 access checks, memory-only post-quantum signing and the same verified wallet workflow. | Exact-source Windows acceptance evidence, independent desktop security review, approved public release signature and authorized distribution. The Windows wallet trial uses real valueless native certificates from an in-process fixture. |
| iOS and Android | Shared wallet, memory-backed cryptographic adapter and verification source, with separately tested responsive browser views. | Native platform application, isolated custody and verifier integration, installers, physical device qualification and authorized distribution. |
| MetaMask and Ledger | Snap preview and unsigned file handoff to explicit native authorization, plus host device transcript adapter. | MetaMask runtime tests and authorized Snap publication. Ledger device app compilation and independently reviewed PQ secure-element integration, physical testing and vendor review. |
| Financial activation | Financial startup still checks the exact chain, source, topology and external evidence commitments against its separately pinned authorizers. | Independent audit and acceptance of the exact release, approved private ceremony inputs and explicit owner authorization. |

No extension receives the power to sign owner transactions, change native policy or determine consensus. The core and wallet operate without external intelligence, external financial settlement or commercial wallet providers.

### Native transfer fee sponsorship / Parrainage des frais de transfert

A genesis can opt in by setting `native_fees.sponsorship` to `cosigned-transfer-v1`.
The watch-only SDK accepts `client.transfer_request(owner, recipient, amount, fee_sponsor=payer)`.
Both parties inspect the same chain, destination, amount, exact fee, expiry, policy versions and nonces. The owner provides `authorize` fragments. The fee payer provides `sponsor` fragments under a separate signature domain. Combine both sets against the same reviewed request ID and submit through the ordinary admission route. Each party must satisfy its current spending policy. Either party can invalidate its outstanding request by consuming its account nonce before inclusion. A certified transfer debits the payer for the network fee and the owner for the principal, and consumes both nonces atomically. Retry the original signed envelope to retrieve its receipt. Keep fee sponsorship disabled in a historical genesis.

Un réseau de test peut activer le parrainage à la genèse en définissant `native_fees.sponsorship` à `cosigned-transfer-v1`. Le SDK accepte `fee_sponsor=payer` lors de la préparation d’un transfert. L’expéditeur et le payeur vérifient la chaîne, le destinataire, le montant, les frais exacts, l’expiration, les versions des politiques et les compteurs. L’expéditeur signe avec le rôle `authorize` et le payeur avec le rôle `sponsor`. Une fois le transfert certifié, le protocole débite le principal et les frais des comptes respectifs et incrémente leurs deux compteurs. Pour vérifier un envoi interrompu, soumettez de nouveau la même enveloppe signée.

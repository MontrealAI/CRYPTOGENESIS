# SOVEREIGN Ω · Mainnet engineering review

**Release decision. Hold financial activation.** This source candidate enables independent security review and valueless qualification. It has a separate standard post-quantum native profile, explicit fee and registration rules, a keyless submission path and portable recovery verification. Production genesis, signing authority, financial settlement and economic parameters have not been activated.

## Readiness by requirement

| Requirement | Implementation available in this candidate | Implementation still required for financial launch | External qualification |
| --- | --- | --- | --- |
| Native consensus and round progression | Standard-only `LiveNode` performs proposal, prevote, precommit and native application with both signature families. A genesis profile fences off coordinated signing. Four- and seven-peer qualification exercises live intake, failover from an absent leader, repeated finality and restart catch-up. | Recovery after exhaustion of the six-round pacemaker, bounded-memory authenticated catch-up and pruning, and review of the combined runtime against its formal assumptions. | Independent operators exercise partition, crash, Byzantine and capacity conditions. |
| Governed cryptographic regeneration | Separate governors authorize key replacement, governance renewal and applicable family transitions. Existing two-exit SQIsign and FAEST experiments remain isolated and reproducible. | Admit and enroll a third eligible production post-quantum family before an exit from the two-family standard profile. The standard profile refuses retirement that would leave one family. | Review a separate production verifier and signer, interoperability, entropy provenance, side channels and custody independence. |
| Signing and custody | Air-gapped signatures bind each reviewed request and its receipt. A native signing client can use Unix device brokers with pinned local UIDs and verifies returned signatures. SoftHSM exercises PKCS#11 RSA-PSS under the research profile. | Integrate vendor-backed online signing on both standard suites. Complete broker authorization, anti-equivocation and in-flight signer recovery. | Physical device attestation, independent key custody and rollback and disaster drills. |
| Transport and operational security | Native peers use pinned mutual TLS 1.3, authorized topology and local journals. Public account admission is keyless and listens on loopback. | Production public TLS edge, service isolation, rate and storage controls under load, and deployed observability and incident operations. | Independent endpoints, diverse operators and networks, and access and availability assessment. |
| Native accounting and admission | Genesis-bound fees, exact signed atomic debits, recipient possession proofs for sponsored registration, replay-resistant nonces and fixed supply. Old chains retain their original genesis rules. | Authenticated state beyond the existing account and wire caps and measured public admission limits. | Independent conservation, overflow, fee-policy and admission review. |
| Public wallet and transaction infrastructure | Watch-only balance and nonce from a witnessed head, offline transaction assembly, a durable bounded queue and receipts verified from native round and block certificates. | Internet-facing rollout, multi-operator gateways, history indexing and scalable client proofs. | Independent wallet interoperability, UX and recovery testing with test assets. |
| Validator economics | Fees accrue to a declared genesis account. Signed-history reconciliation calculates revenue, net treasury flows and optional declared same-unit operator costs. | Approved compensation and validator participation rules, enforceable disbursements if required by policy, and demonstrated funding under load and loss. | Operators independently attest costs, economics and funding commitments. |
| Historical trust and disaster recovery | Independently verify exact native round seals from genesis and restore a fresh observer without validator keys or vote journals. Protected witness and custodian floor mechanisms remain available. | Efficient authenticated checkpoint bootstrap, durable offsite archival procedures and continuity of in-flight signing locks after primary loss. | Separately administered witnesses and custodians, tested trust-pin delivery, independent backups and recovery drills. |

Four or seven validators require three or five finality votes respectively. The opt-in governance committee computes its own threshold. Genesis identifiers and keys are disjoint across committees and accounts. Witness verification rejects overlapping keys, including keys introduced and removed within one block. Separate logical roles establish the protocol boundary. Operator and custodian independence requires organizational evidence.

## Reproduce the exact source candidate

Use a fresh checkout. Obtain the full commit, Git tree, expected artifact digests and trust pins through the review channels. Build the release separately from signer provisioning.

```sh
git checkout --detach "$REVIEW_COMMIT"
test "$(git rev-parse HEAD)" = "$REVIEW_COMMIT"
test -z "$(git status --porcelain)"

python -m cryptogenesis doctor
python -m qualification.frontier_checkout runs/frontier-upstream
FRONTIER_TEST_SOURCE=runs/frontier-upstream CRYPTOGENESIS_REQUIRE_SOFTHSM=1 python -m unittest discover -v
make consensus-qualification
make release

for validators in 4 7; do
  python -m qualification.native_readiness \
    --validators "$validators" --heights 14 --output "runs/standard-native-$validators"
done
```

Python 3.12+, OpenSSL 3.5+ with its default provider, libsodium and SoftHSM are required for these checks. Use the Linux workflow environment and match each artifact's `commit.txt` to the source. The workflow also preserves original signed histories, pinned CometBFT experiments, adverse controls, reserve qualification and migration evidence. [Exact-source workflow](../.github/workflows/qualification.yml)

```sh
python -m qualification.native_history \
  --genesis public/genesis/genesis.json --seals public/seals \
  --expected-chain-id "$CHAIN_ID" --expected-height "$HEIGHT" \
  --expected-tip "$TIP" --restore-observer recovered-observer

python -m cryptogenesis.economics \
  --archive public/ledger.jsonl --expected-chain-id "$CHAIN_ID" \
  --expected-start-tip "$START_TIP" --expected-tip "$TIP"
```

`native_history` checks the signed proposal, timeout quorum sequence, prevote and precommit proofs, native block certificate, authenticated transitions and terminal commitment. A peer may provide the public bytes. Supply expected pins independently. Restore into a new private observer path. Recovery of signing authority needs the original non-equivocation state, including current round locks.

## Run the opted-in valueless profile

Use `cryptogenesis.genesis_ceremony` with `profile` set to `pq-only` and `native_rounds` and `validator_replacement` set to `true`. Include a disjoint `governors` map of four or seven dual-family policies. Optional `native_fees` specifies `collector`, `transfer` and `registration` in whole base units. The collector must have an existing account. All initial account, governor and validator owners sign the genesis commitment and enrolled ports. Pass the sealed `consents.json` as `--genesis-possession`. Use disposable keys and test allocations for this candidate.

A standard-only peer starts with `python -m qualification.live_peer run` and the independently pinned chain ID, topology digest, topology, certificates, TLS key, genesis and sealed consents. Stage a disposable software signer as `wallet-<version>.json` in the operator's private directory. Consult `--help` and the deployment preflight for network prerequisites. [Deployment preflight](SOVEREIGN-DEPLOYMENT-PREFLIGHT.md)

For `--external-signing`, stage `signers-<version>.json` with schema `cryptogenesis.native-device-signing.v1` and `keys` from the certified policy. Each entry contains its exact DER Base64 `public_key`, a distinct absolute `socket` and the pinned Linux service `uid`. The broker must authenticate its caller and enforce the signing and anti-equivocation policy before using the enrolled key. The transport sends a four-byte network-order JSON header length, the canonical header containing `schema`, `request`, `algorithm`, `public_key`, `message_length`, then the exact raw message. The broker returns a length-prefixed JSON record with `schema`, `request` and the Base64 `signature`. Physical hardware operation requires a qualified broker and devices.

The keyless API from `cryptogenesis.submission serve` exposes `/v1/head`, `/v1/accounts/<id>`, signed intake and transaction receipts. `qualification.native_relay` reads certified round files and offers exact envelopes to the protected local mailbox. An admission receipt is queued. The relay reports certified inclusion after verifying native proofs and the retained witness checkpoint. Balance and nonce follow the latest witnessed archive. Refresh the witnessed view as the relay advances. Keep the public process outside private signing and mailbox access. Publish only public artifacts.

## Qualification limits

The peer runs without AUTOGENESIS Ω, RSI, AGI Jobs or external settlement. The qualification fixtures use separate keys, same-host processes, valueless units and replayable adverse controls. Independent reviewers can bind signed findings to the exact source and evidence digests, including findings that hold deployment.

## Français

Ce candidat permet l’examen du protocole natif, de la gouvernance séparée, de la comptabilité et de la reprise d’un observateur. Les essais utilisent des unités sans valeur et des clés jetables. Le lancement financier reste suspendu jusqu’à la clôture des travaux d’implémentation, aux essais d’opérateurs et de dépositaires indépendants, à la qualification du matériel et à l’autorisation du propriétaire du réseau.

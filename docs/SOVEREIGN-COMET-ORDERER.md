# Optional CometBFT sequencing

CometBFT v0.40.0 supports native ML-DSA-65 consensus keys. This qualification pins upstream commit `0880b4d378f347ab16e54ec677ff50d803f37d62` and uses a source build. The official release provides the source. In the clean source build the CLI's fallback `version` string displays `0.39.0`. Use Go build metadata, the pinned Git revision and artifact checksums to identify the build. The actual validator genesis and independently verified 3,309-byte precommit signatures establish the key type used. [v0.40.0 release](https://github.com/cometbft/cometbft/releases/tag/v0.40.0) · [Native key change](https://github.com/cometbft/cometbft/pull/5875)

## Run both process rehearsals

On Linux amd64 or arm64, install Git, curl, Python 3, sha256sum and the CRYPTOGENESIS prerequisites. The build fetches Go 1.26.5 and upstream CometBFT from their official sources. It checks the toolchain archive's SHA-256 and the toolchain module's published Go checksum-database content hash before execution. The CometBFT checkout must match the exact release commit. Upstream and bridge Go modules build in read-only mode against their checksum locks. The results include both binaries, Go build provenance and SHA-256 checksums.

```sh
sh qualification/build_comet_orderer.sh dist/comet-orderer
for count in 4 7; do
  python -m qualification.comet_gate \
    --go dist/comet-orderer/go/bin/go \
    --cometbft dist/comet-orderer/cometbft \
    --helper dist/comet-orderer/bridge-helper \
    --directory "runs/comet-orderer-$count" --validators "$count"
done
```

Use a fresh directory for each run. Keep the private test wallets, bearer tokens, databases and CometBFT signing files outside publication. Each `public` directory contains the signed orderer proofs, public orderer genesis, pinned admission manifest, qualifying rejection receipts, the native three-block archive and the full check report. The four- and seven-validator groups use separate CometBFT and CRYPTOGENESIS keys. The rehearsals run distinct processes on one host.

## Authority and repeated delivery

CometBFT orders bytes. CRYPTOGENESIS determines whether an account, governance operation or validator certificate is authorized and updates its own ledger. The relay is optional. It accepts a contiguous signed orderer prefix from the independently pinned orderer genesis with a fixed validator set. The verifier reconstructs the block ID, including its part-set commitment, validates the transaction data hash and verifies the native CometBFT precommits. The relay also requires a separately received commitment to a finite admission manifest of exact native envelope bytes for the same CRYPTOGENESIS genesis. The orderer cannot change this manifest or expand its permissions.

The normal CRYPTOGENESIS validator path still checks the enrolled families, the owner nonce and the native quorum. The relay computes the exact next native proposal from the verified native prefix. It submits that proposal through the ordinary continuation path without making substitutions at a newer head. An independently configured relay receiving the same proofs and admission pin must obtain the same proposal bytes at the same native prefix. The database records the orderer cursor, the native height and tip, the native genesis, and both independent pins. Exact native receipts already in certified history are replayed without another debit. A wrong parent, incompatible native history, unavailable certificate, ambiguous eligibility, or invalid sequencing proof stops before that block's cursor advances.

```sh
python -m cryptogenesis.comet_orderer --directory coordinator-data \
  --helper dist/comet-orderer/bridge-helper \
  --orderer-genesis pinned/genesis.json \
  --orderer-genesis-sha256 "$ORDERER_GENESIS_SHA256" \
  --admission pinned/admission.json --admission-sha256 "$ADMISSION_SHA256" \
  --proofs verified-input --through 20
```

Give each relay its own private coordinator directory. Provision the orderer genesis pin and admission digest independently of the proof RPC. Number proofs from height one using eight-digit JSON filenames such as `00000001.json`. A selective rejection is retained with its position, exact envelope digest, native height and tip, and admission digest. Bytes outside the pinned manifest have no route to native voting. A listed envelope can be skipped only when the native state demonstrates one of the explicitly classified reasons, such as insufficient distinct eligible family signatures. A provider failure can be reported similarly to an invalid signature, so unclassified signature errors hold the admitted stream. Preserve the proof, input and cursor for review. This is a finite independently admitted ordering profile. Continuous authenticated queue renewal remains open.

## What the experiment establishes

The live orderer continues producing certified blocks after stopping a process that had proposed an observed block. At least one subsequent native commit has a nonzero round. A second authorized envelope is ordered across this outage and native quorum certifies its application. The test then orders a one-family envelope and a correctly signed envelope outside the pinned admission. It records both rejections against the same native pre-state, delivers a later admitted transaction, and reconstructs the same receipts and rejections from a fresh relay without wallets. A clean replay verifies all resulting native certificates.

CometBFT's round-based liveness applies within the sequencer's own assumptions. The observed consensus keys are ML-DSA-65 only. The upstream default peer transport also uses Ed25519. The sequencer's independent orderer genesis, replica availability, proof availability, custody, P2P trust and signing scheme add dependencies. A broken orderer can delay, omit, or misorder admitted transactions. Native authorization and durable native votes remain necessary for spending or governance. Competing native proposals and mixed sequenced and unsequenced submission can still halt. Serve the tested sequence using the same trusted native genesis and no separate direct writer. The optional ordering tool does not establish native CRYPTOGENESIS view changes, automatic partition recovery at arbitrary phases, an externally deployed permissionless queue or production-grade independent BFT consensus.

The upstream `Validator` associates each identity with one consensus public key. A native multi-family CometBFT design would require a reviewed composite key encoding and verification policy throughout consensus, validator updates, checkpoints and light clients. Configuring different validator key types across the set would change the network's fault assumptions and does not make each approval satisfy two families. The existing native ledger verifies that two-family requirement per identity and remains authoritative in this profile. [Upstream validator definition](https://github.com/cometbft/cometbft/blob/0880b4d378f347ab16e54ec677ff50d803f37d62/types/validator.go) · [CometBFT validator signing](https://github.com/cometbft/cometbft/blob/0880b4d378f347ab16e54ec677ff50d803f37d62/spec/consensus/signing.md)

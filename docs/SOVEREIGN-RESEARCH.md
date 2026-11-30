# SOVEREIGN bounded research

This research pass consumes a public certified history and an operator-pinned terminal checkpoint. It never receives validator keys, wallet files, governance tokens, RPC credentials or a model connection. The result is an advisory research record. Production history verification still uses the ordinary verifier.

## Two distinct objectives

The first run authenticates a shorter certified checkpoint derived from the input and retains the digests of exact signature inputs accepted by OpenSSL. The successor evaluates supply and retirement continuity through a later certified checkpoint and requires independently fresh verification for new signature inputs. With the same declared assumptions and verification budgets, it also checks three rejected inputs covering a missing completion record, a shorter archive under the terminal checkpoint and a conflicting terminal checkpoint. The study works with valueless GENESIS and REGENESIS experiment archives.

Both arms verify the full structural history to the declared terminal checkpoint. The cold arm uses a competent in-memory exact memo within each mission. The retained arm begins the successor mission with verified signatures from the first. Results cover the two complete missions and include prefix verification, initialization, fixture preparation, persistence and restoration. Fetching published upstream source and generating the public archive are common prerequisites measured separately from this experiment. An ordinary externally pinned persistent memo of equivalent scope would offer the same mechanism. The end-to-end verification-call count is the primary predeclared metric. Wall-clock duration is one observation in the named environment.

## Upstream source and execution

The implementation calls the actual HARNESS `EvidenceIndex` and `select_experiments`, the workshop evidence Graph, and the Flywheel `retention.store` and `retention.retrieve` functions. Five source files are pinned by SHA-256 at the [reviewed FRONTIER Ω Git revision](https://github.com/MontrealAI/AGI-Alpha-Invention-Flywheel-Lab/tree/edbbbbe5c20e1bc8a61b599c6419c3727ba2f368). The adapter declares only the inspected local definitions and never initializes the upstream service or runtime. The output records each exact upstream source. It requires Linux to resolve the OpenSSL and libsodium shared libraries for dependency identity.

```sh
git clone --filter=blob:none --no-checkout \
  https://github.com/MontrealAI/AGI-Alpha-Invention-Flywheel-Lab.git frontier-source
git -C frontier-source sparse-checkout init --no-cone
git -C frontier-source sparse-checkout set \
  /flywheel/retention.py \
  /products/alpha-genesis-harness/bridge/adapters.py \
  /products/alpha-genesis-harness/bridge/genesis_next.py \
  /products/alpha-genesis-harness/bridge/workflows.py \
  /products/alpha-genesis-harness/bridge/workshop.py
git -C frontier-source checkout --detach edbbbbe5c20e1bc8a61b599c6419c3727ba2f368

python -m cryptogenesis.sovereign_research --phase retain \
  --archive runs/genesis/elliptic-curve/public/ledger.jsonl \
  --checkpoint runs/genesis/elliptic-curve/public/checkpoint.json \
  --state runs/sovereign-research --frontier-source frontier-source
```

The first run prints `seed_receipt` and `setup_receipt`. Keep them through a trusted channel. A new process can resume successor work with the same archive and checkpoint. It can also take a later full archive and its terminal checkpoint. To retain an existing complete archive before the successor exists, use `--phase retain --prefix-height N` with its own terminal height N. Comparison selects the retained height from the seed and verifies that the later archive contains the identical prefix.

```sh
python -m cryptogenesis.sovereign_research --phase compare \
  --archive runs/genesis/elliptic-curve/public/ledger.jsonl \
  --checkpoint runs/genesis/elliptic-curve/public/checkpoint.json \
  --state runs/sovereign-research --frontier-source frontier-source \
  --receipt "$SEED_RECEIPT" --setup-receipt "$SETUP_RECEIPT"
```

Use the default `--phase all` for a complete one-command study. The state directory contains digest-addressed seed, setup, observation, Graph and report artifacts, a scope-gated Flywheel store and an append-only ResearchJournal. Changing a pinned upstream file rejects the executable source before loading any definition. Changing prior archive bytes, the first checkpoint, relevant verifier source, the loaded cryptographic library or a bound public-source observation invalidates retained evidence. A new terminal block is the intended change and its new signature inputs still require verification. An independent stored digest is necessary to detect complete replacement of research state. The supplied terminal checkpoint's provenance depends on the operator.

## Public-source observations

```sh
python -m cryptogenesis.sovereign_research --phase monitor \
  --state runs/sovereign-research --poll-count 1
```

The monitor observes exact allowed NIST and IETF HTTPS endpoints. It records response bytes by digest and retains unavailable results. A response change opens a review question. For a subsequent invocation, pass the prior observation digest with `--source-receipt`. Polling is bounded to 20 observations per invocation with intervals of at least 30 seconds. An authorized scheduler can invoke it repeatedly. Source material is never executed, and observations confer no promotion authority.

An archive comparison can take the same `--source-receipt` to make the observation content an applicability dependency. Reobserving identical source bytes does not invalidate its applicability. A changed digest or source availability does. This remains a bounded advisory mechanism. It has no independent security audit, remote model integration or authority to change the chain.

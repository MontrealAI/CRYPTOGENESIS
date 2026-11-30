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

## Install the durable observer timer

Use a dedicated Linux observer user with no signing groups, wallet files, node credentials or repository write credentials. Keep validators on separate OS identities and store all signing material outside the observer installation. The packaged service needs systemd user namespaces, DNS and outbound HTTPS. Installation copies only a standalone observer, its storage codec and its public source list. It leaves the timer disabled.

```sh
sh deploy/install-source-monitor.sh
systemd-analyze --user verify \
  ~/.config/systemd/user/cryptogenesis-source-monitor.service \
  ~/.config/systemd/user/cryptogenesis-source-monitor.timer
systemctl --user daemon-reload
systemctl --user start cryptogenesis-source-monitor.service
systemctl --user enable --now cryptogenesis-source-monitor.timer
```

Use the unit path printed by the installer if `XDG_CONFIG_HOME` is set. The default schedule is 00:00, 06:00, 12:00 and 18:00 UTC with up to five minutes of delay. Host policy controls whether a logged-out user manager continues. Check the provider's approval before enabling a persistent user manager. Reset `OnCalendar=` and set a new value using `systemctl --user edit cryptogenesis-source-monitor.timer` to change cadence. Leave the service root and mount allowlist in place. The service sees its own private filesystem root and the explicitly mounted system runtime, resolver, public TLS trust store and observer state. It has no project checkout, wallet directory, control socket or signing code. The only service-owned writable persistent path is its observation state.

The cursor is written only after the referenced observations and any proposal are durably recorded. Every run validates the prior digest and a file lock prevents a second process from polling the same state concurrently. An outage records failure and carries forward the last successful digest. A changed public source creates a focused review advisory with both evidence receipts and explicit human verification steps. Results with every source unavailable exit nonzero after recording the observation. The monitor checks NIST standards and candidate revisions, the IETF composite-signature standard, and the OpenSSL and Debian advisory catalogs. Keep an independent copy of the latest digest to detect wholesale state replacement.

```sh
journalctl --user -u cryptogenesis-source-monitor.service -n 30
python -m cryptogenesis.source_monitor \
  --state "${XDG_STATE_HOME:-$HOME/.local/state}/cryptogenesis-source-monitor" \
  --show-advisory "$ADVISORY_SHA256"
```

To upgrade the observer runtime, stop the timer and service, move the installed `app` directory aside, then run the installer using the reviewed new checkout. Preserve the state directory. Before restarting the timer, verify the new units and compare their first observation with the retained cursor.

The bounded archive study emits its own `upgrade_proposal_sha256` containing the complete proposal, decision, cost and security evidence, applicable assumptions, and reproduction command. Export it with `python -m cryptogenesis.sovereign_research --phase proposal --state runs/sovereign-research --receipt "$UPGRADE_PROPOSAL_SHA256"`. All source and archive research proposals require independent review before any implementation or deployment decision.

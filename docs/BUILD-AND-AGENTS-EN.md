# Build applications and authorize agents

[GENESIS ∞ quick start](GENESIS-PARTICIPATION-EN.md) · [Français](BUILD-AND-AGENTS-FR.md) · [Machine-readable interface index](agent-interfaces.v1.json) · [Historical TEST operator guide](START-HERE-EN.md)

<a id="developers"></a>

## Build a first integration

Work from the authenticated GENESIS ∞ v1.0.0 source archive on Linux, or from a checkout pinned to the same [released revision](GENESIS-PARTICIPATION-EN.md#verify). Pin each development example to the source that supplies its interfaces and fixture. Use CPython 3.12+ with the providers that pass `doctor`. Native Compute histories also need the pinned Wasmtime extra and the witness libraries used by the continuity tests, plus Bubblewrap, libseccomp and a host permitting the qualified isolation profile. `pip install` needs either an approved package index or a local verified wheelhouse for the optional extra. The base wallet requires none of these Compute extras.

```sh
python3 -m venv .dev
. .dev/bin/activate
python -m pip install '.[compute,witness]'
python -m cryptogenesis doctor
python -m unittest -v tests.test_public_protocol_continuity tests.test_public_evolution_commands
sovereign-omega-asset --help
sovereign-agent --help
```

| Directory or interface | Use |
|---|---|
| `cryptogenesis/` | Native authorization, archive replay, wallet SDK and public read interfaces. A client preparing a transfer checks chain, verified nonce, fee, expiry, recipient and active signing policy. |
| `sovereign_compute/` | Native compute SDK, Wasm profile, contracts, Ω Assets, marketplace, service orders and scoped mandates. Prague execution has a separately pinned adapter and qualified subset. |
| `qualification/`, `tests/`, `evidence/` | Runnable producers, canonical tests and published public fixtures. Use the source archive for example inputs. |
| `deploy/`, `pyproject.toml` | Installation tools, service definitions, exact Python extras and console entry points. |
| `cryptogenesis.wallet_sdk`, HTTPS gateway | Prepare and simulate against a verified head; the wallet reviews and signs its roles. Fetch `GET /v1/head` and `GET /v1/transactions/{id}`; independently verify included seals. The native transaction submit route accepts signed envelopes. [SDK and HTTP reference](SOVEREIGN-WALLET-SDK.md) |

Run a complete fixture from a new directory name. The producer records a licensed stock-count service, buyer, reviewers, scoped delegate and a retained successor. The direct-holder and ordinary signed-invoice comparisons use the same workload. The example reader validates every discovery page and the buyer’s actual operating right. It takes no key and sends no transaction.

```sh
python -m qualification.public_commerce run runs/stock > stock-result.json
python docs/example-agent-query.py runs/stock --pins runs/stock/pins.json
```

Expect the report to contain 34 synthetic stock rows, a priority queue of 14 shortages and zero third-party customer receipts. The reader returns `verified: true`, height 55, contract 1 and an active right to operate. It crosses four pages before the terminal cursor in this fixture, including pages that scan unused contract slots. A missing sealed description, missing page or changed terminal pin requires a failed read. The pins generated with your own new run enable local reproduction. When evaluating a third party, obtain their intended pins independently and rerun the verifier:

```sh
python -m qualification.public_commerce verify runs/stock --pins "$TRUSTED_STOCK_PINS"
```

A signed licence grants a specific permission in a specific network and height. It does not settle legal title or physical delivery. [Working asset and licence lifecycle](OMEGA-ASSETS.md) · [Pinned economic research and comparison](MONETARY-RESEARCH-EN.md) · [Terms for contributing changes](https://github.com/MontrealAI/CRYPTOGENESIS/blob/sovereign-testnet-v0.1.0-rc.1/CONTRIBUTING.md)

<a id="agents"></a>

## Read state, propose work and resume safely

Begin with the [machine-readable interface index](agent-interfaces.v1.json). It records CLI actions, the JSON fields for each request and the kind of authority each operation requires. Start with [the read-only example](example-agent-query.py). It loads `chain_id`, `height`, `tip` and `root` from retained pins, replays the signed history, verifies each page using its expected cursor, then checks the named account’s certified licence. A catalogue match only identifies a candidate. Read the separate `can_operate` decision.

| Stage | Authority and result |
|---|---|
| Discover | `discover-page` needs the selected account, objective, unit and access to owner-sealed descriptions. Verify each `verify-discovery-page` result through `next: null`. Keep query and pins fixed across pages. |
| Agree on a job | A service order names the deliverable, provider, reviewer, arbiter, deadline and funding. Lock the criteria before work. Certified acceptance releases the specified settlement. An unsigned submission or a positive self-review cannot pay the claimant. |
| Set limits | An owner can prepare `mandate-grant` with permitted scope, expiry, per-use and total spend plus optional use and stage limits. Review once against the current head, then explicitly sign the exact grant. Each delegate action still needs the enrolled agent’s signature and native admission. |
| Propose and submit | Use `mandate-act` for the enrolled action. Inspect the exact actor, scope, beneficiary, price, fee, cumulative spend and expiry before signing. In a wallet integration, deliver only the unsigned proposal to the local review inbox. Do not pass a vault passphrase to a research process. |
| Resume or revoke | Keep the private stage journal. Synchronize; call `mandate-status` or `mandate-stages`, resolve any already-certified stage and only then prepare `mandate-next`. An owner can sign `mandate-revoke`. After confirmation, fresh use is refused; transaction fees, prior invoices and past certified work stay in history. |
| Evaluate output | Recompute the output, compare its evidence and bind it to the exact job and acceptance criteria. Distinct local fixture keys demonstrate protocol separation. Organizational independence and external customer demand require evidence beyond those keys. |

The successor source adds two read-only commands for interrupted work. A producer runs `mandate-proof` with `{"grant": "<grant-id>"}` after replaying the native certificates. Retain the chain ID, height, tip and state root through a separately trusted checkpoint channel. Provide that proof in `{"grant": "<grant-id>", "proof": <proof-object>, "max_blocks": 8, "after": 0}` to `mandate-resume` with the usual `--history`, `--pins`, `--input` and private `--journal` paths. Repeat in fresh processes while the result says `catching-up`. Each call reads up to the chosen 1–32 seals. The follower authenticates commitments backward from the pinned tip, then reconstructs stages forward and checks their cumulative effects against the certified grant. A completed response provides progress and up to 32 stage receipts. Pass the last stage number as `after` for the next page. Keep the local journal private. Full independent finality verification remains available through `mandate-status`. [Coordinate multiple native grants under one signed spending ceiling](MISSION-COMPOSITION.md)

Native schemas and entry-point help are tied to the installed version. A changed parent, expired mandate, missing provider or resource limit is a reason to refresh evidence or stop. Agents receive no authority over governance, issuance, treasury keys or unrelated wallets. [Agent and economic evidence](PUBLIC-TESTNET-MATRIX.md#english) · [Authenticated wallet and proof formats](SOVEREIGN-WALLET-SDK.md) · [Independent productive review](PRODUCTIVE-FRONTIER.md)

# Cross-domain settlement and exact units

[Français](STELLAR-SETTLEMENT-MODEL-FR.md) · [Acceptance criteria](../qualification/stellar_genesis_bounds.json) · [Frozen profile](../qualification/stellar_domain_model_profile.json) · [Machine receipt](../evidence/stellar-genesis-formal/bounded-settlement.json)

A destination may make one durable decision about a funded lot while disconnected. A source pays the named beneficiary only after receiving an authenticated use decision. It returns the principal to the sponsor only after receiving an authenticated return decision. Silence, expired messages, clock changes and uncertain signing history leave the obligation outstanding. The results below qualify a synthetic specification and exact arithmetic. Financial commissioning, physical deployment and independent institutional operation require separate authority and evidence.

## The bounded experiment

Acceptance commit `38afc92fac4113b60367e29daa1a1d7dfc49ec75` preceded execution. Profile commit `d1fc962af631dec8a398480132f8d3ee3767f1fd` bound the fee treatment to an independently developed implementation plan. All quantities in the released model are public test inputs. There are two authorities and three fixed, competing lots. Each lot has a unique vault, sponsor, beneficiary, version, amount and funding reference. Funding transfers the principal and a future fee into the vault and pays a first fee to the collector. Successful payment or authenticated return pays the second fee and empties that vault. The recipient's right and the vault backing describe the same principal.

The verifier examines the complete reachable graph. Authenticated instructions remain available for delivery or repeated delivery at any later point. Delivery in the wrong order, a closed link, an unavailable endpoint or a retry can leave the state unchanged. This represents arbitrary delay and permanent loss without a bound on trace length. The model admits independent endpoint stops, restoration of the durable prefix, and an indefinite partition. It treats stale signer recovery as refused and assumes a single non-equivocating authority per domain. A compromised authority with a signing key and a rolled-back journal lies outside this guarantee.

| Check | Recomputed result |
|---|---|
| Full fixed point | 1,656 states, comprising 207 economic states and eight combinations of endpoint and link availability |
| Transitions | 44 actions per state, 72,864 edges, including 66,666 self-loops |
| Funding and choices | 780 attempts exceeded currently free native funds, 1,048 opposite decisions were refused and 4,968 elapsed-time attempts preserved custody |
| Independent operations | 560 states had both a completed lot and an outstanding lot. A single lot has one indivisible principal |
| Conditional progress | 508 completion paths from compatible funded positions, after restoration and delivery. Permanent partitions have no progress deadline |
| Graph identity | SHA-256 `018bfbe4c1d54b0beef6d2c4343690ce4d867a415c1074850ce595bc46e543f6` over ordered edges |

Two deliberately weakened one-lot accounting models each recognized two claims on one funded lot. An unguarded timeout did so in two abstract events. Forgetting the durable authorization required three. These short accounting witnesses explain the importance of indefinite suspension and refusal to sign from an uncertain restoration.

## What each invariant establishes

| Invariant | Checked scope and remaining assumption |
|---|---|
| Monetary conservation | Native balances, dedicated vaults and collected fees always sum to the opening quantity. Independently reconstructed exclusive claims, free balances and reserved fees give the same total. |
| Ownership integrity | Only the enrolled sponsor or beneficiary can receive that principal in the applicable outcome. The abstract identity mapping is fixed. |
| Exclusive expenditure | Each lot can issue one irrevocable choice and one terminal native effect. Different lots compete for the actual available funds. |
| Authority integrity | A matching earlier authorization is required at each receiver. Incorrect authority and incorrect binding have no effect. Enrollment and authentication of real keys require implementation evidence. |
| Historical continuity | Accepted authorizations and effects grow monotonically. A fresh verifier reproduces the complete graph digest. Archiving, certificates, and signatures require separate replay. |
| Settlement integrity | Local finality occurs at a durable use or return decision. Source knowledge requires delivery. Native finality is the authorized payment or refund. A funded, unreachable lot stays backed. |
| Domain isolation | Each decision names one fixed lot. Unrelated lots may progress independently. Multiple clock domains, institutional compromise and coupled resource exhaustion need operational evaluation. |
| Execution integrity | Only admitted transitions change balances and custody. Native signature or execution-engine correctness is outside this specification. |
| Recovery integrity | Reopening the authoritative durable prefix preserves commitments. A stale or unavailable prefix confers no signing rights. The model assumes durable non-equivocation. |
| Resource boundedness | Three immutable operation identities, two endpoints and a 20,000-state verifier cap. Finite enumeration does not measure network bandwidth, storage lifetime or physical throughput. |

## Exact representation without a monetary change

For an integer quantity `q` at decimal scale `s`, the represented value is `q / 10^s`. The public synthetic range is zero through the codec's `2^63 − 1`, at scales 0 through 18. Increasing scale multiplies by the decimal factor only when the result fits. Decreasing scale requires an exact zero remainder. A fractional result, overflow, invalid scale or non-integer input is refused. The conversion assigns no new ownership, alters no vesting, and changes no on-chain configuration.

Across all 361 ordered scale pairs, Z3 4.13.3 and cvc5 1.3.2 independently returned `unsat` for all 133 searches for violations of the range guard, round trip in either direction, exact divisibility, injectivity or conservation of representable sums. An independent rational arithmetic implementation compared 95,988 inputs, including 0 through 255 and full-width boundary cases. It accepted 49,695 exact round trips and refused 46,293. The verifier individually restored the entries in 361 nine-category portfolios covering native accounts, treasury, Frontier Reserve, contribution pools, escrow, contracts, distributed allocations, outstanding settlement and fees. Production formats outside the tested scale and wire range require new qualification. [SMT-LIB integer arithmetic](https://smt-lib.org/theories-Ints.shtml)

## Reproduce

From the repository with Python 3.12 and Z3 or its shared library installed, run the commands below. The second solver requires the optional `cvc5==1.3.2` Python package. CI pins the Linux wheel by digest. The files in the receipt identify the exact executable specification and frozen inputs.

```sh
python -m unittest discover -s tests -p test_stellar_formal.py
python -m qualification.stellar_formal certify --output bounded-settlement.json
python -m qualification.stellar_formal verify evidence/stellar-genesis-formal/bounded-settlement.json
python -m qualification.stellar_formal verify --engine cvc5 bounded-settlement.json
```

The liveness statement is conditional on eventual delivery and both authorities returning. A distributed commit protocol's ability to wait under failures has been studied independently of this experiment. [Gray and Lamport, Consensus on Transaction Commit](https://www.microsoft.com/en-us/research/publication/consensus-on-transaction-commit/)

## Independent projection of a signed execution

The separately implemented domain campaign at `ae5d545bee21252937edf42cbe92ed00aa8cbf03` produced 132 events, including ten economic snapshots and five certified native transfers. A second reader projected its source issuance, destination acceptance, durable decision and source acknowledgement into distinct model steps. It reconstructed every account, dedicated vault and exclusive claim after each economic event. One beneficiary received 17 test units, one sponsor recovered 5, and the third vault retained 11 principal plus 2 reserved for a possible future fee. The five transfers credited 10 test units to the fee collector. Two SIGKILL restorations each returned its recorded authoritative journal prefix. [Independent conformance receipt](../evidence/stellar-genesis-formal/implementation-conformance.json) · [Signed public history and external pins](evidence/stellar-domain-escrow/)

The projection checks the native body hash chain against an independently selected terminal head, complete enrollment and trace commitments, source-to-destination grant references, recipient identity, native nonces and externally anchored transaction identity. The campaign's separate cold reader verifies the cryptographic signatures, native state replay and both public journal snapshots. The two readers address complementary claims. Shared codec commitments and the authenticity of the external pins are explicit trust dependencies.

```sh
python -m zipfile -e docs/evidence/stellar-domain-escrow/history.zip domain-evidence
python -m qualification.stellar_domain_conformance domain-evidence \
  --pins docs/evidence/stellar-domain-escrow \
  --plan qualification/stellar-domain-escrow-plan.json \
  --source ae5d545bee21252937edf42cbe92ed00aa8cbf03 \
  --output implementation-conformance.json
cmp implementation-conformance.json evidence/stellar-genesis-formal/implementation-conformance.json
```

# Spending a reserved lot while a domain is offline

[Français](STELLAR-DOMAIN-ESCROW-FR.md)

A remote domain committed two decisions during a simulated communications outage. After reconnection, five certified native blocks showed three deposits, one payment of 17 test units and one authorized return of 5. A third lot remained open with 11 units of principal and a 2-unit fee reserve after four modelled years without a decision. Native supply remained 260,000 at every recorded transition. This experiment ran on one Linux host with disposable keys and valueless accounts. [Signed history, trust pins and reader receipt](evidence/stellar-domain-escrow/)

## What can become final

Each operation fixes the source, destination, sponsor, beneficiary, asset amount, fee reserve, dedicated vault and protocol version before funding. The origin checks certified native funding, commits a grant to its SQLite journal, and signs it with both enrolled domain keys. The destination replays the bounded native certificate prefix, checks the origin's signatures and commits its acceptance. While disconnected it can durably select one exclusive disposition, USE or RETURN. A retry returns the original decision. A later, authenticated delivery allows the origin to acknowledge it.

| State | Where the principal belongs | Operation that advances it |
|---|---|---|
| Funded | Native vault, unassigned | Destination accepts the origin's grant and certified funding |
| Granted | Same vault, exclusively available to the remote domain | Destination commits USE or RETURN |
| Used locally | Same vault, owed to the named beneficiary | Both vault signers authorize payment and native validators certify it |
| Returned locally | Same vault, owed to the original sponsor | Both vault signers authorize refund and native validators certify it |
| Paid or refunded | Final recipient's native account | Vault is empty, its original nonce is spent |
| Destination unreachable | Current vault and disposition | Hold until authenticated evidence arrives |

The physical account view includes the native vault balances. The economic view splits each funded vault into one principal category and its closing fee reserve. Adding the two views together would double-count the deposit. Each decision covers a full lot. Separate lots can finish independently, as the three outcomes show.

| Lot | Native funding and fee | Durable destination decision | Certified outcome |
|---|---:|---|---|
| A, `sponsor-0` / `worker-0` | 19 deposited + 2 fee | USE 17 | Height 4 pays 17 to `worker-0` and 2 to the collector |
| B, `sponsor-0` / `worker-1` | 7 deposited + 2 fee | RETURN 5 | Height 5 returns 5 to `sponsor-0` and directs 2 to the collector |
| C, `sponsor-1` / `worker-2` | 13 deposited + 2 fee | Grant accepted, decision outstanding | 11 principal and 2 closing fee remain in `vault-c` |

Final nonvault accounts held 259,987. The collector gained 10, the two sponsors' net changes were −25 and −15, and `worker-0` gained 17. The public receipt records every account, both accounting views and all five transaction identifiers. [Cold replay](evidence/stellar-domain-escrow/cold-readback.json)

## Authority, migration and recovery

Each domain has a distinct two-family attestation identity. A separate native account backs each lot, with its ML-DSA-65 key held by the origin and its SLH-DSA-SHA2-128f key held by the destination. Both families are required for a native debit. The ordinary native ledger enforces proof of both signatures, account nonce, amount, fees and finality. Each domain's local signer enforces the grant, terminal decision and authorized recipient. Three of four disposable validator identities certified the native rounds under the existing protocol.

Three of four enrolled native governors signed a domain-specific activation transcript. This changed the application message format to recognize an explicit epoch commitment. The origin activated first. The destination refused an early version 2 grant, kept the older grants valid, then accepted the same version 2 packet after obtaining the approval. This exercises incremental application-version migration with outstanding funds. Native consensus rules and cryptographic algorithms stayed at their enrolled versions. [Prospective criteria](../qualification/stellar-domain-escrow-plan.json) · [Domain code](../qualification/stellar_domain_escrow.py)

The two domain services were separate OS processes with separate credential directories and synchronous SQLite transactions. After a committed USE and before sending its response, the destination received SIGKILL. The origin suffered the same failure after persisting the remote RETURN. Each resumed from its own existing database. The reader reconstructed the committed journal views from signed public evidence and checked both SQLite snapshots against them. A stale keyless copy failed against the independently retained current journal pin. Signing after simultaneous rollback of keys, journal and freshness evidence remains outside the qualified model. Co-location leaves the administrator and host in both domains' trust assumptions.

## Transport and measured costs

Actual serialized grant packets carried the signed grant and one to three certified native blocks. Terminal decision packets carried the signed decision body. A SQLite spool stored these bytes by hash and queued up to 64 delivery records. The application accepts duplicates, and the sender retains its durable grant or decision for retransmission. The experiment schedules retries explicitly. A production transport would need autonomous retry, authenticated peer sessions, admission quotas and independent operators.

| One local execution | Observed result |
|---|---:|
| Producer, including key generation and all disruptions | 4.660 s |
| Cold public replay, source checkout / installed wheel | 1.010 s / 1.893 s |
| Destination / origin SIGKILL to verified reopen | 316.33 ms / 371.46 ms |
| Spool close and reopen while isolated | 3.48 ms, 4 records and 2,759,928 logical bytes |
| Durable origin / destination journals | 192,512 B / 163,840 B |
| Complete grant packets A / B / C | 359,177 / 689,930 / 1,020,891 B |
| USE / RETURN response packets | 27,748 / 27,751 B |
| Terminal spool | 64 retries, 65,337,024 logical bytes, 2,097,152 B on disk with payload deduplication |
| Five canonical signed seals / portable ZIP | 1,653,777 B / 1,616,753 B |
| Single online SQLite writer, same three disposition records | 0.347 ms, 12,288 B, same USE / RETURN / held outcomes |

The centralized comparison implements unique decisions for the same three lots. One trusted online authority needs little storage or work for this workload. The distributed path also funds and verifies native vaults, checks signatures from multiple authorities, supports local authorization during isolation and replays the signed history. These runs have different responsibilities. Wall times are individual observations on a shared host. [Measurements and scope](evidence/stellar-domain-escrow/measurements.json)

Delivery time used `ceil(distance / 299792458) + jitter` in seconds, followed by the next available contact. A 384,400,000 m route took at least two whole simulation seconds and a 225,000,000,000 m route at least 751. The clocks differed by 36 hours. The scheduler deliberately lost two packets, delivered duplicates and reordered later packets ahead of earlier ones. A gate held delivery through second 7,200, and another outage let the destination commit both local decisions. The last outage added 126,144,000 simulated seconds. The 65th queued retry was refused. Distance, clocks, loss and link availability are emulated. The spool, native signatures, domain journals and process terminations are real. Link bandwidth, orbital geometry, actual travel time and extraterrestrial operations were outside this run.

BPv7 supplies a standard bundle and forwarding model. RFC 9713 updates its administrative-record registry. RFC 9758 updates IPN endpoint addressing. BPSec describes bundle integrity and confidentiality, with HMAC-SHA2 and AES-GCM in the default contexts. A future integration could carry the signed application packet as opaque content. Interoperability, key distribution and deployment on a BPv7 network require separate trials. The local spool uses its own encoding. [RFC 9171](https://www.rfc-editor.org/info/rfc9171/) · [RFC 9713](https://www.rfc-editor.org/info/rfc9713/) · [RFC 9758](https://www.rfc-editor.org/info/rfc9758/) · [RFC 9172](https://www.rfc-editor.org/info/rfc9172/) · [RFC 9173](https://www.rfc-editor.org/info/rfc9173/)

## Adverse evidence and scope

The reader reproduces all 18 recorded refusals, including unauthorized origin, substituted funding, missing governance quorum, premature activation, conflicting decisions, a stale journal, unilateral native signatures, a redirected recipient, a full spool and time-only refunds. Each native closure was submitted again while its signature was still valid and the native account nonce had already advanced. Additional public checks remove each signature family from both native debits and substitute a genuine deposit funding another lot. A second implementation checked all 132 observed events, 10 economic transitions and five native transaction commitments. Signatures and native finality authenticate monetary outcomes. The independently pinned trace preserves the producer's timing and signal observations. [Independent conformance and bounded model](STELLAR-SETTLEMENT-MODEL.md)

The existing single-caller Prague escrow admits a withdrawal to the caller's chosen recipient. Existing native Jobs can refund eligible expired work. An already used remote right can remain unknown at the origin. This experiment preserves that right with existing native transfers and an exclusive joint vault. A global online writer is suitable when all writers can reach that service. The two-domain design covers one origin, one destination and fixed prefunded lots. Hierarchical delegation, multi-hop netting, fractional lots, independent remote custody, domain succession/retirement, malicious co-signers and recovery from total loss of the destination remain open. Total loss retains the obligation indefinitely. No financial activation or physical work payment occurred. [Native escrow contract](../qualification/prague/NativeCommerce.sol) · [Native Jobs](../sovereign_compute/native_jobs.py)

## Reproduce

Use Python 3.12+, the project’s pinned Compute dependency `wasmtime==51.0.0`, libsodium and an OpenSSL 3.5+ shared library providing both PQ families. These POSIX commands use the Linux library path observed here. Substitute the verified path for your host. Select the receipt and pins from the reviewed repository revision independently of the archive. The prospective criteria were committed at `bdc9641bc3a317ec79b7c5103510e2c1c2e12623` before implementation. The archived producer was `ae5d545bee21252937edf42cbe92ed00aa8cbf03`. The cold reader and portable fixture were verified at `08421712b180d1145dc7183f2c7c3c320acd67ad`.

```sh
python -m pip install -r sovereign_compute/requirements.txt
evidence=docs/evidence/stellar-domain-escrow
(cd "$evidence" && sha256sum -c manifest.sha256)
trial=$(mktemp -d)
python -m zipfile -e "$evidence/history.zip" "$trial/public"
crypto=/lib/x86_64-linux-gnu/libcrypto.so.3
python -m qualification.stellar_domain_campaign verify "$trial/public" \
  --source ae5d545bee21252937edf42cbe92ed00aa8cbf03 \
  --head "$evidence/head.json" --authority-pin "$evidence/authority-pin.json" \
  --trace-pin "$evidence/trace-pin.json" --libcrypto "$crypto"
CRYPTOGENESIS_LIBCRYPTO="$crypto" python -m unittest tests.test_stellar_domain_escrow
```

To run a new local ceremony from a committed checkout, use the following. It generates new disposable keys and a different head. Preserve its three independently selected pins before any later recovery. The installed wheel can perform cold verification without a Git checkout.

```sh
python -m qualification.stellar_domain_campaign certify "$trial/new" --libcrypto "$crypto"
```

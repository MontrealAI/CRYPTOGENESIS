# SOVEREIGN extension wire format v1

Each integration sends an explicitly enrolled, passive evidence record. The chain processes its existing transaction and consensus messages independently.

## Registry

Use schema `cryptogenesis.extension-registry.v1` with `chain_id`, integer `version` and `extensions`. Each principal maps to `capabilities` and a native `policy` with separate keys. The operator obtains the expected registry pin independently. Compute it with `cryptogenesis.extensions.registry_pin`, using the canonical dual digest. There is no inherited signing authority and no automatic registry discovery.

| Principal | Evidence capability |
| --- | --- |
| `autogenesis` | `research-evidence` |
| `proof-of-contribution` | `contribution-review` |
| `agi-jobs` | `job-docket` |
| `living-capability-graph` | `capability-receipt` |
| `frontier` | `opportunity-brief` |
| `agi-fleet` | `fleet-execution-receipt` |
| `successor` | `successor-qualification` |
| `alpha-genesis-flywheel` | `retained-capability-evidence` |
| Separately enrolled future principals | `application-evidence` |

Registry revision 2 introduces the named Fleet, SUCCESSOR and Flywheel scopes. It preserves the version-one evidence wire format and its signing domain. A registry change requires a new independently pinned digest. Individual applications can change their artifact schemas without changing the core chain.

## Evidence record

Use `body` and `signatures`. Set the body schema to `cryptogenesis.extension-evidence.v1`. Provide `chain_id`, `height`, `tip`, `registry`, `principal`, `capability`, positive monotonic `sequence`, `issued_at` and `expires_at` in Unix seconds. Provide `artifact` with lower-case `sha256`, exact byte `size` and one of `application/json`, `application/pdf`, `application/zip` or `text/plain`. The maximum accepted artifact size is 64 MiB. The allowed lifetime is at most one day.

Sign the exact domain-separated encoding returned by `cryptogenesis.extensions.message(body)` with every required signature family. The native JSON profile sorts object keys, uses ASCII strings and preserves whole integers. It is intentionally bounded and is separate from RFC 8785. The operator hands in the exact passive artifact as a regular local file. The verifier checks every byte. The receipt binds a dual commitment to the body and identifies the principal and capability. An exact repeated statement is idempotent while fresh. Conflicting statements at the same sequence and sequence rollback are refused.

The wire carries no transaction, wallet key, authority grant, code package or settlement instructions. A future transport can replicate these signed records without changing their acceptance checks. Security governance and custody policies still use their own canonical native formats.

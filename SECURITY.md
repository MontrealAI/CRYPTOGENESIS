# Security scope and reporting

CRYPTOGENESIS v0.1.0 is an experimental reference implementation for local
research with generated test keys and balances. It has not received an
independent security audit. Do not use it to custody real assets or expose its
reference HTTP services to an untrusted network.

## Intended properties

The implementation aims to enforce explicit signature-family thresholds,
domain-separated authorization, authenticated migration, governed retirement,
verifiable block certificates, deterministic state transitions, and durable
prevention of conflicting votes at the same height. Tests and the failure
laboratory examine these properties under declared assumptions; they are not
a proof against every attack.

## Security boundaries

- **Cryptography:** Ed25519, ML-DSA-65, and SLH-DSA-SHA2-128f use the installed
  OpenSSL default provider. The selected executable and host are trusted.
  Standardized primitives do not certify the overall protocol or implementation.
- **Remaining assumptions:** tolerance of a modeled family compromise depends
  on the unbroken families and correct implementations. Diversity does not
  eliminate shared dependency, random-number, side-channel, host, or custody
  failures.
- **Authorization:** counted signatures belong to distinct active families.
  Replacement requires old-policy authorization and possession of new keys.
  Retirement does not reduce thresholds. A new key in a globally broken family
  does not repair that family.
- **Consensus:** the coordinated 3-of-4 quorum assumes at most one Byzantine
  validator, correct verification, and preserved durable vote state. It lacks
  complete view-change and liveness guarantees under competing proposals. The
  single-host demo has no independent custody or operator fault domains.
- **Storage:** genesis and history are checked on replay. Preserve vote records
  across restart and backup. Rollback or destruction of voting locks can defeat
  the assumed prevention of equivocation.
- **Keys and transport:** wallets are unencrypted local test files. Private-key
  bytes also exist in memory and restricted temporary files during signing.
  No HSM integration or reliable memory zeroization is provided. The reference
  transport is loopback-only, without production TLS.
- **Research:** imported proposal text is data. Evaluations check supplied
  evidence for consistency; they do not attest that a benchmark actually ran.
  A positive result never authorizes an upgrade or gives access to ledger keys.
- **Simulation:** forgery oracles are isolated research fixtures. They must not
  become selectable modes of normal nodes, exported-history verification, or
  ordinary wallets.

## Historical signatures and independent checkpoints

Successive breakthroughs can cumulatively invalidate old signatures. If enough
formerly accepted families become forgeable, an attacker can fabricate an
alternative historical chain for a verifier starting from genesis alone.
Retirement does not retroactively strengthen those old certificates.

Continuing honest nodes depend on intact local heads and vote locks. New or
recovering nodes require an independently trusted recent checkpoint. The
archive verifier can check `--expected-chain-id` and `--expected-tip`, where the
latter pins the terminal commitment of the archive. Taking these values from
the same untrusted archive supplies no independent assurance. This release
does not solve decentralized checkpoint distribution or guarantee resilience
against arbitrary superintelligence.

## Reporting a suspected vulnerability

If GitHub private vulnerability reporting is available for the repository, use
that channel. Otherwise, contact the owner through an available private channel
before posting exploit details publicly. Do not include private keys, control
tokens, passwords, personal information, or live asset details.

Include the affected commit, operating system, Python and OpenSSL versions,
minimal reproduction, expected and observed behavior, and whether the issue
affects the ordinary verifier or only an isolated experiment. Use freshly
generated test keys. Preserve adverse evidence, and test only systems you
control or have permission to examine.

## Contributing security fixes

Add a regression case, explain the threat-model consequence, and keep failures
reproducible. Do not weaken a policy, remove a negative control, or silently
skip real cryptographic tests to make checks pass. Protocol changes need review
of migration, replay protection, governance, and compatibility.

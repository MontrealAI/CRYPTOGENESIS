# Security scope and reporting

## TEST-Y · public verification only / vérification publique seulement

The [TEST-Y checkpoint](docs/test-y/README.md) contains public keys and signed records. Compare the Genesis and witness digests with the [independent reference](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-8194268693) before trusting a copy. A verified prefix cannot prove freshness or exclude another signer. No public faucet, wallet login, RPC, enrollment or recovery service is authorized. Keep private records, passphrases and signer stores out of uploads, issues and verifier inputs. Reconcile uncertain responses against the original signed envelope without resubmission.

Le [point de contrôle TEST-Y](docs/test-y/README.md) contient des clés publiques et des données signées. Vérifiez les empreintes de la Genèse et des attestations auprès d’une source indépendante. La relecture ne confirme ni l’état actuel ni l’exclusivité de la signature. Aucun service public de distribution, d’inscription, de paiement ou de récupération n’est autorisé. Ne communiquez aucune clé privée ou sauvegarde. Si la réponse manque, cherchez le reçu d’origine sans renvoyer la transaction.

## GENESIS ∞ v1.0.0

[The immutable release](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-v1.0.0) supports native SOV. Public payments remain closed pending constitutional adoption, production commissioning and financial Genesis. [Check the network record](https://montrealai.github.io/CRYPTOGENESIS/ecosystem/status.html#genesis) and [verify your download](docs/GENESIS-PARTICIPATION-EN.md#verify). Keep recovery words, passphrases and private keys in the verified local wallet. Never include them in an issue, a relay request or a support message.

[La version immuable](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-v1.0.0) prend en charge le SOV natif. Les paiements publics restent fermés en attendant l’adoption de la Constitution, la mise en service du réseau de production et la Genèse financière. [Consultez l’état du réseau](https://montrealai.github.io/CRYPTOGENESIS/ecosystem/etat.html#genesis) et [vérifiez votre téléchargement](docs/GENESIS-PARTICIPATION-FR.md#verify). Gardez vos mots de récupération, phrases secrètes et clés privées dans le portefeuille local vérifié. Ne les transmettez jamais au relais ni dans une demande d’aide ou un signalement.

## Historical TEST releases

The earlier testnet releases use valueless units. The signed package manifest, pinned source and build inventory identify the components a verifier must check. The release includes the native wallet, funded Jobs and optional execution, witness and protocol-transition profiles. The native profile supports authenticated peer transport and enrolled custody adapters. Each operator is responsible for its own provider, recovery records and custody configuration. [Native custody](docs/SOVEREIGN-CUSTODY.md) · [PKCS #11 qualification](docs/PKCS11-CUSTODY.md) · [Transport renewal](docs/EMERGENCE-TRANSPORT-RENEWAL.md)

Four- and seven-validator test campaigns exercise the documented fault assumptions. The optional rotating-proposer direct-quorum profile can stall when its scheduled proposer is unavailable. Protocol and economic reviewers, operating witnesses, physical custody validation and owner authorization are separate obligations for any valuable deployment. [Consensus evidence](docs/EVOLUTION-CONSENSUS.md) · [Protocol transition and recovery](docs/NATIVE-PROTOCOL-CONTINUITY.md) · [Release decisions](docs/PUBLIC-TESTNET-MATRIX.md)

## Original loopback research profile

CRYPTOGENESIS v0.1.0 is an experimental reference implementation for local
research with generated test keys and balances. It has not received an
independent security audit. Do not use it to custody real assets or expose its
reference HTTP services to an untrusted network.

### Intended properties

The implementation aims to enforce explicit signature-family thresholds,
domain-separated authorization, authenticated migration, governed retirement,
verifiable block certificates, deterministic state transitions, and durable
prevention of conflicting votes at the same height. Tests and the failure
laboratory examine these properties under declared assumptions; they are not
a proof against every attack.

### Security boundaries of the original profile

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

# Security model, custody and incident decisions

<a id="threat-model"></a>

## Identify what the quorum protects

A validator certificate authenticates a block under the policies active at its parent. In a fixed 3-of-4 set, two quorums share at least two seats. In a fixed 5-of-7 set, they share at least three. With at most one or two Byzantine seats respectively, at least one shared seat is honest. The signer still needs the correct implementation, authenticated parent and a durable journal preserving its votes and locks across restarts. Count the compromised seats across the relevant rounds. A missing scheduled proposer can stall the optional direct-quorum profile. An observer should record the last certified height and head, the proposal round, signer set and comparison with an independently authenticated peer. [Consensus assumptions](../EVOLUTION-CONSENSUS.md) · [Protocol continuity](../NATIVE-PROTOCOL-CONTINUITY.md)

The witness group signs a separate checkpoint policy. Record its threshold, members, chain, time, height and head. Three witness signatures, seven validator registrations and ten role processes have different meanings. A valid historical certificate needs an independently obtained pin and the appropriate time for the freshness decision being made. Obtain a current independent commitment before a fresh restoration. [Witness and archive verification](WITNESS-AND-ARCHIVE-GUIDE-EN.md#history) · [Protected checkpoint recovery](../SOVEREIGN-PIN-FLOOR.md)

<a id="security-domains"></a>

## Trace shared authority before counting independent sites

| What can fail together | Evidence for the operator and reviewer |
|---|---|
| Administration or hosting | Record the organization and accountable humans for each validator, witness, registry and archive. Trace cloud tenant, privileged identity provider, automation, power, network and recovery administrator. Two regions under one account can share the same administrator. |
| Signing and recovery | Identify custody policy, device or software instance, provider, entropy, firmware, backup custodian and who can authorize restoration. Native validator governance and voting use distinct transcripts under the incumbent validator key policy. Document any custody shared across these duties. [Custody boundary](../SOVEREIGN-CUSTODY.md) |
| Transport and clocks | Record separately the CA, leaf identity, enrollment topology, renewal journal and current approved head. Dual-PQ ledger signatures do not establish the transport profile. A shared CA or time service can interrupt otherwise distinct sites. [Transport renewal and limits](../EMERGENCE-TRANSPORT-RENEWAL.md) |
| Publication and recovery media | A manifest, archive and terminal pin supplied by one account can all be substituted together. Authenticate release and source, obtain the pin from its authorized custodian separately, then compare a fresh observer’s replay. Identify who can modify the encrypted backup and the independently retained floor. [Release verification](VALIDATOR-OPERATOR-GUIDE-EN.md#release) · [Recovery](DISASTER-RECOVERY-EN.md#recovery) |

<a id="incident-evidence"></a>

## Act on observed symptoms

| Symptom | Immediate action and public evidence | Condition for resumption |
|---|---|---|
| Two signed heads at the same height, or a reopened signer behind its recorded vote | Pause the affected signer, preserve its original journal read-only and retain both public certificates, roster, candidate source and parent. Put a return-to-service decision under two-person control. | The verifier identifies the authenticated chain and last permitted vote. The custody authority and an independent reviewer accept a recovery which preserves the signing locks. |
| Fresh observer detects a lower checkpoint, wrong policy or missing witness | Preserve both public checkpoint envelopes, expected pins, time source, configured threshold and last retained head. Keep the accepted pointer. | The enrolled witnesses supply sufficient fresh evidence and the archive replays to the separately approved head. |
| Peer certificate renewal leaves the process running but disconnected | Record certificate fingerprints, validity, CA, topology digest, approved renewal phase and handshake result. Compare another enrolled peer’s view. | The authorized renewal head matches, authenticated connectivity returns, and the observer sees a certified successor or the agreed healthy idle head. |
| Installed provider rejects a required signature, or source/manifest differs | Quarantine the affected build or signing role. Retain public diagnostic output, package digest, provider version and timestamp. | A reviewed build matches the independently authenticated artifact. Both suites pass for this policy and replay reaches the independently held pin. |

The incident lead can suspend local intake and preserve evidence. A second named custodian reviews a recovery or retirement and an independent observer verifies the result; governance, membership changes and any financial activation still require their respective authorities. For a suspected vulnerability, use GitHub private vulnerability reporting when available, otherwise contact the owner through an available private channel. Supply the affected commit, platform, versions and redacted expected/observed behavior from an authorized environment. Keep private keys, credentials, client information and live financial records in the organization’s protected evidence store. [Repository disclosure procedure](../../SECURITY.md) · [Commissioning authority](PRODUCTION-COMMISSIONING-EN.md#financial)

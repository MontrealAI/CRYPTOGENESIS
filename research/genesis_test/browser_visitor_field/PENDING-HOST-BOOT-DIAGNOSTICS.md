# Private host-side boot diagnostics

The host broker stores bounded write-once mode-0600 phase receipts in the existing private host claim directory, named cloudshell-bootdiag-RUN-SEAT-SEQUENCE.json. No additional resource, network path, secret, payload access or authorization is introduced.

Typical successful trace: claim-persisted, eic-enter, eic-pass, fixed-command-built, ssh-enter, fixed root wrapper markers, ssh-pass, ssh-receipt-pass. EIC validation/command failure classes, host process-launch failures, SSH status and recognized static sanitized categories distinguish what happened without persisting command arguments, quotes, source addresses, AWS output, remote stderr, archive, proofs or credentials. Stderr classification inspects only the first 4096 bytes in memory, uses fixed labels, and is advisory. Fixed remote markers only aid diagnosis. They are not assertions of security, cannot authorize activation and cannot replace the two existing exact accepted stdout installer receipts. No log writer can prevent independent STOP.

If a prior run has a successful EIC event but no observed OpenTunnel, do not infer an installer defect. Compare this diagnostic sequence with independently observed time and provider/closeout evidence. The existing authenticated localhost tunnel route is a separate candidate, not an automatic fallback. This patch does not alter transport, authentication, host-key checks, remote installer authority, existing one-use boot claims or rollback policy.

Synthetic tests validate local OpenSSH configuration rendering without opening a tunnel, exact command shape, EIC/SSH refusals, local broker socket/pipe operation, category-only logs and no duplicate attempt. Actual AWS OpenTunnel and privileged guest installer operations were not tested here.

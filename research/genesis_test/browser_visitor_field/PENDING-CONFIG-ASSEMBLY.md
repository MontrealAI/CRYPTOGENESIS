# Pending-only offline configuration assembly

Requires stdlib Python, no AWS, network, custody, original volumes, or writes to /run. The synthetic fixture is the complete input-shape example. It has no operational evidence. The sole operator independently binds the real input bytes and authority before using this helper; current provider and stock native checks still run at their existing entrypoints.

    python3 -ISB pending_config_assembly.py preview --input /PRIVATE/input.json --input-sha INPUT_RAW_PIN

Preview only prints the canonical provider plan SHA, with no files. The external authority must already bind this exact plan and its time window. The verified raw decision digest represents the external approval record, not a digest of its URL. Never construct authority merely because preview passed.

    python3 -ISB pending_config_assembly.py assemble --input /PRIVATE/input.json --input-sha INPUT_RAW_PIN --authority /PRIVATE/authority.json --authority-sha AUTHORITY_RAW_PIN

Use owned 0600 inputs; output must be nonexistent under an owned 0700 parent. Verify SHA256SUMS before accepting generated private bytes. Only stdout is the raw operator.json SHA. Preview and assembly do not run the next, separate signed-stock trusted_sole_operator.py preflight.

Input objects: scope (run, native H2 parent, pending ID, exact time and coverage, native round envelope budget); authenticated raw AWS identity/instances/volumes/endpoint/Free Plan/egress/baseline ingress and full stop/cleanup schedules; four externally verified seat mappings, pinned host fingerprints, stock binding/journal/historical approval metadata and original baseline; exact network identifiers; private output, unchanged installed kit and separately measured sources/package/inventory/paths; host CLI/public-key hashes and same-UID broker identity. Host keys are public Ed25519, never private key material. Guest frame size is derived identically to #324. Selected root/image come from the authenticated readback, not an implicit fallback. Inputs and all assembly outputs remain private.

Output: plan, AWS provider config, C$0 envelope, boot baseline/selection, byte-exact external authority, known_hosts, host broker scope, operator bundle, four #326 seat installer manifests, and checksums. This performs no provider or native proof verification; consumers still measure exact file bytes/dynamic proofs and independently read back actual AWS.

The fixed #325 broker offers no privileged provisioning shell. Before the separate existing authorized #326 bootstrap, compare the previous fixed transfer entrypoint digest, current strict EICE fingerprint, root-vs-original-state map, fixed target and code-only deposited inventory against these configs. If that historically verified route cannot deposit these exact files on boot root and invoke the installer preflight without accepting arbitrary commands or modifying access, hold rather than adding a remote channel. This helper never invents a new provisioning route.

Run the pseudodata-only tests with PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v test_pending_config_assembly.

For an existing AWS attachment with no durable Linux enumeration, use explicit `guest_node: null`. The boot preflight resolves exactly one whole-state and one different root EBS serial from live Linux device metadata, checks actual kernel block numbers and the running root mount, and repeats this before writing the resolved path in the inert root bootstrap. A supplied non-null `/dev/nvmeNnM` must match that same discovery; no default/sort-order inference.

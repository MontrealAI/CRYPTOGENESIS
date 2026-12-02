# AUTOGENESIS Ω · Verification architecture experiment

## Dotty workstation handoff

Use the two separately pinned TITAN RTX llama.cpp workers from the prior campaign. Match the model build, GGUF hash, context, quantization and inference settings. This study alternates architecture assignments across the two cards. It verifies that each declared loopback listener is a different process and owns a different TITAN RTX device before and after the run.

```sh
python3 -m qualification.autogenesis_rsi.verification_architecture preflight \
  --output /tmp/autogenesis-verification-architecture-preflight.json

ss -ltnp | rg '127\.0\.0\.1:(39180|39181)[[:space:]]'
python3 -m qualification.autogenesis_rsi.verification_architecture run \
  --pids FIRST_SERVER_PID SECOND_SERVER_PID \
  --ports 39180 39181 --rounds 12 \
  --key-file /absolute/path/to/existing/loopback.key \
  --output /tmp/autogenesis-verification-architecture-dual-titan
```

Use the listener PIDs in port order. Omit the key file argument only if the existing workers require no local authentication. Check both workers and leave their existing private configuration in place. The runner sends paired local requests with no per-response token cap and a stalled-request deadline. Return the result, selected typed programs, per-pair usage, all failed attempts and the commit and model build identifiers. Keep credentials and workstation identifiers local.

## Prospective comparison

The prior TITAN arithmetic transfer remains a null result. This experiment asks the model to construct verification programs under incomplete evidence. One arm constructs an adaptive observation tree and revises it after development counterexamples. The other composes symbolic support and refutation certificates under the same five-observation budget. Both are typed data. Their evaluator uses separate fixed cohorts and compares their verified coverage and probing costs with exhaustive contingent search.

The two defensive problems are verifying source restoration with incomplete authenticated evidence and distinguishing eligible reviewer corroboration from multiple nodes under a shared administrator. The cases are controlled synthetic worlds. The outcomes test these rules within the declared workload. Deployment and independent operator qualification are separate.

The CPU preflight checked all 256 complete-information cases and separately measured abstention under limited evidence. The new GPU run is pending access to the connected workstation.

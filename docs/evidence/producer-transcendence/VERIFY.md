# Keyless verification of the signed producer comparison

The two producer arms make separate valueless histories with newly generated dual-PQ signer keys. Verify them from a separate process using the stock `598302b4f7b965f8a4efb46e7ffeb2928da7e932` native code. Make the frozen criterion and Geth artifacts at `710ff5ea71ebc87a085f023d7dc6755618514c09` available for reference imports. Use copies of the public history files and no signer material. Organizational independence is outside this local verification scope.

For each arm, retain the SHA-256 commitments of the opening, binding, approved plan and terminal in separate evidence. Use the prior verified release and R20 genesis to test fresh chain/key separation and independently recompute the complete economic projection. The verifier compares the whole result per operation, including call order, gas, fee split, nonces, event order, refusal outputs, deadlines, ownership, balances and liabilities. Chain-specific identifiers and certified clock origins are normalized.

```sh
PYTHONPATH="$STOCK_SOURCE:$FROZEN_REFERENCE" python "$TOOLS/producer_replay.py" \
  --history "$PUBLIC" --prior-genesis "$R20_GENESIS" --prior-report "$R20_KEYLESS_REPORT" \
  --opening "$PUBLIC/opening.json" --opening-sha256 "$OPENING_PIN" \
  --binding "$PUBLIC/binding.json" --binding-sha256 "$BINDING_PIN" \
  --terminal "$PUBLIC/terminal.json" --terminal-sha256 "$TERMINAL_PIN" \
  --approved-plan-sha256 "$PLAN_PIN" \
  --release-input "$FROZEN_BUILD/standard-input.json" --release-output "$FROZEN_BUILD/standard-output.json" \
  --output "$OUTPUT/stock-replay.json"
```

The optional release bytecode verification requires the unadapted, reproducible standard compiler input and output. Follow the pinned benchmark build instructions. The R20 adapted-build archive contains different files. The checker reconstructs every library creation from actual certified input bytes and links the released Manager runtime against the resulting addresses. It compares the frozen constructor arguments and verifies both signatures on the local isolated constructor approval against the genesis reviewer policy. Add `--restore-observer` with a new path to include an incomplete-prefix interruption test, empty-store restoration and authenticated reopen in the stock verifier.

```sh
PYTHONPATH="$STOCK_SOURCE:$FROZEN_REFERENCE" python "$TOOLS/compare_verified_arms.py" \
  --baseline "$BASE_PUBLIC" --baseline-producer-sha256 "$BASE_PRODUCER_PIN" \
  --baseline-replay "$BASE_REPLAY" --baseline-replay-sha256 "$BASE_REPLAY_PIN" \
  --candidate "$NEW_PUBLIC" --candidate-producer-sha256 "$NEW_PRODUCER_PIN" \
  --candidate-replay "$NEW_REPLAY" --candidate-replay-sha256 "$NEW_REPLAY_PIN" \
  --output "$OUTPUT/verified-pair.json"
```

The expected normalized economic SHA-256 is `8793bcf9018ec7c3905b60e67de9ae2db624e0d636b1f8fde8bba057101b9eb9`. Producer timing comparisons are local observations. The stock verifier checks signed native history. The original Geth measurement has different consensus and persistence assumptions.

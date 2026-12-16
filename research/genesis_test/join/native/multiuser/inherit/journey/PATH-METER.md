# Conditional execution at the fuel boundary

The [candidate](path_meter.py) builds only in a temporary qualification directory. The hosted viewing room remains on its original narrow profile. The test uses the [19-block signed input](../evidence/registry19.tar.xz), a native Wasmtime 51.0.0 oracle, Chromium and WebKit. Use the same environment as [differential.py](differential.py), with CHROMIUM and PLAYWRIGHT_BROWSERS_PATH set to the installed engines.

~~~sh
tar -xOf ../evidence/registry19.tar.xz trial.json > "$D/registry.json"
python path_meter.py "$D/registry.json" "$D/result.json"
~~~

A loop without any branch back to it executes once. The grammar rejects jumps at every nesting level. For each legal block the decoder validates both arms. At loop entry the selected path must have enough fuel remaining after the entry charge and already executed prefix. A loop in the other arm cannot consume fuel. For example, the selected loop in `200250047e037e42070b0520030b` with argument zero must revert at budgets 2 and 3. A check of total path cost at return alone can commit an invalid result. The matrix includes active and inactive traps, both outcomes, nested blocks and fuel values on either side of the transition.

[Result](evidence/path-meter.json) covers 274 cases per engine. Comparison includes native refusal class and message or committed/reverted execution, fuel, fee, events, result, projected state and intent. The full replay also compares history, state, receipt and tip digests. The separate valid early exit `027e20020c000b` commits with result 8 and 3 units in Wasmtime and causes browser abstention. General control flow, links, arbitrary memory and general Wasmtime parity stay open. Never treat an unsupported instruction as a native rejection or deploy this decoder by replacing the live worker.

# Check a TEST outage record / Vérifier un essai de panne TEST

Use an offline copy of the public proof objects and independent operator observations. The checker opens no listener, starts no signer, controls no power and never issues a field approval. **Every result keeps `field_verified=false`, writes off and the current balance unknown.**

Le programme vérifie les certificats, les reçus et la cohérence des observations. Il ne prouve ni la coupure physique, ni l’indépendance des exploitants, ni l’utilisation réelle des appareils. Gardez les clés, journaux, copies de portefeuille et adresses privées hors du dossier. Les TEST n’ont aucune valeur.

## Run on the checked Debian reader

Use the [mirror2 lab prerequisites](../../../archive_trial/README.md) and a reviewed checkout. Run here under Python 3.12.16. The first command includes a replay of the [11-block integrated history](../../../integrated/START-HERE.md), followed by rejection of a damaged object in a disposable copy. The other tests use invented observations. No field data is bundled.

~~~sh
TEST_MIRROR2_APP="$APP" python -B -m unittest -v test_trial
python -I -B inspect_trial.py "$APP" "$STORE" "$PINS_SHA256" "$TARGET_SHA256"
python -I -B inspect_trial.py "$APP" "$STORE" "$PINS_SHA256" "$TARGET_SHA256" \
  --trial "$OBSERVATIONS" "$OBSERVATIONS_SHA256"
~~~

STORE is the same public object layout as [audit.py --export](../audit.py), with pins.json, target.json and the CID files. The checker accepts up to 10,000 blocks per input as a local memory bound. Supply the exact independently authenticated SHA-256 digests of the pins, final target and redacted record. A hash supplied alongside an untrusted download cannot authenticate it.

The native reader checks the TEST identity, pre-block authority, rounds, certificates, witnesses, state transitions and settlement. Both replay modes reject repeat transaction IDs anywhere through the pinned target. Checkpoints are historical and never authorize spending. The original 11 blocks used two of three approved witnesses, exactly the required two. **Zero observed witness margin** means no alternate witness signature appears in that history. A positive margin alone does not establish failover.

## Record one approved trial

Keep the original signed operator records, power evidence and independent device observations with their custodians. Use the exact JSON shape in [the synthetic example](test_trial.py) under Observations.setUp. Replace every value with the corresponding observation. Supply the full native target object. Use synchronized Unix milliseconds for all times. Checkpoint issue times have one-second resolution. Leave enough separation to establish strict order and retain clock uncertainty separately. Do not round an ambiguous result into a pass.

1. Record `schema` as `host-loss-1`. List every participating host, including nonvoting infrastructure. Use distinct opaque host, operator, network and power aliases. Assign each active seat and witness exactly once. This specific trial uses one stable roster and one independent failure domain per host. Schedule changes outside its measured interval. Both thresholds must survive each single loss.
2. In `original`, record the first participant’s verified transfer after funding, using the native height, transaction ID and receipt CID. During each approved power interruption use a new browser profile, with a unique `session` digest of a random trial label. Never record a browser token. Record cellular iPhone Safari and external desktop across the rotation. Identify the surviving discovery, gateway, admission and mirror hosts used by each visitor.
3. For each outage, `before` is the last certified height before power loss. Read the original receipt and submit a new transfer. Record its height as the last checkpoint before power returns. Keep the host off through verification. Check the restored node reaches the same chunk. Record a subsequent block demonstrating its validator and witness participation where assigned. Record restoration of other roles independently.
4. For `below_quorum`, record unavailable hosts, the last certified height, a pending transfer ID, disabled writes, no spendable balance and a successful old receipt lookup against the unchanged chunk. Restore lawful quorum. This trial expects the pending ID in the first recovered block and the same ID on retry. Preserve the final target after retries.

An exit of zero with `observations=consistent_only` means the supplied events agree with the pinned historical proofs under this trial design. Millisecond durations come from the observer log. The discovery interval includes the delay between power loss and joining. A replay without a log reports `observations=absent`. Neither proves uncached discovery, operator identity, physical independence, accurate clocks, rejected requests or external availability. Review those records separately through [#184](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184) and publish only approved redacted results in [#188](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188).

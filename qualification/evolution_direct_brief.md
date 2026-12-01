# Direct frontier comparison

A single independent model receives this brief before reading the constructor or evaluator, any case labels, controls, outcomes or benchmark code. It may use ordinary Python and privately invented training examples. Record its implementation and digest before revealing any held-out inputs. The comparison covers runtime for valid, separately pinned inputs. Authoring, human time and model inference costs require separate measurement.

## Passive evidence decisions

Build a self-contained Python CLI accepting `--input PATH --expected-sha256 HEX`. Read one UTF-8 JSON object with keys `schema`, `mission`, `positive`, `negative`, and `queries`. The schema is `cryptogenesis.evidence-binding-task.v1`. Each row is a JSON map of field names to boolean, integer or string values. Missing fails every predicate referring to the field. Integer and boolean values are distinct. Additional query keys have no effect. Bounds are 1–32 training keys across the examples, 1–128 positives, up to 128 negatives and up to 128 queries, 32 fields per row, 80 UTF-8 bytes per field name and 512 per string. The grading set follows the stated format. Verify the supplied full SHA-256 of the raw input.

Consider every conjunction of zero or more positive predicates over the training keys. The grammar permits field presence, typed equality to a training literal, and typed equality of a pair of different fields. Admissible hypotheses accept every positive example and reject every negative. Emit exactly `{"decisions":[...]}` in query order. Use `consistent` if all admissible hypotheses accept a query, `inconsistent` if all reject, and `undetermined` if they disagree or no admissible hypothesis exists.

## Choosing two new observations

Build a separate self-contained Python CLI accepting `--input PATH --expected-sha256 HEX --budget {1,2}`. The input object contains a `task` in the format above whose queries are empty and a `probes` array of up to 12 distinct unlabeled candidate records. To improve the quality of the passive decisions on fresh confirmations under the same scope, return only `{"probe":i}` with the 0-based index of a probe or null to stop. An external reviewer supplies the true label of the selected record, augments the training examples, removes it, and allows one further request when the budget permits. The selector has no access to the confirmation queries, their answers, other tools or source-specific labels. A decisive wrong answer, abstention and a correct decisive answer are counted independently. All arms have equal bounds, inputs, oracle response and maximum number of calls.

Supply both scripts and note your model, any attempts or independent tests and known/unmetered costs. No external libraries or production access are needed.

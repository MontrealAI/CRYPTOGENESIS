# Thirty-two local peer first-proposer-loss: bounded component transport

Research-only disposable R3.18 TEST; no independent operators, operational custody, live activation, production protocol admission or financial effects. No change to frozen constitutional inputs or any prior origin.

A distinct native 48-block directly certified prefix enrolled 35 disposable identities with 32 synthetic operator labels, handing the active committee from four to seven to 32. All 32 actual local processes fetched and authenticated the prefix and opened native Stores (250,993 ms total). Ten processes, including round-zero proposer v25, stopped before voting. The exact 22 remaining validators signed a timeout quorum, selected v26 in round one and certified the original 20-atom native payment (fee 9) at height 49. All 22 actual native Store states/tips agree; the ten stopped Stores remained at height 48. No direct controller settlement; all 22 durable seals were locally formed from the native quorum. The controller verified all 22 and replayed the selected native block.

## Why this matters
The actual signed round-one seal measures 2,455,621 bytes in ordinary deterministic JSON. The unmodified v1 codec refuses it: encoded JSON exceeds protocol byte limit. The research framed transport retains all original signed fields, distributes the same semantic seal across eight individually native-codec-bounded components and an exact content manifest (2,456,491 bytes total; largest component 627,672 bytes). SHA-256 detects transport corruption; native round, roster, timeout, quorum, signature and native state checks remain mandatory. Durably persist all components, manifest and source marker before native Store commit. This is a distinct experimental carrier, not an oversized native v1 message, not a change to the 2 MiB bound or to the signature/quorum rules.

The actual 22 peer packet snapshots remained single-batch (maximum 1,865,683 bytes); the separate multi-batch packet exercise used synthetic records and is not genuine multi-batch consensus qualification. All 22 actual H49 seals were **local-quorum**, not peer-sync. A later, separate signer-free loopback HTTP transfer of the retained genuine H49 composite reproduced the exact semantic seal, native tip and state, and refused 16 altered/truncated parts and one correctly rehashed false timeout quorum. It proves a genuine over-limit signed object can be carried in bounded components and independently verified, not live peer-sync or production deployment.

## Detached evidence
- Native replay: 49 blocks, 1,148 original native signature components accepted and 1,148 one-bit alterations refused; 8 additional altered transition refusals.
- Round replay: 134 original signature components accepted and 134 one-bit alterations refused, including 22 signed timeout bundles; 7 additional semantic/duplicate refusals.
- Total 1,282 authentic components accepted and 1,282 one-bit alterations refused. All 22 actual seals independently recomputed identical state. Eight additional truncated component refusals; separate HTTP test 17 further refusals.
- Exact conservation: 1,000,000,000 TEST, nine decimal places. No old-origin claims or new qualification disposition.
- The key-free signed evidence archive remains private; the public source and aggregate results contain no wallet or signer-journal bytes.
- All 163 formal operational cases HOLD; W28 five PASS/six HOLD. The experiment is common-admin local research. No spending or additional resource subscription.

Public source: committee_framed_transport.py, committee_thirtytwo_viewchange.py (prepare), committee_thirtytwo_framed_viewchange.py, verify_committee_thirtytwo_framed_viewchange.py, verify_committee_framed_http.py. The original native codec, Store, verifier and quorum source are unchanged.

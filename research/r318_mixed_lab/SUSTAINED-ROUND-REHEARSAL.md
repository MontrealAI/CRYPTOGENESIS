# R3.18 · Sustained local native peer rehearsal

**Research-only valueless TEST.** No operating authority, independent custody, public opening, Financial Genesis or production qualification is implied. Frozen R3.18, LIGHT, TEST-Y H15 and all other research origins remain unchanged.

The preceding native-round rehearsal used a fresh per-height cohort. This successor binds the same exact private R3.18 source commitment into a new distinct mixed origin and uses one persistent loopback cohort across an eleven-height constitutional and native sequence. It reuses the pinned native `Peer`, `_Rules`, `_Signer`, `BoundStore`, and original `ChainPeer` installation/verification logic. Its narrow adapter binds independently validated predecessor state, obtains only signed intents from an authenticated fixture, and never stages quorum signatures. Peer acceptance verifies the signed native block and round seal, persists a contiguous prefix, and rejects wrong-parent commands. Each peer serves its own previously validated certificates over the existing local read-only transport.

- H1: owner funding with initial proposer v1 absent; signed view change.
- H2/3: sponsored enrollment of two TEST identities; initial v1 obtains certified H1 from other peers.
- H4: 888-atom native payment, proposer v4 stopped; signed view change, duplicate refused.
- H5: v4 cold starts at H3, authenticates H4 from peers and participates in reverse payment. Two incumbent peer processes persist from H1 through H11.
- H6: constitutional observation; H7–10: lawful first Governor appointments and founding authority retirement; actual H10 seal with a subquorum of native signatures refused.
- H11: an independent account executes a new 99-atom native payment after the governance boundary. Final four native stores agree. Exact 1 billion TEST conserved.

The detached verifier reconstructs each signed proposal/timeout/prevote/precommit/native certificate and uses OpenSSL CLI to independently check each original signature and reject a one-bit mutation. It also refuses modified anchors, phases and truncated native certificate quorums, replays the actual historical states, checks the first-Governor boundary and post-handoff payment, and checks the locally observed process identifiers and prefix sources. PIDs and local receipt paths are controlled-lab observations, not proof of independent custody, physical failure-domain separation or indefinite availability.

## Reproduce privately

Follow `NATIVE-ROUND-REHEARSAL.md` for exact review ZIP and public foundation preparation, locked Linux wheel inputs, Python 3.12 and OpenSSL. Copy its four unchanged native qualification modules and previous `verify_native_round.py` as described there. Then:

```sh
cp research/r318_mixed_lab/{sustained_round_lab,verify_sustained_round}.py "$BOX/runtime/"
cd "$BOX/runtime"
python3.12 -B sustained_round_lab.py "$BOX/sustained-history" private-source/R3.18-source-commitments.json
python3.12 -B verify_sustained_round.py "$BOX/sustained-history"
```

Retain only signed public-key, TEST-intent, certificate, receipt, and selected local observations privately; disposable signer wallets exist only in a temporary cohort directory and must never be published. No changes to native consensus or constitutional authority are admitted beyond the scoped research adapter. Independent field-custody and sustained public operation still require their own evidence.

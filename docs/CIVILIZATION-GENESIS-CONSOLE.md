# CIVILIZATION GENESIS Ω evidence console

The offline English entry is `index.html`. Its French counterpart is `fr.html`. The overview connects each finding to its original evidence. The economics reader keeps actual computation, valueless native transfers, scenario prices and external commercial receipts in distinct boundaries. Each edition includes 14 commissioning decisions, five separate authority or external-commercial verdicts, 20 deliverables, six comparison conditions, a complete-cost register, an executive brief and a technical report in each language. The Edition 2 source register preserves all 140 original rows in 11 domains and the accompanying specification.

## Build an edition

Use Python 3.10 or later. The reader and generator use the standard library. Place the unchanged `acceptance_register(1).csv` and `SOVEREIGN_OMEGA_Technical_Specification_v2.md` in `PUBLIC/standard/`. The generator checks their exact Edition 2 digests. Populate `PUBLIC/` with explicitly selected public evidence and keep independently supplied input digests. Publish public verification keys and receipts only. Keep signing secrets and internal inputs in their original custody.

```sh
python -m qualification.civilization_console prepare --inputs PUBLIC --campaign CAMPAIGN_ID --source EXACT_GIT_SHA --scope proposal --as-of 2026-12-03T00:00:00Z --record edition.json
python -m qualification.civilization_console build --record edition.json --inputs PUBLIC --output PACKAGE.zip
python -m qualification.civilization_console verify PACKAGE.zip --sha256 INDEPENDENT_SHA256
```

`prepare` produces an explicitly open register. Replace its example time, revision and scope with the actual campaign values. The structured file uses `civilization.console.v1`. Each original has a relative path, allowlisted class, origin, bilingual title, byte count and digest. Each sourced observation has a section, English and French label and finding, evidence level A/B/C, administrative origin, outcome and nonempty bindings. A binding is `{"file":"receipt-id"}` for an original or `{"file":"receipt-id","pointer":"/qualified/count","value":7}` for an exact JSON field. Preserve types, units and source scopes. Point every decision at the relevant observations. Positive gates require typed records from the appropriate classes. A chronology entry authenticates order and original file identity. Independent technical results, economic constraints and native authority require their own readers and original records.

A scope decision includes `status`, a bilingual `reason` and an array `observations`. Use `partial` for an evidenced component and `fail` for an actual adverse disposition. For a measured cost use `values` containing a bilingual `unit` and typed `ref`. State the economic boundary and any omitted cost in `note`. The five prospective comparator arms and ordinary cached-specialist control keep separate outcomes. Add measured linkage under `lineage` and operator-tested commands with explicit prerequisites and original files under `replay`. Distribution hashing establishes file identity; the substantive outcome depends on the native, evaluator and accounting checks it cites.

## Offline receiver

Obtain the SHA-256 through a separate authenticated channel. Verify the whole ZIP with `sha256sum PACKAGE.zip` before executing the embedded code. Open `index.html` after extracting the authenticated package. From that directory run the command below, substituting the actual archive location and your retained digest. The embedded reader streams every original, enforces the closed roster, checks typed source values and regenerates all 12 HTML readers and four reports. The Sources page lists the separate campaign-level cold procedures and their runtime prerequisites. Extract and use those public inputs to repeat signature, scientific and accounting verification. Compile and run the focused regression with `python -m unittest discover -s tests -p test_civilization_console.py -v`.

```sh
python3 -I verify.py ../PACKAGE.zip --sha256 INDEPENDENT_SHA256
```

To restore authenticated source inputs at their original relative paths for the substantive checkers, supply `--materialize PUBLIC` to the same cold command. The destination must be new. Each restored file is verified again against its original byte count and digest.

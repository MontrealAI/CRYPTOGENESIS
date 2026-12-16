# NODE private field package · evidence scope

Field deployment **NOT RUN**. No available independent operator, power domain, storage, surviving signing quorum, real phone or second network in this test environment. [Operating record](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7777103499). No request or payment was sent to a live network.

Downloaded the original 56,414,008-byte mesh1 build and verified SHA-256 997de417378a08b5ab05085020ccef6288bdbb8454e1e580de8ccb3deafe59e4. Two builds of the field extension from those bytes matched exactly. [ZIP hash](ZIP.sha256), 56,434,580 bytes. Reproduce with Python 3.12.16 using the following command in this directory's parent. The output path must be unused.

~~~sh
python build.py /path/to/SOVEREIGN-NODE-TEST-mesh1.zip SOVEREIGN-NODE-TEST-field1.zip
~~~

Both checksum lists verified on extraction, 4,169 original entries plus nine extension entries. Run the commands in [FIELD.md](../FIELD.md) to test. [Selected test output](tests.txt) retains the intended rejection of a misplaced but correctly content-addressed receipt and of a missing payment ID in a separate reconcile call. An earlier direct Python audit invocation could not locate crosscheck. The auditor now explicitly loads its parent module. The packaged launcher reproduced the positive result and rejected a 64-zero transaction ID.

- [Historical h96 audit](h96.json) checks the separate 385-object sample. The installed JS reader also verified a join-routes-1 envelope constructed offline by the existing #200 routes/directory.py with a temporary Ed25519 key for that same root and 289 referenced objects plus the manifest. No directory or peer listener was started.
- [Historical payment audit](payment.json) checks existing blocks 12 and 13 of the other archive. The last transfer is present once. The caller provided both original transaction IDs, the h13.json digest and the trusted root. There was no new chain, field grant, outage or live retry.
- Tests use in-memory route data, an offline file provider and controlled gateway callbacks. No server configuration, carrier path, independent retention, machine loss, browser or quorum recovery is qualified here. Neither test fixtures nor ledger history can establish those facts.

An initial implementation could reject the first partial store after process restart. The kit now persists the signed route and independent trust binding before the first object. In an additional offline check one installed Node process persisted the signed version 4 directory plus the h96 manifest. A second process reopened it and verified the 18,001-byte manifest by CID before any index existed. The interrupted h13 test reused the first seven objects and required 34 additional reads. No physical restart or independently retained copy was observed.

# JOIN-1 · Browser continuity laboratory

**HOLD · Private, valueless TEST.** No public enrollment, persistent chain or recovery authority. All roles in this directory are run by one controller. Keep the original hosted histories separate. Never serve the laboratory build to the public. It includes disposable test roles.

**En attente · Essai privé sans valeur.** Aucun accès public. Les portefeuilles, les soldes et les autorités de cet essai sont temporaires. Ne communiquez jamais votre code ni votre phrase secrète.

Start from the [pinned native build](../../README.md). Reproduce web/core.zip, web/py and web/pq.js as instructed there. The build verifies the exact phone2 base before making an independent copy. Use Python 3.12.16, OpenSSL 3.5, Linux x86-64 with libseccomp, Wasmtime 51.0.0 installed in the virtual environment (also importable under Python -I), aiohttp 3.14.5, Playwright 1.62 and a local Chromium binary. Select an empty destination outside the checkout. No keys or backups belong in the output directory.

```sh
# From this directory with the virtual environment active
export PYTHONPATH="$PWD/../../../../../..:$PWD/../../web"
export CHROMIUM=/absolute/path/to/chromium
python scenario.py /tmp/join-full
python audit.py /tmp/join-full
```

The shorter trial.py runs a separate eleven-block control. Use the existing ../candidate/offline.py verify on its trial.json. The legacy verifier labels its output native_only because it is a native reader. The generating process here is Chromium.

## Runtime boundary

strict.py is an experimental browser port applied to the digest-checked, unpacked worker copy. It changes engine construction and replaces the strict Linux process request with a local, import-free WebAssembly instance. It retains native proposal, fee, authorization, installation, execution effect checks, accounting, certification and replay. The source archive itself is unchanged. This is a different implementation and a **partial** one. It does not provide a general Wasmtime engine or Linux isolation inside a browser.

Only a single exact binary layout with five i64 parameters, two aliases for the same function, no imports and a bounded expression is admitted locally. The decoder restricts loads to local parameters and single-byte signed constants. It allows add, subtract, multiply and three bitwise operations. The entry fuel and return debit are experimental for this straight-line case. Only the tested vectors have evidence. Programs outside the decoder stop execution with WorkerUnavailable, including otherwise valid contracts. Unavailable workers must abstain. Never convert this into a charge, invalid block vote, successful no-op or contract revert. This gap alone precludes community admission.

The read-only developer call is preview(action, terms) on an initialized wallet worker. For example, pass job_commission and complete native terms. The return value contains the exact intent and simulated receipt for the verified head. Use a separate disposable reader for negative cases. The laboratory sponsor signs its own contract calls. Validator, governor and witness credentials are never needed to verify historical data.

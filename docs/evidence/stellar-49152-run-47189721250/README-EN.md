# Fresh 49,152-account history · Hosted run 47189721250

Two GitHub-hosted Linux machines produced and replayed one newly enrolled, valueless native history. The final checkpoint is height **7,032** with **49,152 accounts**. The producer and receiver had different boot identities under shared GitHub administration. Financial authority was **false**. A 15-unit Job stayed funded across the three governed account limits of 32,776, 40,960 and 49,152, then settled once. The observer authenticated 49,138 newly funded owners and 98,276 distinct signing public keys. This edition preserves software evidence. It establishes neither external custody independence nor financial approval.

The original workflow source is `10bd8cbb7bf87c378c50fb04249a17857829d410`. The executed native revision is `d3df0d8070f565a576dd78d08032e45286285b24`. The four ZIP files are the original bytes of GitHub Actions run 47189721250, attempt 1. The separate 49,152-account local history has a different genesis and terminal root. [Workflow and both successful jobs](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47189721250) · [Native source](https://github.com/MontrealAI/CRYPTOGENESIS/tree/d3df0d8070f565a576dd78d08032e45286285b24)

| File | What it preserves |
|---|---|
| `stellar-49152-history-47189721250-1.zip` | Complete original Actions wrapper, 1,843,448,985 bytes. Its only member is the 1,843,448,823-byte native archive. |
| `stellar-49152-head-47189721250-1.zip` | Independently retained original checkpoint, including chain ID, height, block ID and state root. |
| `stellar-49152-producer-47189721250-1.zip` | Producing wheel, original commitments, native replay and native archive inventory. |
| `stellar-49152-cold-47189721250-1.zip` | Separate runner’s replay, snapshot restoration, source inventory, runner boot commitments and qualification. |
| `TRACE.json` | Source, original run and artifact IDs, completed jobs, expiration dates, head and original producer log commitments. |

With the release assets in one directory, verify the preserved bytes before opening the archive. The outer history SHA-256 is `c5e4ad84739118321c06750e5214c551b9b9e2edef86cfd1c9cb0759390a69c7`. The original terminal-head file hashes to `691f3c617d90ccb239be774195923cb0db84a70983d715b62fcee8ff5f881e54`.

```sh
sha256sum -c SHA256SUMS
unzip -p stellar-49152-history-47189721250-1.zip stellar-full-history.zip > stellar-full-history.zip
echo '55cbe0d10e0862d137f055909f6ef989410e263814f024eae7d1fdb7302d5766  stellar-full-history.zip' | sha256sum -c -
unzip -p stellar-49152-head-47189721250-1.zip fresh-head.json > fresh-head.json
echo '691f3c617d90ccb239be774195923cb0db84a70983d715b62fcee8ff5f881e54  fresh-head.json' | sha256sum -c -
```

The native archive holds 9,374 allowlisted public files. For full execution, reproduce the released workflow’s pinned Linux x86-64, CPython, Wasmtime, libsodium and OpenSSL environment in an unprivileged observer. Install the already verified original wheel from the producer wrapper separately. The following keyless commands use fresh paths and the independently selected head. [Exact runtime setup and commands](https://github.com/MontrealAI/CRYPTOGENESIS/blob/10bd8cbb7bf87c378c50fb04249a17857829d410/.github/workflows/stellar-full-d3df0d8.yml)

```sh
python -I -m qualification.stellar_state_wave_archive unpack stellar-full-history.zip recovered \
  --sha256 55cbe0d10e0862d137f055909f6ef989410e263814f024eae7d1fdb7302d5766
python -I -m qualification.stellar_state_waves verify recovered --head fresh-head.json \
  --source d3df0d8070f565a576dd78d08032e45286285b24 --libcrypto /lib/x86_64-linux-gnu/libcrypto.so.3 > own-cold.json
python -I -m qualification.stellar_state_wave_proofs restore recovered --pins fresh-head.json \
  --libcrypto /lib/x86_64-linux-gnu/libcrypto.so.3 > own-snapshot.json
```

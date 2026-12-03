# Historical state and ordinary Job retirement on one native reader

[Français](STELLAR-ORDINARY-INTEGRATION-FR.md)

The installed reader at `d7d1d2432a4960377dc2cb28162c8eb7bcf70c03` qualified the original funded account and domain histories alongside the optional terminal Job archive. The two public changes were merged at `028a1b95df45d8bc2de7025cec5fa8162a96ca09`. Its parents are `13ae47e0ce2e97a3491e01eb6aeb9782db8e03e2` and `02dd9d226c8a24b98e6bec36045bf1bfb5b6ff74`. Both descend from the corrected RC.7 foundation `7b4762ba6c10e69e51f747d8b8d7858f4f32817f`. Each run used local, valueless native accounts. [Qualification and independently selected public pins](evidence/stellar-ordinary-integration/)

| History | Result from the combined code |
| --- | --- |
| Original 49,152 accounts | The installed reader took 323.020 seconds to reach the original head at 7,032, recover the three governed account counts, reproduce eight signed proposal refusals and settle the original 15-unit Job. The process took 323.864 seconds end to end. A separate native reader completed the same chain in 328.302 seconds. |
| Original domain escrow | All five native blocks and two archived domain journals matched the original economic result. One vault paid 17, one returned 5 and one retained 11 plus 2 for fees. A separately generated domain ceremony reached those outcomes with fresh keys. |
| Original 32,776-account wallet | At height 4,719 the wallet verified a funded sponsor’s settled 17-unit Job and another sponsor’s refunded 5-unit Job from the actual native snapshot and three terminal validator votes. Both escrows closed. The complete receipt matches the preceding reader’s bytes. |
| Fresh governed state | Fresh owners reached 21, 35 and 63 accounts and the new chain closed its 15-unit Job at height 17. All eight preserved adverse proposals were refused during cold replay. |
| Fresh terminal archive | Under a signed reservation of 17 pages and 526,336 bytes, the producer funded 258 distinct ordinary Jobs across 522 blocks. It paid 17 and returned 267 of the 284 units funded. It charged 1,563 units in fees. The 259th Job was refused at the tested boundary. Authorized retirement preserved two settled or refunded zero-escrow rows. The separate 257-Job predecessor still replayed to height 523. |

The archive is enabled through a signed genesis setting. Its terminal pages hold the original sponsor-bound identity and its immutable zero-escrow record. They share the existing page and byte reservation. A lookup can authenticate a retired Job against that root. The integration changed four of the 23 separately reviewed domain-reader paths, including the page encoding, native dispatch, Jobs and wallet SDK. The full installed package matched 462 Python modules and 82 other files from the candidate Git tree. [Native Job archive](ORDINARY-JOB-ARCHIVE.md) · [Exact custody, reservation and predecessor](evidence/stellar-ordinary-integration/ordinary-job-replay.json) · [Wheel inventory](evidence/stellar-ordinary-integration/installed-wheel.json)

### Source authentication

The original domain producer remains bound to its 15 historical files. The combined 23-file executing profile is `521d0d8259df2fa2b38b13cb8075c7df1024dcc7c466aa47a8af0872f0d11fff`. All three preceding profiles were reconstructed from their Git objects and accepted. The historical state producer’s 17-file digest remains `68578daa88efff53879e44e7891ad7a0e54c98be8acf484f0b48fb2b98187afd`. The corresponding new reader has digest `054b6ed22a52b3ba2cdd9ed6081702e9b322fa3cad183d4057c3ea17de92d771`. Substituting the new reader’s genuine files into the original producer’s claim failed. Mixing the preceding SDK with the other three updated modules also failed. [Recorded refusals and recognized profiles](evidence/stellar-ordinary-integration/source-profile-refusals.json) · [Original state writer](evidence/stellar-ordinary-integration/original-state-writer.json)

### Reproduction

Use Python 3.12+, `wasmtime==51.0.0`, libsodium and an OpenSSL 3.5+ library with both native PQ providers. From the reviewed checkout, the following builds a clean wheel, compares every installed project file to Git, verifies the original compact and domain fixtures, exercises the wallet and ordinary Job checks, and replays a newly enrolled small state.

```sh
trial=$(mktemp -d)
bash scripts/stellar_state_wave_ci.sh "$PWD" "$(git rev-parse HEAD)" "$trial/ci" small
python="$trial/ci/environment/bin/python"
crypto=/lib/x86_64-linux-gnu/libcrypto.so.3
original=docs/evidence/stellar-state-waves
evidence=docs/evidence/stellar-ordinary-integration
(cd "$evidence" && sha256sum -c manifest.sha256)
```

The original full account archive is distributed separately. Its compressed size is 1,843,445,270 bytes. Allow another 1.9 GB for the temporary extraction. This command replays every original certificate and refusal using the installed joint reader. [Historical measured state](STELLAR-STATE-WAVES.md)

```sh
"$python" -I -m qualification.stellar_state_wave_archive unpack SOVEREIGN_OMEGA_49152_Account_State_History.zip "$trial/original" \
  --sha256 fc3a2e80ae6461e6425876a7415d14ff6d3f3132fed7a1de62a55896b03ca493
"$python" -I -m qualification.stellar_state_waves verify "$trial/original" \
  --source 9be4f644d76776a280388b81f98db1d242588146 --head "$original/head.json" --libcrypto "$crypto"
```

The unique fresh histories from this run fit in a separate 56,768,484-byte ZIP. All 624 members were checked against the surviving original bytes. Verify its SHA-256 before extraction and obtain its six external pins from this repository. [Archive inventory](evidence/stellar-ordinary-integration/fresh-archive.json)

```sh
printf '%s  %s\n' fb7e4271a834dd80308a6ad718af21371d01935ea8721836ab556b3ec6cc12a3 STELLAR_Combined_Signed_Ceremonies.zip | sha256sum -c -
"$python" -I -m zipfile -e STELLAR_Combined_Signed_Ceremonies.zip "$trial/fresh"
source=d7d1d2432a4960377dc2cb28162c8eb7bcf70c03
pins="$evidence/fresh-pins"
"$python" -I -m qualification.stellar_state_waves verify "$trial/fresh/state" --small --source "$source" --head "$pins/state-head.json" --libcrypto "$crypto"
"$python" -I -m qualification.stellar_domain_campaign verify "$trial/fresh/domain" --source "$source" --head "$pins/domain-head.json" --authority-pin "$pins/domain-authority.json" --trace-pin "$pins/domain-trace.json" --libcrypto "$crypto"
"$python" -I -m qualification.ordinary_job_archive verify "$trial/fresh/jobs/terminal" --source "$source" --pins "$pins/jobs-terminal.json" --libcrypto "$crypto"
"$python" -I -m qualification.ordinary_job_archive_scale verify "$trial/fresh/jobs/scale" --source "$source" --pins "$pins/jobs-scale.json" --libcrypto "$crypto"
```

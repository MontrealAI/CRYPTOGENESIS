# SOVEREIGN Ω first-copy native certification evidence

## Source and scope

The live component campaign and keyless checkpoint replay executed at [304d98f3](https://github.com/MontrealAI/CRYPTOGENESIS/commit/304d98f315245e6490238a4acf58e9d1181f668b), tree `5e4a23f3f3335876390607857a36f5929ba93824`, in [draft PR #132](https://github.com/MontrealAI/CRYPTOGENESIS/pull/132). The paired readback executed at the equivalent tree of [5f766cf3](https://github.com/MontrealAI/CRYPTOGENESIS/commit/5f766cf3dde0b46d3a498a4c90251a5112d4c2a5). Its only change serializes fractional medians in an offline report. The series is stacked on [PR #131](https://github.com/MontrealAI/CRYPTOGENESIS/pull/131) and [PR #130](https://github.com/MontrealAI/CRYPTOGENESIS/pull/130). The founding main and immutable RC.13 point to their established revisions.

This profile uses disposable TEST identities on one administered host. It launches actual native participants and places their journals on memory-backed storage to fit the available scratch volume. Certified public component archives are copied to the durable evidence directory. Restart tests are process-level. The local filesystem is the transport and the shared public component pool is one storage fault domain. Separately administered custody, host-failure recovery, network partition testing and authentication of remote operators remain open.

## Proof structure and native verification

The versioned manifest commits to the exact chain, predecessor, height, epoch and native roster digest. It identifies the expected proof use and commits to the original object structure, ordered component inventory and signature reference paths. Each component is a content-addressed page of at most 16 exact dual-family signature pairs. A decoder checks structure, inventory, scope, canonical representation, reference completeness, page sizes and component hashes before reconstructing the native proof. The same native verifier then checks all signed phase, proposal, roster, policy and application commitments. Transport reuse never counts as a validator vote.

The largest allowed binary component is 326,352 bytes. The existing canonical JSON limit remains 2 MiB. The profile limits each proof to 262 distinct signature pairs, with bounded manifest references and a total binary-plus-manifest budget. Peer recovery reads one progress proof at a time. The per-process verification cache stores fixed-size keys for successful native verifications. A single active finality journal transaction commits its manifest with its component rows. The certified archive persists components before making the manifest visible. Local certifying peers may use hard links to a shared public content pool. The independently retained archive carries its own complete copies.

For a 49-seat roster, two quorums of 33 intersect in at least 17 seats. With at most 16 faulty seats under one fixed roster and valid native signing assumptions, they share at least one honest signer. This arithmetic covers quorum intersection in that scope. The live campaign exercises certified admission, replacement leader, quorum halt, restart and retirement. It does not by itself prove Byzantine liveness over arbitrary networks or the safety of hypothetical new topology rules.

## Comparative measurements

Each campaign row records exact first-copy bytes as its canonical manifest plus all referenced binary pages. The JSON reference encodes the same native seal with the existing canonical ordering, measured outside live codec acceptance. The comparison never increases an accepted message limit. The separate archive benchmark repeats paired reconstruction and native verification using the same signed inputs, with unbounded JSON parsing as an offline control and no replacement for the native verifier. It records component access requests, retrieval and decoding time, wall time, and CPU time. Sizes and timings refer to complete certification artifacts or archive access. Complete network bytes and sustained production useful throughput require a separately instrumented distributed campaign.

Negative controls include a missing page, corrupted page, wrong authenticated chain scope, malformatted inventory, a reconstructed but incomplete native quorum, and a correct component hash carrying an invalid required native signature. Successful restoration requires a fresh verifier to reconstruct the same signed proof after the original component bytes are supplied.

## Reproduction

Verify the archive from its extracted root with `sha256sum -c SHA256SUMS`. Check out the matching revisions above with Python 3.12, OpenSSL 3.5 or later and the pinned compute runtime. Run these commands with the authenticated checkpoint and fresh output paths. The benchmark command uses `5f766cf3`.

```bash
python3 -B -m qualification.component_campaign replay /absolute/qualified49 \
  --trusted-checkpoint /absolute/49-retained-checkpoint.json \
  --restore /absolute/new-keyless-observer
python3 -B -m qualification.component_readback /absolute/qualified49 \
  --trusted-checkpoint /absolute/49-retained-checkpoint.json --repetitions 3
python3 -B -m qualification.component_campaign run /absolute/new-test-campaign --seats 49 \
  --libcrypto /absolute/libcrypto.so.3
```

The 49-process trial commissions, delivers, reviews, accepts and settles an actual funded native TEST Job. After the resource-failure observations, the campaign verifies the 16 returning peers individually and retains 34 in service for settlement and retirement under the 49-seat roster. The remaining 33 continue with a native payment under the resulting 48-seat roster. It uses the native Job subsystem and synthetic test evidence. The AGIJobManager comparative campaign and FRONTIER commercial settlement have separate qualification requirements. The host may need several GiB of disposable journal and process capacity. The retained evidence contains no private signer keys.

## Dispositions and remaining work

The pilot first identified an encoding mismatch between public-key maps and signature pairs. The correction retains public-key policies verbatim. A second early run found that a transport scope had to use the same roster domain as the packet verifier. The regression suite now checks that identity. A 49-process run then suffered SIGKILL during admission. The next version streamed progress and reduced retained verification memory. The platform rejected the forkserver's Unix socket, so the independent spawned mode was restored. The following 49-seat run reached native Job review, then suffered a peer SIGKILL during bulk restarts. The staged recovery implementation checks each returning signer's prefix before opening the next signer and deduplicates public archive pages. A further abrupt exit occurred after staged recovery during the acceptance round. The measured in-process provider replaces the CLI subprocess path for native signing and verification while keeping separate spawned signers. The keyless reconstruction uses the existing CLI-backed verifier. Raw logs and retained partial public evidence accompany the report.

HotStuff and Narwhal address wider coordination costs and remain comparison points for the future network work. This increment advances the current native engine and compares the same signed evidence under two representations. Independent administrative domains, durable remote operation, monetary composition, governed workload-driven topology changes, validator economics and recursive certification remain distinct acceptance conditions. Founding commissioning and software publication retain their independent authorization requirements.

[HotStuff](https://arxiv.org/abs/1803.05069) · [Narwhal and Tusk](https://arxiv.org/abs/2105.11827) · [Value Transcendence requirements](https://github.com/MontrealAI/CRYPTOGENESIS/issues/82)

# SOVEREIGN Ω parallel native TEST economic domains

The exact source is `dc409b5acb8aae94e51b2a2988e64e680992ca59` in draft PR #136. Each domain runs the existing native consensus engine with four separately initialized validator processes, pinned TLS, bounded signature components and a three-vote dual-family quorum. Each job funds, delivers, reviews, accepts and settles through the native state transition. The campaign verifies the exact transaction and conserves each domain's own TEST supply at every phase.

The workload controller opens the next bounded group of V3 TEST domains and releases completed groups. It measures actual overlapping activity between barriers. The 25-domain run uses five waves of 6, 6, 6, 6 and 1. All 100 processes performed work across the run. The largest completed concurrent cohort and any additional stress campaign are recorded separately. One configured host and one administrative domain were used. Each domain has its own TEST supply and independently replayable history. The orchestration schedule carries no monetary or governance authority across domains.

## Reproduce

Use Python 3.12, OpenSSL 3.5 or later and Wasmtime 51.0.0. Verify this archive with `sha256sum -c SHA256SUMS` and use a fresh output directory and disposable local state.

```sh
python3 -B -m qualification.component_domain_matrix /absolute/new-run \
  --libcrypto /absolute/libcrypto.so.3 --domains 25 --online-domains 6
python3 -B replay-domain-matrix.py /absolute/new-run /absolute/replay.json
```

The economic rates include genesis provisioning, process startup, useful native certification and process shutdown. The control consists of one domain completing the same job lifecycle. Values describe the measured scenario on a shared local environment. They do not specify a scaling guarantee for another topology. Complete loopback bytes were collected once per test wave. Child CPU and maximum single-child RSS are reported separately.

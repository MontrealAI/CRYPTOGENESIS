# SOVEREIGN Ω authenticated proof transport qualification

The native component profile discovers bounded manifests and downloads binary pages over mutually authenticated TLS. The recipient checks every requested length and content digest, retains validated parts in a bounded local cache, reconstructs the exact native packet and applies both signature families through the existing verifier.

The completed 25-seat campaign used exact source `cf7aaeff130d269e9d12c9101e94e234e3267a38`. Its eight blocks include validator admission, funded work, leader replacement, a deliberate halt below quorum, recovery, retirement and continued payment. Node-to-node traffic used the kernel loopback interface. Each peer retained its own journals and proof pages. The campaign ran on one host under one administrator. The large live campaigns used a disposable volatile volume.

The standalone four-role campaign launched the actual operator entry point with separately pinned transport credentials and disk-backed role directories. It rejected another opening of an active signing journal, resumed a restarted role, and used a separate keyless observer process after stopping the original provider. The two-provider archive campaign used the existing signed 49-seat public history. It refused a corrupted component, reused a validated page after resetting the reader, and recovered all eight previously certified blocks from the replica. Only public files are included.

The validator console integration was installed into an isolated Linux Python environment. A transfer-only archive verified with the base wheel. Replaying a native Compute archive required the previously pinned Wasmtime 51.0.0 dependency. The installed command verified a retired role against its certified checkpoint. The graphical console uses the same verification backend. Live health and participant enrollment require their own qualified journeys.

## Reproduce

Verify this archive with `sha256sum -c SHA256SUMS`. Use Python 3.12, OpenSSL 3.5 or later and the pinned test dependencies. Check out the source identified in the matching campaign report. Example commands for the optimized 25-seat TEST campaign and a public restore follow.

```sh
python3 -B -m qualification.component_campaign run /absolute/new-campaign \
  --transport tls --seats 25 --node-volume /absolute/disposable-node-volume \
  --libcrypto /absolute/libcrypto.so.3
python3 -B -m qualification.component_campaign replay /absolute/tls-25 \
  --trusted-checkpoint /absolute/tls-25/checkpoint.json --restore /absolute/new-keyless-store
```

The machine-readable receipt records the precise standing of the live 49-seat experiments. A physical multi-host or independently administered ceremony has separate acceptance requirements.

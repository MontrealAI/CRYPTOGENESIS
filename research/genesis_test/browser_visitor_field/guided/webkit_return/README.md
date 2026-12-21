# Disposable private-wallet WebKitGTK interop

This adapter keeps the exact native reader Worker, browser application, TLS,
and gateway handlers used by [#306](https://github.com/MontrealAI/CRYPTOGENESIS/pull/306)
and [#307](https://github.com/MontrealAI/CRYPTOGENESIS/pull/307). It replaces only
their disposable browser driver. An installed Linux WebKitGTK is run in an
offscreen Gtk window with a new ephemeral context, trusting only the disposable
fixture certificate for loopback. Its document-start test shim lets a real
HTTPS POST reach the existing loopback gateway and then discards the returned
success response, or suppresses the status read during the missing-status check.
There is no change to CSP, stock cryptographic verification, or operating
browser settings.

## Reproduce

You need a Linux display usable by already-installed Python GI, Gtk 3, and
WebKit2 GI 4.1 (tested WebKitGTK **2.52.6**), the ordinary OpenSSL fixture
certificate tooling, and the published dependencies described in
[#301's baseline README](https://github.com/MontrealAI/CRYPTOGENESIS/blob/27ea054285d36ba853b78faeebe4764445eb7ff5/research/genesis_test/browser_visitor_field/guided/reconciliation/README.md).
Use authenticated #295 stock files and the existing source-only prerequisites.
The adapter needs no credentials, existing profile, network service, or paid
tooling. Do not supply a field gateway or real wallet/artifact.

In the following variables use absolute paths to clean source checkouts:

- `RETURN_GUIDED_DIR`: `research/genesis_test/browser_visitor_field/guided/rotated_return`
  at [#306 head 8df126f](https://github.com/MontrealAI/CRYPTOGENESIS/commit/8df126f0177ceb0000499ea1079e55dd479a194d).
- `SAME_GUIDED_DIR`: `research/genesis_test/browser_visitor_field/guided/same_origin_legacy`
  at [#307 head d60ffcf](https://github.com/MontrealAI/CRYPTOGENESIS/commit/d60ffcfbd99fe7ed61d0e8909eff4f956b99be1a).
- `LEGACY_GUIDED_DIR`: `research/genesis_test/browser_visitor_field/guided`
  from exact [4e8f4cce](https://github.com/MontrealAI/CRYPTOGENESIS/commit/4e8f4cceb4c074919ca1c22aad88f558d3a78e1d).
- Export `BASE_SOURCE_DIR`, `READER_SITE_DIR`, `STOCK`, `GRANTS_DIR`,
  `DYNAMIC_MODULE_DIR`, `ADAPTER_DIR`, `EXACT_FIXTURE`, and `EDGE_SOURCE_DIR`
  as specified by the two pinned fixtures. Export the three variables above
  too. The fixture checks its native prerequisites and creates/cleans scratch.

Run from this directory:

```sh
bash run_webkit.sh rotated
bash run_webkit.sh same
```

The validated driver SHA-256 is
`80f56c455150e8d3a9e415d96f7e44e50f8c7a41e0f106950006c6528f7c287c`.
The published launcher is the same staging mechanism parameterized for clean
source locations. Tests were run against the exact referenced application files;
only temporary driver selection/interpreter changes were made.

## Redacted observed results

| Scope | Result |
|---|---|
| #306, clean replacement HTTPS origin | PASS (exit 0): exact prior grant recovered; missing status withheld payment; one grant and one locally signed payment; independently verified native H4 in French and a fresh English profile |
| #307, same-origin replacement with legacy build | PASS (exit 0): genuine literal `hold` unchanged; missing status withheld payment; one grant and one locally signed payment; independently verified native H4 in French and a fresh English profile |
| Native conservation | PASS: 10,000 disposable TEST in each separate run |

The browser acknowledged no duplicate submission. This is Linux WebKitGTK
interop, **not physical iPhone Safari, real cellular, field authority, public
launch, or production qualification**. No logs, local paths, wallet IDs,
recovery secrets, gateway credentials, or live chain data are included.

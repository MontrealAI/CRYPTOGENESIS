# SOVEREIGN Ω NODE ∞ · Offline TEST reader 0.1.0~test1

[START HERE / COMMENCER ICI](START-HERE.md) · [Builds](packaging/) · [Receiver evidence](transport/observations.json) · [Native replay](native/) · [Field record](FIELD.md)

**Engineering review only. No approved volunteer download.** This offline reader uses the public history integrated in [#215](https://github.com/MontrealAI/CRYPTOGENESIS/pull/215). The earlier [unsigned u1 release](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/join1-node-offline-test-u1) has a different sample. No h516 proof or founder guest data belongs in this application.

| Capability | Scope |
| --- | --- |
| Offline reader | A single HTML file in the default browser. Checks exactly one pinned 11-block TEST history, 11 original receipt references, recorded quorum sets, transaction inclusion, payment amounts, fees and conservation. Select any checked block. Only the language preference can persist. |
| Native finality | Separate engineering replay on transferred bytes. The desktop page does not authenticate signatures or accept arbitrary chains. A pinned history and a matching CID alone cannot authorize a new block. |
| Proof Mirror | [Source-off lab](transport/) on one host, direct and forwarded TCP, simulated consent and budgets. The desktop disclosure cannot start sharing. No field acceptance, routable listener, live head or discovery claim. |
| Public payments and consensus | No wallet writes, signing, public route, validator enrolment or independent quorum demonstration. No inference about availability of the founder guest. |

## Reproduce on a disposable Linux account

Use Python 3.12.16, Node 24.24.0 and the [packaging prerequisites](packaging/). No runtime installer is launched. Optionally set CHROME to an installed Chrome binary with Playwright 1.62.0 available to Python. Run from this directory with a fresh path on a volume with 400 MiB free.

~~~sh
out=$(mktemp -d)/run
bash qualify.sh "$out" --source-commit "$(git rev-parse HEAD)"
(cd "$out/packages" && sha256sum -c SHA256SUMS)
~~~

The generated index.html embeds the canonical ASCII sample and pins scripts and styles in a restrictive content security policy. No external requests or third-party scripts are needed. The empty receiver page has only reference metadata and cannot display a success without a valid input. Each receiver supplies its own uncompressed file. The JS harness runs the same verification function with no UI in fresh contexts, rejecting missing, truncated and altered copies. Browser automation is a separate step. The [native check](native/) imports pinned reader components and Helia from u1 in disposable storage and requires separate dependencies. Do not install the unsigned packages on volunteer systems.

## Evidence and boundaries

In a Debian 13 amd64 lab two builds matched and an isolated dpkg database installed and purged the package while preserving an earlier-installation sentinel. The desktop browser, graphical installer, assistive technology and actual Ubuntu hosts need their own tests. macOS and Windows outputs are build inputs. See [observations](transport/observations.json) for six matched routes, refusal and recovery scope in [transport](transport/), and [#188](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188) for run-specific results. Neither these timings nor the hosted runner describe a volunteer’s first minute.

The [operating record](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184) controls placement and consent. Keep older downloads intact. Do not deploy from this directory or rebrand any unsigned build as an authenticated release.

The scoped PR job also runs [the two-mirror round trip](native/README.md#round-trip-through-both-cold-mirrors) in a container with only loopback networking. The automated staged checks consume the same unsigned build inputs on fresh hosted runners. They do not establish a trusted publisher, protected desktop interaction, real-hardware support or field acceptance. Check the job result for each platform separately. Short-lived workflow artifacts are for engineering review only.

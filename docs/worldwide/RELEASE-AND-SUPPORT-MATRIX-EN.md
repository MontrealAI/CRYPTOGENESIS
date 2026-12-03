# Release and support matrix

**Stock RC.6 scheduled backup failed on the tested Ubuntu 24.04.5 systemd profile.** Its hourly timer launched the service, which exited 1 before creating a snapshot. Use the release-specific procedure for manual keyless recovery or the verified local RC.6 correction. Physical commissioning and unattended operation at a site still require a successful scheduled backup and an independent restore there. [Release-specific backup procedure and evidence](DISASTER-RECOVERY-EN.md#scheduled-backups)

<a id="profiles"></a>

## Choose an operating profile

| Profile and authority | Available evidence and operating boundary | Admission |
|---|---|---|
| Local developer, individual | Install the authenticated wheel and use disposable accounts. On 3 December 2026, both RC.5 and RC.6 replayed three blocks in each of their four- and seven-validator cohorts. | GO for valueless evaluation. |
| One organization, enrolled operator | The stock RC.6 hourly service exited 1. The RC.6 drop-in and successor unit each created a 16-file height-14 snapshot on schedule in the guest. A keyless restore reached the retained head. | Physical deployment and unattended recovery on hold. Require a site-specific successful scheduled backup and independent restore. |
| International valueless, enrolled organizations | Candidate 5-of-7 validators with a separate witness policy. Direct WAN behavior, provider-loss recovery and cost require site measurements. | Pending external commissioning. |
| Independent observer/archive, custodian | Public verification and keyless restoration available. Physical and administrative independence plus off-site service objectives remain site-specific. | GO for historical evaluation; independent service pending. |
| Financial foundation, owner and authorities | Requires finality, custody, conservation, recovery, security, legal decisions and authorized genesis. | NO-GO. |
| Financial Compute, runtime authority | Exact VM, metering, isolation, abuse limits and funded operations require separate review. | NO-GO. |
| Financial Assets and Frontier Capture, commerce authority | Rights, entitlement uniqueness, independent acceptance, settlement, refund and operating costs require commissioning. | NO-GO. |
| Institutional defense, institution controlling its systems | Offline defensive assessment against authorized input; local pilot needs institutional sign-off. | Evaluation only. |

<a id="published-releases"></a>

## Published tags with an observed operator installation

Each row comes from a completed local wheel installation and provider diagnostic against an immutable publication. Select the exact authorized tag by name. Confirm its full source SHA and manifest SHA-256 through your release authority’s separate channel. The installation receipt gives the release ID, hashes of the downloaded operator artifacts and the actual host outcome. The public record and the release share a publisher; organizational independence and live service require separate evidence. [Selector and installation procedure](VALIDATOR-OPERATOR-GUIDE-EN.md#select-release)

<!-- installed-release-receipts -->

| Published tag (UTC) | Source commit | Manifest SHA-256 | Operator receipt |
|---|---|---|---|
| [sovereign-testnet-v0.1.0-rc.5](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-testnet-v0.1.0-rc.5) · 2026-12-03T06:13:30Z | `2804e9019a705b4ba2ef26cc6242256f7c985040` | `630ec3244430cb862f610a1ec60ca1a6395150d21876ae07ba81499eeff69e5f` | [Wheel and provider](../../evidence/worldwide-operator-selector-rc5.json) · [Replay evidence (ZIP)](../../evidence/worldwide-operator-selector-rc5.zip) |
| [sovereign-testnet-v0.1.0-rc.6](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-testnet-v0.1.0-rc.6) · 2026-12-03T17:38:30Z | `04df8a947cb398bf7f7e5063e96fb0fa8d15e014` | `6faf28a1bc5e3d41383b0fbd8862725273e534a38d8a6742498c5e510b1c6b8b` | [Wheel and provider](../../evidence/worldwide-operator-selector-rc6.json) · [Replay evidence (ZIP)](../../evidence/worldwide-operator-selector-rc6.zip) |

<!-- /installed-release-receipts -->

<a id="platforms"></a>

## Measured platform coverage and historical source

On 3 December 2026, RC.5’s Linux, macOS and Windows consumer jobs exercised its published packages at `2804e9019a705b4ba2ef26cc6242256f7c985040`. The Linux amd64 standalone application required its qualified CPython library and standard library. The wheel followed a separate tested installation path. For each selected later tag, consult its own successful consumer jobs, native or container ABI and matching SBOM. Native iOS, Android, physical custody/HSM and live international operation each require a qualification specific to that deployment. [RC.5 release](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-testnet-v0.1.0-rc.5) · [Published-consumer procedure](../PUBLISHED-RC-VERIFICATION.md)

The documentation’s original candidate source on 3 December 2026 was `41115a5a4383d9f4aab3ba38b0ec492114fb5c22`. This historical source identifies linked code and measurements. Obtain the authoritative RC.6 or RC.7 publication identity from its own immutable tag, manifest and installation receipt. [Historical source](https://github.com/MontrealAI/CRYPTOGENESIS/commit/41115a5a4383d9f4aab3ba38b0ec492114fb5c22)

<a id="assurance"></a>

## Read the test boundary

For the 3 December 2026 RC.5 reference, controlled environments exercised the release download, publisher attestation, wheel installation, provider diagnostic, four/seven historical replays, native service staging and public archive restoration. Use the receipt for the selected later release to establish which of these operations actually ran. Local systemd syntax checks do not produce a live service receipt. The operator must supply current enrollment, authenticated pins, approved service paths and custody and must test privileged commands on the authorized host. Obtain actual latency, capacity and cost measurements for each chosen production topology. [Operating measurements](../SCALABILITY-AND-PERFORMANCE.md)

[Build the manuals and printable guide or verify the offline kit](BUILD.md)

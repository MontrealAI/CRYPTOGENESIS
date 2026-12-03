# Release and support matrix

<a id="profiles"></a>

## Choose an operating profile

| Profile and authority | Available evidence and operating boundary | Admission |
|---|---|---|
| Local developer, individual | Published RC.5 wheel, local wallet and disposable accounts. Historical four- and seven-validator examples both replay three blocks. | GO for valueless evaluation. |
| One organization, enrolled operator | CPU validator, keyless observer, backup and isolated recovery procedures. One administrator is one failure domain. | Staged software; live site requires local enrollment, outage and restore receipts. |
| International valueless, enrolled organizations | Candidate 5-of-7 validators with a separate witness policy. Direct WAN behavior, provider-loss recovery and cost require site measurements. | Pending external commissioning. |
| Independent observer/archive, custodian | Public verification and keyless restoration available. Physical and administrative independence plus off-site service objectives remain site-specific. | GO for historical evaluation; independent service pending. |
| Financial foundation, owner and authorities | Requires finality, custody, conservation, recovery, security, legal decisions and authorized genesis. | NO-GO. |
| Financial Compute, runtime authority | Exact VM, metering, isolation, abuse limits and funded operations require separate review. | NO-GO. |
| Financial Assets and Frontier Capture, commerce authority | Rights, entitlement uniqueness, independent acceptance, settlement, refund and operating costs require commissioning. | NO-GO. |
| Institutional defense, institution controlling its systems | Offline defensive assessment against authorized input; local pilot needs institutional sign-off. | Evaluation only. |

<a id="platforms"></a>

## Release identities and measured platform coverage

The public release used here is RC.5, source `2804e9019a705b4ba2ef26cc6242256f7c985040`. Its Linux, macOS and Windows consumer jobs exercised the published packages. The Linux amd64 standalone binary needs its qualified CPython library/standard library environment. The wheel installation is a separately verified path. Use the exact native or container ABI and matching SBOM for its claimed platform. Native iOS, Android, physical custody/HSM and live international service have separate uncommissioned profiles. RC.6 revision `41115a5a4383d9f4aab3ba38b0ec492114fb5c22` is the candidate inspected for this documentation. Copying its code or these guides does not publish or authorize it. [Published RC.5](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-testnet-v0.1.0-rc.5) · [Candidate](https://github.com/MontrealAI/CRYPTOGENESIS/commit/41115a5a4383d9f4aab3ba38b0ec492114fb5c22)

<a id="assurance"></a>

## Read the test boundary

The release download, publisher attestation, wheel installation, provider diagnostic, four/seven historical replays, native service staging and public archive restoration were exercised in controlled environments. Local systemd syntax checks do not produce a live service receipt. The operator must supply current enrollment, authenticated pins, approved service paths and custody and must test privileged commands on the authorized host. Obtain actual latency, capacity and cost measurements for each chosen production topology. [Operating measurements](../SCALABILITY-AND-PERFORMANCE.md)

[Build the manuals and printable guide or verify the offline kit](BUILD.md)

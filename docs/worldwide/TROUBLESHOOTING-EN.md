# Troubleshooting and support

<a id="troubleshooting"></a>

## Diagnose by observed symptom

| Symptom | Check | Safe action and acceptance signal |
|---|---|---|
| RC.6 timer is waiting but no verified archive appears | Inspect the backup service’s invocation ID, exit status and journal. `choose a real backup directory` identifies the observed dynamic state-directory case. | Preserve the retained head. Check the exact release and any drop-in before following the [release-specific recovery procedure](DISASTER-RECOVERY-EN.md#scheduled-backups). |
| Manifest or signature fails | Signer workflow, source ref, source SHA, trusted time, exact download. | Keep the received bytes. Obtain the reviewed release separately and require the original digest and valid attestation. |
| Doctor lacks ML-DSA or SLH-DSA | Actual OpenSSL executable, default provider, library binding and service PATH. | Use an approved side-by-side runtime. Repeat doctor as the service user. Preserve the system runtime. |
| Staging reports conflicting configuration | Role, chain, topology, CA and existing bytes. | Review the difference with enrollment authority. Use a fresh stage; leave the active signer alone. |
| systemctl reports no manager | Check the authorized host’s PID 1 and system bus. | Stage without privilege and pass the validated files to the local system administrator. |
| Peers cannot connect | Enrolled source address, CA and role certificate, firewall, clock, direct route. | Correct the enrolled path. Require authenticated peer status and a certified tip before changing admission. |
| Poll succeeds while the tip stalls | Pending accepted work, quorum and independent head. | Diagnose a quiet network separately from an unavailable quorum; compare healthy peer and observer receipts. |
| Missing witness or stale checkpoint | Enrolled policy, time, height, last protected anchor. | Request fresh signed fragments. Preserve any conflicting material and resume on the authorized quorum. |
| Disk, inode or backup alarm | Disk headroom, timer, archive permissions and off-site copy. | Add approved capacity, restore to a fresh destination and compare terminal commitments. |

For routine public issues include release, OS/architecture, provider versions, command, timestamp, expected/actual public result and reproduction. Use the repository security contact for a potentially sensitive finding. Independent operators can submit a signed review in issue #13 that identifies the release actually reviewed. Keep secrets, customer records, detailed private topology and wallet material out of reports. [Security reporting](../../SECURITY.md) · [Independent operator docket](https://github.com/MontrealAI/CRYPTOGENESIS/issues/13)

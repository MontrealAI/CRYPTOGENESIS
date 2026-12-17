# Private qualification evidence · Résultats privés

**Debian 13 amd64, one software laboratory.** No Ubuntu host access, device observation, public endpoint, funding, independent operators or physical outage. Three disposable TEST histories have separate identities. Never add their heights together. No signing profile, backup, token, host address or live configuration is included.

[Operating scope](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7793802711) · [#205](https://github.com/MontrealAI/CRYPTOGENESIS/pull/205) · [Base](https://github.com/MontrealAI/CRYPTOGENESIS/commit/78e11f6ca62038bc95305d00e5ca8537a228b000) · [First rehearsal](https://github.com/MontrealAI/CRYPTOGENESIS/commit/1941e825e21c60639016769c9f25ece9f209260e) · [Build and repeat](README.md)

| Run | Observed | Independent cold replay |
| --- | --- | --- |
| Released Debian runtime with the merged overlap overlay | Six existing admission tests passed. Three simultaneous 100 TEST claims, payments of 5, 6 and 7 plus fee 9. Each of six retries returned the known ID. Three journals sealed at block 7 with no pending request. | 29 objects, 84 / 85 / 86 TEST |
| Passage with one in-memory route authority | Two separate wallets, one visitor origin, EN and FR. Claim 100 each, send 7 and 5, verify both. Stop signers at 5, verify prior payment in French, refuse new turn, resume, restore encrypted backup at 84, verify identical receipt and send 5 plus 9. Block 6 cutoff refused a reservation. The release request for a spent turn also got 503 at the cap. The successor allows release without granting a turn. | 25 objects, 70 / 86 TEST |
| Passage with persistent local route state | Same payment sequence on a fresh identity. Both HTTPS fronts and the shared admission application closed before sealing at block 5. Reopened both fronts and the admission application, verified the same trust digest and historical payment with zero signers, refused a new turn with HTTP 503. All three seats reopened their own journals at 5. Restored an empty browser from the backup, compared the same account and receipt, then paid again. Directory version 4 before shutdown and 7 after the final payment. Operator pause at 6 hid the balance and refused intake. Both sealed boundaries had zero pending. | 25 objects, 70 / 86 TEST |

Each replay used the published kit and [narrow native audit](../../overlap/audit.py) to collect the stopped public graph, then re-executed that copy without signing. The two outputs matched byte for byte in each run. The audit is a separate process on this machine. Its printed hashes below identify the observed runs. New identities yield different transaction IDs and digests.

| Input or output | SHA-256 |
| --- | --- |
| Published SHA256SUMS, all five release downloads checked | `440958b63e6bb876e781b509960879afeda3e4968e8db0579c24b91fdedb292c` |
| #205 relay | `dcd9c81c7630aab6bb439422674c4a6d80af6a9aab54e54054cc5b8993ddf754` |
| FRONTS.json | `7c11d67c09ebc2dcb4426d8d449686de4639af4e173b72ad0db54cd0b7cda3f1` |
| Passage manifest, exact rebuild | `d9d0d2f97e43f2507b5388eea283be71fb0f62e5af449104a6d5846599687348` |
| Staged INVENTORY, 39 files | `e54a2c822a0a9d88dd69839bd6084a44c605d3901f5f641bee69f42c72ed53fd` |
| Three-wallet audit | `7dbf230547469af5df6664839e8c5abe8e8e1af064a565ebdb5dfd28723da8dc` |
| First Passage audit | `febad18f2985634e9af20364a9c7954033177a3b7410d97f4b56f80814c6a469` |
| Persistent relay audit | `b5f407ee840661ff7613a89bb1d4360fb4b50321462dde8bc1b0bef133be3d2f` |

## What was bounded

The shared inbox has one exclusive owner and one pending offer. The original 75-second reservation expires. The added policy limits each rolling 10 seconds to 32 turn operations and 12 submission attempts across the two fronts, and accepts only sponsorship at 100 plus 14 or a positive guest transfer with fee 9 on the selected chain. The private trial sets a persistent height ceiling of 12 and an 8 MiB index allowance per front. The existing front limits simultaneous handlers to 16 and posted data to the kit limit. Process-local rate counters reset on restart. These are private test controls. No proof of public fairness, sustained capacity, total disk safety or provider cost enforcement.

Nine focused tests passed on Python 3.12 and Debian Python 3.13. A separate check loaded the staged relay twice in fresh Debian Python 3.13 processes using a scratch layout and only the first public block. Same room, unchanged trust fingerprint, route versions 1 then 2, closed feed and HTTP 503 on both. The active wallet test used actual browser and signer processes and rebuilt the listener applications in the same harness. Directory renewal was accelerated with 120-second validity, renewing on demand after 30 seconds. No overnight interval was simulated. The service drop-in passed static systemd verification with the kit runner present in a test root. The actual computer, systemd service accounts, VM boot, unclean shutdown and real signed HTTPS route are untested.

## Parallel archive and network checks

- [mirror2](../archive_trial/mirror2.json) rebuilt through the pinned mesh1 → field1 → station1 → stream2 → beacon1 inputs. Exactly 87,999,392 bytes, SHA-256 `10b6cb0f5ea6da9858d3609f9959c2766398ee1cce10ced03e57f0f752074c1f`. All 8,576 entries checked in a disposable author-side review installation. Nine refusal controls passed using a dummy message. No distribution signature or independent package approval.
- [Separate 11-block challenge](../quorum/challenge/README.md) re-executed on that installation. The native audit conserved 10,000 TEST. The local mirror checked 46 objects, 7,249,097 bytes. The source-off restart, recovery from a stopped copy, two repairs and traffic refusal passed. The low-space test used an injected condition. No physical outage or independent site.
- [Operational signing request](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7793472694) and [field dependencies](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7787930616) remain separate. The original fixed trio stops when a required seat disappears. The synthetic alternate voting sets do not assign seats or confer authority.

**Essais locaux uniquement.** La restauration et la relecture ont réussi sur un seul ordinateur. La vérification sur la machine retenue, le redémarrage réel, le retour le lendemain et les essais indépendants demeurent à faire. Aucun accès public.

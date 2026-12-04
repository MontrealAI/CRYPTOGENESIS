# CIVILIZATION 100T Ω — one-shot quorum cutover laboratory

**PASS_ONE_SHOT_QUORUM_LAB_ONLY**, local test. Depends on #42 and #43. No changes to RC.8 consensus, production wallets, or financial authority.

The single-domain SQLite fence in #43 has a critical rollback assumption. This experiment tests a prospective additional witness layer. Each of four or seven enrolled witness identities uses its own durable SQLite vote lock, two real PQ signature families, and an exact domain/epoch slot. The signed vote binds the enrolled committee policy, candidate, and resulting authenticated root. Witnesses recompute the existing signed split proposal; authority keys and quorum size cannot be substituted. In this laboratory the parent is an authenticated opening state, not a general live domain.

Two different, properly role-authorized splits of the same parent compete. With n=3f+1, q=2f+1 and at most f equivocating witnesses, the scripted trial obtains one quorum and refuses the competing q-1 certificate. All 27 and 243 possible ternary honest-lock assignments (none/A/B) are enumerated for the two rosters, assuming the f Byzantine witnesses sign both. No conflicting certificate is possible under those assumptions. Some assignments halt safely; this is intentionally not a view-change/liveness protocol. This is an algebraic safety result for one slot and a two-candidate model, not a proof of native BFT.

A real process exits before commit and another exits after commit. Durable retries and conflicting vote refusals are checked. Nine negative controls per roster cover insufficient votes, conflicting lock, altered candidate, missing signature family, substituted authority, and weakened quorum. The adverse test intentionally restores an additional honest witness's pre-vote database; using the same test key, it obtains the conflicting certificate. This exceeds f equivocators and is a genuine counterexample to an unconditional rollback-resistance claim. Both signed certificate bundles are publicly replayable.

Both test cases model 100T logical toy holders, not live enrolled wallets or actual sentient beings. Four/seven witness stores run on a single host under common administration. They do not establish independent fault domains, network timing, independent owner authorization, native SOV finality, machine-speed execution or new consensus. No actual native split activation occurs.

| Seats | Quorum | Enumerated lock assignments | Negative controls | Public evidence including counterexample |
|---:|---:|---:|---:|---:|
| 4 | 3 | 27 | 9 | 411,048 bytes |
| 7 | 5 | 243 | 9 | 530,287 bytes |

Local observed 4.39 seconds and 105,148 KiB peak RSS (single producer run, Linux CPython 3.13.5 and OpenSSL 3.5.5, excludes separate public replay time). No large archives or GPU required. Each receipt is capped at 1 MiB, an experimental packet budget, not a population limit. Original local evidence digests and pins are in docs/evidence/quorum-cutover/local-results.json. Hosted replay regenerates fresh disposable keys. Historical local receipt bytes are not embedded in Git.

## Reproduce

```sh
python qualification/quorum_cutover.py --public /tmp/new-quorum-public
python qualification/quorum_cutover.py --verify RECEIPT POLICY_PIN ACCEPTED_ROOT
```

Obtain the expected pins through a separately trusted channel. CI derives pins under common administration. Verify the ordinary certificate and the intentional beyond-f conflict. Private keys and signing databases remain in temporary storage and are not uploaded.

## Native admission gates

1. Implement distributed parent freeze and child activation with owner authorization and certified current state, escrow, nonce, contract and obligation roots; no overlap of spending rights. Qualify stale-parent and stale-child rejection with actual native peers.
2. Establish independently administered, monotonic recovery/custody and non-equivocation. A rolled-back key counts toward the Byzantine budget. Never claim safe recovery from a stale anchor alone.
3. Specify and verify safe reconfiguration, nested cutovers, merge, view changes, delayed and duplicated messages, crash recovery and conditional liveness. Independent domain progression must not depend on synchronous global consensus across astronomical distances.
4. Measure dense, heterogeneous workloads and real resource cost; compare with established authenticated maps, sharding and consensus alternatives. Do not extrapolate a uniform sparse toy-state benchmark to sustained 100T-user throughput.
5. Preserve prior certified histories, keep the research valueless, and qualify protocol evolution independently before integration or financial activation.

## Français

Laboratoire de transfert d'autorité à quorum, avec signatures post-quantiques réelles et verrous de vote persistants. Les deux populations logiques sont simulées. Le test montre aussi qu'une restauration fautive dépassant le budget byzantin permet deux certificats incompatibles. Il ne s'agit ni d'un consensus natif qualifié ni d'une preuve de disponibilité. La reprise monotone indépendante, les droits individuels et l'intégration native restent des exigences distinctes.

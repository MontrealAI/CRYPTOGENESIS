# RC5 TEST · Two networks and four retained histories

**Scope** — Linux replay on the installed Constitutional TEST wheel. These checks use [the joined guard and checkpoint source](https://github.com/MontrealAI/CRYPTOGENESIS/tree/169fafa50b254c6132cbfdf4ab0b215a9773b7d5). They do not exercise a live gateway or an original wallet. No public transfer or operating permission follows from a pass.

## Local results

| Scenario | Observed |
| --- | --- |
| Full outbox after reopening | 128 individually signed and previewed transfers from distinct senders. 43 ordinary copies, 43 temporary files, 42 two-name pairs. |
| Same account label and nonce, separate history | The second network certified its payment. The full network held further submissions. A wrong-chain envelope and receipt request were refused. |
| Explicit resolution | Removing one certified ordinary copy opened one slot. All 169 remaining file names, inodes, link counts, change times and contents matched. The removed payment could not be replayed. |
| Native replay | Two certificates on the four-seat history and one on the seven-seat history. Both histories conserved 10,000 TEST independently. The other signed capacity entries were not counted as settlements. |
| Previously built wallet histories | At H1, five later IDs per history had no receipt. At H6, all 24 matched native inclusion on the expected history. All 32 local file names and their inodes, change times and contents were unchanged. Zero submissions and zero gateway lookups. |

The four archives cover transfers, sponsored registration, key rotation, recovery policy and recovery. The first Intel attempt contributed a separate diagnostic history. It is excluded from the count of successful platform builds. The local check consumes the public fixture data, not the platform executables.

## Delayed receipt controls

A separate Node test exercises the patched wallet script with a minimal simulated page and deferred replies. In English and French, it ignores a late certificate after either a new selection or a manual edit. A fresh receipt permits one explicit removal bound to the exact ID and network. This test makes no browser-layout claim. The [separate Chromium job](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/52054652360/job/160953497008) checks the joined code and its desktop preview.

## Reproduce

Use the isolated environment in [RECOVERY.md](RECOVERY.md) and run from this directory. The [installed wheel](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/52046684398) has SHA-256 `dc740950a2ef6c606044b13aeca1a5591d414716cc8de8f9b132ce61b30eb825`. Preserve the exact outer ZIPs from GitHub Actions. An extracted or repacked file will fail the digest check. These artifacts have a retention period.

| History source | Original ZIP name for the check |
| --- | --- |
| [macOS Arm64](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/52046684187/artifacts/17950971963) | `a17950971963.zip` |
| [macOS Intel, attempt 2](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/52046684086/artifacts/17952931896) | `a17952931896.zip` |
| [Windows x64](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/52046684128/artifacts/17950647544) | `a17950647544.zip` |
| [macOS Intel, diagnostics only](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/52046684086/artifacts/17951328721) | `a17951328721.zip` |

```sh
set -eu
ulimit -c 0
unset PYTHONPATH
"$py" -Bu check_capacity.py
"$py" -Bu check_retained.py "$ARTIFACT_DIRECTORY"
```

Run `node check_async.mjs "$work/preview/cryptogenesis/wallet_web"` after applying the preview patch in the scratch copy. The two Python checks above do not need Playwright. Both use disposable storage. The retained-history test verifies original artifact digests, the source commit, the H1 witness checkpoint at historical issuance and the complete native replay through H6. Its local trust boundary is the pinned public test material.

## Français · Portée des essais

La file contenait 128 paiements signés par des comptes distincts. Une seule place a été libérée après vérification et retrait explicite d’une copie ordinaire. Les 169 autres noms de fichiers ont été préservés. Le second réseau a pu certifier son propre paiement malgré un identifiant de compte et un numéro de séquence identiques. Chaque réseau a conservé ses 10 000 TEST.

Les quatre historiques ont été relus sous Linux. Les 24 reçus correspondent aux blocs attendus. Un historique provient du diagnostic du premier essai Intel. Aucun accès au portefeuille d’origine, aucun versement Community et aucune mise en service.

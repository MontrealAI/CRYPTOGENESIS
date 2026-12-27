# RC5 · Recovery across ten TEST histories

**Scope** · Read-only, closed historical data, no credentials or network services during verification. All seven input ZIPs are public GitHub Actions evidence at [d37e36e](https://github.com/MontrealAI/CRYPTOGENESIS/commit/d37e36e4130af21227073d7869d2114cdccaa4ed). The Intel archive is from the failed first mnemonic run. Its completed six-block desktop journey remains independently checkable. It cannot qualify the failed step.

## Results

[Local replay](replay.py) with the verified TEST distribution confirmed 120 distinct operations in 120 native blocks. Each observer retained its first verified block. It then received a foreign third seal from each of the other nine histories after the correct second seal. All 90 substitutions failed. Withholding the final seal in each archive and offering an incorrect final tip caused 20 more refusals. Each refusal left the original state commitment, compact index, height and callback count unchanged. Restoring the correct inputs produced the exact original blocks in order. Repeating the completed read delivered zero additional callbacks.

The exercise tests a failed read and subsequent recovery within the same observer. It does not establish that a live filesystem survived a power loss or that physically independent operators hold the keys.

| Public record | Artifact | Verified heights |
| --- | --- | --- |
| [Four validators](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/52046684122/artifacts/17951399869) | 17951399869 | 14 standard + 14 sustained |
| [Seven validators](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/52046684122/artifacts/17952376028) | 17952376028 | 14 standard + 14 sustained |
| [Mac ARM](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/52046684187/artifacts/17950971963) | 17950971963 | 6 |
| [Mac Intel diagnostics](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/52046684086/artifacts/17951328721) | 17951328721 | 6 |
| [Windows](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/52046684128/artifacts/17950647544) | 17950647544 | 6 |
| [Bound and portable browsers](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/52046684397/artifacts/17951340888) | 17951340888 | 15 + 15 |
| [LIGHT handoff](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/52046683973/artifacts/17951052384) | 17951052384 | 16 |

## Reproduce

Use the [verified receiver procedure](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/52046684398/job/160931864028) and the installed `cryptogenesis_omega_constitutional_test-8.8.8rc5` distribution with SHA-256 `dc740950a2ef6c606044b13aeca1a5591d414716cc8de8f9b132ce61b30eb825`. The original ZIPs are temporary and may expire. Keep their original bytes. The script checks the retained SHA-256 values before reading any member. Do not repackage the inputs or infer freshness from a historical signature.

The optional retrieval step uses read access to GitHub Actions with GitHub CLI. Skip it when the seven ZIPs are already saved. No credentials go into the replay.

```sh
set -eu
umask 077
inputs="$(mktemp -d)"
for id in 17951399869 17952376028 17950971963 17951328721 17950647544 17951340888 17951052384
do
  gh api "repos/MontrealAI/CRYPTOGENESIS/actions/artifacts/$id/zip" > "$inputs/a$id.zip"
done
```

With the approved local OpenSSL provider configured, run the installed interpreter from this directory.

```sh
python -IB replay.py "$inputs"
```

## Other review results

- [Interrupted outbox](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/52048718720) · 16 forced exits, eight hidden-only IDs, eight alias pairs, eight matched receipts, eight unresolved transfers and 23 refusal cases. The offline reader never dispatches.
- [Candidate desktop warning](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/52050813274) · Separate source. EN/FR Chromium, stale tab, five abnormal inputs, intact originals and 17 existing wallet checks. The [first run](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/52050682704) exposed a portability fixture that selected the memory provider for the CLI baseline. The correction scoped that environment variable to the browser test.
- [Asynchronous recovery](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/52050144681) · 29 public blocks across three TEST domains. The smallest forward extension was checked over all 1,170 observations and the native result agreed in all 7,020 input orders.
- [Release gates](https://github.com/MontrealAI/CRYPTOGENESIS/pull/384/checks) · Only the exact integrated source can qualify. Review branches have no effect on deployed services. Preserve the original H5 receipt history and 25 TEST request under the [incident procedure](../browser_visitor_service/renewal_review/INCIDENT.md).

## Français

Dix historiques distincts ont confirmé 120 opérations. Les 90 substitutions de blocs étrangers, les dix lectures interrompues et les dix fins d’historique incorrectes ont toutes été refusées. L’état vérifié est resté intact. Après reprise, chaque bloc a été livré une seule fois. Les données proviennent d’essais jetables. Elles ne prouvent ni la reprise physique des serveurs ni l’indépendance de la garde.

Les correctifs proposés restent séparés de la version en qualification. Conservez le bloc 5 et la demande initiale de 25 TEST. Ne relancez aucun envoi et ne déduisez aucune autorisation de mise en service de cet essai.

# RC5 · Recovery across ten TEST histories

**Scope** · Read-only, closed historical data, no credentials or network services during verification. All seven input ZIPs are public GitHub Actions evidence at [d37e36e](https://github.com/MontrealAI/CRYPTOGENESIS/commit/d37e36e4130af21227073d7869d2114cdccaa4ed). The Intel archive is from the failed first mnemonic run. Its completed six-block desktop journey remains independently checkable. It cannot qualify the failed step. The [second Intel run](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/52046684086/job/160935643852) subsequently passed on the unchanged source with the original 25-second limit. Both Intel runs and the Apple Silicon run delivered the same macOS ZIP, SHA-256 `644eb6feaad9f01e17929477c5034d095ea7bb7b1be2adc2a9984b3367d67d74`. The Intel retry and Apple Silicon receipts each recorded two installations, three profiles, a recovered policy version of 2, a final spend and matching keyless replay at height 9. The ten-history trial below retains the initial input pins.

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

## Separate TEST of shared fee sponsorship

[The fee trial](cross_fee.py) is distinct from the read-only archive replay. It generates disposable TEST credentials and runs against [the separate adapter in #385](https://github.com/MontrealAI/CRYPTOGENESIS/tree/a072c8fa2760798da9fa2f5dc91970dc04e97a87/research/genesis_test/rc5_outbox_review). All requests go to an in-memory recording sink. Only an explicit test harness produces local certificates. No operator wallet, service or live network participates.

For each of four and seven validator fixtures, twelve fully signed transfers from twelve different senders used the same sponsor nonce. One reached the sink and lost its response. Eleven were held. After the race we tried the twelve again, then reversed sponsor and sender roles and switched the payer on the original intent. All 15 were refused on the named files and again on a new simulated interruption copy. The four-validator copy had only a temporary file. The seven-validator copy had both names linked. That made 60 additional refusals across both runs.

In each fixture a separate sender using a different sponsor succeeded. After certification, both original replies were recovered without new dispatch. Replay found 14 units at the recipient, 18 units in fees, two sponsor nonces advanced once each, and all 10,000 disposable units conserved. The native payment guard and the [desktop warning proposal](https://github.com/MontrealAI/CRYPTOGENESIS/commit/5297cede2cf8b0d703c025f6f1a446c8a62dbbf4) are separate experiments. The latter pauses the entire affected network in that local wallet. Combining both unchanged would mask the selective guard's ability to admit unrelated payments. No combined release is asserted.

Use a repository containing the reviewed #385 commit and a clean Linux interpreter with the installed RC5 wheel. From this directory, with Python assertions enabled and the approved provider configured, use the original public test inputs.

```sh
set -eu
umask 077
trial="$(mktemp -d)"
source_id=a072c8fa2760798da9fa2f5dc91970dc04e97a87
for f in guard.py test_guard.py
do
  git show "$source_id:research/genesis_test/rc5_outbox_review/$f" > "$trial/$f"
done
test "$(git hash-object "$trial/guard.py")" = ca9f7c287784d8d2dfe0bb77083341c48854786a
test "$(git hash-object "$trial/test_guard.py")" = 4350745c9198ec23832224d1f0c246ea96741c5c
cp cross_fee.py "$trial/"
unset PYTHONPATH PYTHONOPTIMIZE
python -Bu "$trial/cross_fee.py"
```

## Other review results

- [Interrupted outbox](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/52048718720) · 16 forced exits, eight hidden-only IDs, eight alias pairs, eight matched receipts, eight unresolved transfers and 23 refusal cases. The offline reader never dispatches.
- [Candidate desktop warning](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/52050813274) · Separate source. EN/FR Chromium, stale tab, five abnormal inputs, intact originals and 17 existing wallet checks. The [first run](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/52050682704) exposed a portability fixture that selected the memory provider for the CLI baseline. The correction scoped that environment variable to the browser test.
- [Asynchronous recovery](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/52050144681) · 29 public blocks across three TEST domains. The smallest forward extension was checked over all 1,170 observations and the native result agreed in all 7,020 input orders.
- [Release gates](https://github.com/MontrealAI/CRYPTOGENESIS/pull/384/checks) · Only the exact integrated source can qualify. Review branches have no effect on deployed services. Preserve the original H5 receipt history and 25 TEST request under the [incident procedure](../browser_visitor_service/renewal_review/INCIDENT.md).

## Français

Dix historiques distincts ont confirmé 120 opérations. Les 90 substitutions de blocs étrangers, les dix lectures interrompues et les dix fins d’historique incorrectes ont toutes été refusées. L’état vérifié est resté intact. Après reprise, chaque bloc a été livré une seule fois. Les données proviennent d’essais jetables. Elles ne prouvent ni la reprise physique des serveurs ni l’indépendance de la garde.

Le deuxième essai Intel a réussi avec le délai initial. Pour chaque groupe de quatre ou sept validateurs, un seul des douze envois concurrents a utilisé le numéro du même payeur de frais. Les 60 nouvelles tentatives en conflit ont été bloquées. Un paiement indépendant a réussi dans chaque groupe. Ces essais ne démontrent pas une intégration des deux propositions.

Les correctifs proposés restent séparés de la version en qualification. Conservez le bloc 5 et la demande initiale de 25 TEST. Ne relancez aucun envoi et ne déduisez aucune autorisation de mise en service de cet essai.

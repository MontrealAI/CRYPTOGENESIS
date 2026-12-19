# Original v3.3.3 · operator staging check

Decision [#184](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7850839833). Inspect a clean, read-only copy of the candidate directory from the private #269 evidence bundle. This check never imports candidate code. Verify the checker and evidence through an independently trusted channel first. Run outside the candidate directory on Linux with the exact #269 Python executable.

```sh
python3 -ISB inspect_candidate.py "$CANDIDATE"
```

Expect 800 pinned files plus runtime.json, 770 original modules and both authority flags false. A different interpreter, file, symlink or extra file must stop inspection. Keep operator state outside this directory. Never regenerate the reference lock on the target. Optional offline negative checks use a temporary copy.

```sh
python3 -ISB test_inspection.py "$CANDIDATE"
```

This checks staged content only. A matching report is identical on every matching machine. It cannot prove execution, remote identity, independent control or custody. Do not use the disposable service or fixture keys for Community TEST.

For each independent operator obtain a separately authenticated commitment binding role, failure domain, challenge, report digest, public key control, signing isolation, backup and succession procedure. Keep private topology and recovery material off GitHub. Require independent review of each host's loaded runtime, effective configuration, adapter boundaries, retained vote journal and recovery after reboot before counting that seat. The #269 runtime pin excludes a live roster and network configuration. Never substitute the rehearsal Genesis. No authority to sign, initialize or publish.

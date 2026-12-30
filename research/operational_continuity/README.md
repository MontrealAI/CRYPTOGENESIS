# RC9 installation and replay • Isolated TEST

**R3.13 archive** · Use the [matching checkout](https://github.com/MontrealAI/CRYPTOGENESIS/tree/ed00b26f995daaf4a83840c049aa4c59672fec85/research/operational_sovereignty) for historical replay. [Current isolated installation guide · Guide actuel](../operational_sovereignty/installation/README.md). Pour reproduire R3.13, utiliser la version historique liée ci-dessus.

**Research only · HOLD.** Use fresh disposable directories. Keep private review files, transcripts and case registers outside Git and hosted workflows. Only the two published valueless packages are inputs. No stored wallet, user credential, cloud account, existing chain or controller is used. No transaction submission is available.

## What is measured

1. The unaltered NODE and WALLET archives contain the same RC9 Python wheel. The NODE kit also carries its historical register covering 158 clauses and ten schedules. `installed.py legacy` pins both archives, verifies all internal checksums, installs each wheel in a fresh directory without dependency or network access and checks the installed runtime files. It runs the original TEST experiment from #432. At H9 the old TEST handler accepts a holder-only reserve mandate expansion for preview. No expansion is certified.
2. Two fresh containment installs prevent the legacy TEST method from setting a replacement mandate. That method cannot carry the missing independent approvals. Revocation remains available. One assertion in the pinned #432 exercise now requires the specific refusal and an unchanged state. The other 42 observations retain their dispositions. This conservative fix holds all legacy replacements. It grants no new rights and changes no distributed bytes or existing history.
3. The private successor experiment stages the exact four instruments and six registers alongside each disposable install, matches the SHA-256 commitments, all 210 canonical clauses, 32 schedules, 144 cases, 2,709 clause links and 357 schedule links. Every disposition remains HOLD. The installed operating extension uses the same rules module as the interface. Its positive path exercises exact new authorizations only on new isolated TEST origins. The legacy register is preserved.
4. Each installation issues a different history. A clean opposite-package installation replays it. The separate OpenSSL reader verifies origin, both signature families, certified parent chain, terminal pin, receipts, state roots, roster and key changes, signer tallies, integer accounting, claim continuity and selected authority effects. The native replay checks the policy semantics. The independent audit checks threshold groups in the signed record, without claiming to adjudicate eligibility or independently derive every rule. It cannot establish actual operator independence or the truth of external findings.

**Limits.** These are private research modules installed alongside the pinned wheels. Neither stock application gains this functionality. Browser bundles, derived validator admission, financial release parity, standing field service, device accessibility, external law, real identity and custody remain unqualified here. A shadow comparison is valueless. Neither engine executes general contract logic in this exercise. Timings are local elapsed observations and notice time is simulated. Key operations count signed records rather than measured human prompts.

## Reproduce in a private working directory

Use Linux x86-64 with Python 3.12, pip, Node 24, OpenSSL 3.5 and libsodium. Set the following paths to authenticated copies. No code downloads files.

- `QC` is this directory.
- `KITS` points to `docs/test-y/downloads` in the repository.
- `PARITY` points to `research/parity` at `1ea855c99056c49f80be6855d9f9728dacbfb8b3`.
- `READER` points to `research/progressive_delegation/reader.py` at `d1920a88ebf90baaa489b97a3618be34fa353ff4`.
- `MODEL` contains the matching model.py, exercise.py, decision.cjs and rules.js.
- `SOURCE` contains the private R3.13 manifest, instruments and registers.

```sh
umask 077
BOX="$(mktemp -d)"
python3 -IB "$QC/test_installed.py" -v
python3 -IB "$QC/installed.py" legacy "$KITS" "$BOX/legacy" --parity "$PARITY"
python3 -IB "$QC/installed.py" issue "$KITS" "$BOX/run" --source "$SOURCE" --engine "$MODEL"
cat "$BOX/run/constitutional-test-pin.json" "$BOX/run/inert-comparison-test-pin.json" | sha256sum
```

Retain the printed digest independently as PIN. Authenticate it before use. The issue process uses throwaway credentials under one administration. It only exports public verification records. A retained review run can be checked without issuing new histories. Copy the two pin files, both profile directories and the two issue reports into a new receiving directory as BOX/run. Do not copy existing replay reports to that directory.

```sh
python3 -IB "$QC/installed.py" replay "$KITS" "$BOX/run" --source "$SOURCE" --engine "$MODEL"
python3 -IB "$QC/compare.py" "$READER" "$BOX/run" "$PIN" "$BOX/audited"
```

The keyless replay must reject an unrelated source manifest. Any mismatch in the reviewed source, authority generation, profile, key sequence, signed effects, pin or exact replay holds the corresponding claim. Uncertified refusals are local observations. A fresh exercise creates different keys, pins and elapsed times.

## Français • Vérifier sans signer

**Expérience isolée, sans valeur. Décision en attente.** Les deux paquets RC9 partagent la même roue Python. Le registre historique du nœud couvre 158 clauses et dix annexes. En installation jetable, la correction refuse le remplacement d’un mandat par la voie historique, faute de preuve des autorisations indépendantes. La révocation demeure possible. Les versions publiées et les historiques existants restent intacts.

Vérifier l’origine des paquets, du lecteur et du moteur. Garder les quatre textes privés et les six registres hors du dépôt. Pour une nouvelle expérience, suivre le premier bloc de commandes et conserver séparément l’empreinte affichée. Pour vérifier un essai antérieur sans clé, placer les deux dossiers d’historique, les deux fichiers de contrôle et les deux rapports de création dans un dossier neuf `BOX/run`. Authentifier l’empreinte `PIN`, puis exécuter le deuxième bloc. Chaque paquet installé à neuf rejoue l’historique de l’autre. Comparer le résultat aux reçus et au contrôle OpenSSL indépendant.

La révision proposée contient 210 clauses, 32 annexes d’assurance et 144 cas en attente. La relecture vérifie les écritures et la conservation des montants. Les signatures sont authentiques dans l’essai, les rôles sont simulés sous une seule administration. Aucun constat sur une personne réelle, une garde indépendante, une adoption, une exploitation publique ou une autorisation financière ne peut en découler.

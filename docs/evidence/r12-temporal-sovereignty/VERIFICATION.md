# R12 reproduction and verification

The signed fixtures use disposable test accounts and a valueless token. The producer and reviewers ran under common administration. Verify a checkpoint received independently before trusting an archive supplied by a third party. Separately retained checkpoint commitments are under anchors/ and identified with the PR evidence.

## Verify the archive and exact code

~~~sh
unzip SOVEREIGN_R12_PORTABILITY_AND_CERTIFIED_TIME.zip -d sovereign-r12
cd sovereign-r12
sha256sum -c SHA256SUMS
~~~

The portable Git bundle contains both original research changes and requires the PR #63 commit 6d362c7ab53aff466230e085f240e6c76c8c19b2. Fetch that base in your CRYPTOGENESIS checkout, verify the bundle and check out its candidate branch. Public and local commit metadata differ. The exact corresponding Git trees are listed in source/. The recorded V4 experiment ran on tree e6c8d637e51f876bf2cbd2cf704eb440ff186c9e. The source enrollment correction is a separate verification revision.

~~~sh
git -C ../CRYPTOGENESIS bundle verify "$PWD/source/SOVEREIGN-R12-EXACT-SOURCE.bundle"
git -C ../CRYPTOGENESIS fetch "$PWD/source/SOVEREIGN-R12-EXACT-SOURCE.bundle" refs/heads/research/certified-prague-time-r12:refs/heads/verify-r12
git -C ../CRYPTOGENESIS rev-parse verify-r12^{tree}
~~~

## Cold installed replay

Use Python 3.12 or a supported later version, a libcrypto provider with ML-DSA-65 and SLH-DSA-SHA2-128f, and libsodium. The candidates have distinct wheel hashes even though their package versions match. Install them in separate clean targets. The supplied wheels are local research builds.

~~~sh
python3.12 -m venv .venv
. .venv/bin/activate
pip install -r source/prague-requirements.txt
pip install --no-deps --target "$PWD/install-v4" wheels/v4/*.whl
python -I -B temporal/qualification/verify-installed-time.py \
  --packages "$PWD/install-v4" --history "$PWD/temporal/history-v090" \
  --anchor-sha256 1c69ebad6b5a2cd0b225428e0424595411bdc867c773df0264fa77803017962e
~~~

The temporal verifier checks genesis and every certificate before making assertions about authenticated deadline receipts and terminal liabilities. Six original-window cases inspect signed native EVM calls. The scenario advances the certified fixture clock while retaining the original application rules. Inspect temporal/history-v090/header-times.json for each signed Unix second, native height and slot, and temporal/history-v090/reconciliation.json for the terminal accounting.

To cold-replay the latest recovery, use the same V4 installation and history-v1202 with its own retained anchor. Its two D + 1 transactions have distinct signed gas reservations and nonces at one certified timestamp. Their receipts deliberately have different outcomes.

~~~sh
python -I -B temporal/qualification/verify-installed-time.py \
  --packages "$PWD/install-v4" --history "$PWD/temporal/history-v1202" \
  --anchor-sha256 f0b03192fd5271e6919baa3dd41b942e76a0102c4af451bf66c23b4ba0838b60
~~~

For the current corrected candidate, the source-linked repair archive contains the corrected wheel and reproducible byte-identical h47 and h53 readback. Use that wheel in a clean environment with the same locked Prague dependencies. The follow-on verifier checks the separately retained full h92 ledger and both instances.

~~~sh
python -I -B temporal/qualification/verify-installed-supplement.py \
  "$PWD/temporal/history-v1202-follow-on" \
  c16671e8756c8c0e348b3614f21943aed0e159a10a398a3179e9136f2b23962c
~~~

For V3 install wheels/v3/*.whl into a separate target. The deployment receipt is proven from the block that retained it. The concluding checkpoint binds the surviving installed bytecode and terminal state.

~~~sh
pip install --no-deps --target "$PWD/install-v3" wheels/v3/*.whl
python -I -B installed-v3/verify-installed.py \
  --packages "$PWD/install-v3" --history "$PWD/portability/history-v090" \
  --anchor "$PWD/anchors/v3-original.json" --proof-output reproduced-v3-proofs.json
~~~

The independent verifier in independent/SOVEREIGN-INDEPENDENT-PORTABILITY-R12.zip covers earlier application histories and the retained NativeEscrow successor experiment. Comparator raw results are under portability/comparators/ and temporal/comparators/. The compact Geth opcode test and bounded clock oracle execute independently of the application observer.

## Reproduction en français

Décompressez l’archive, puis exécutez sha256sum -c SHA256SUMS. Obtenez les engagements de contrôle par un canal distinct avant de vous fier à une copie de l’historique. Vérifiez le bundle Git à partir du commit de base de la PR nº 63.

Installez Python et les dépendances Prague épinglées. Configurez une bibliothèque OpenSSL capable de vérifier ML-DSA-65 et SLH-DSA-SHA2-128f. Utilisez deux répertoires d’installation distincts pour les roues Python v3 et v4. Les commandes ci-dessus vérifient toutes les certifications du journal, les secondes signées, les échéances et les sommes restantes, sans clé privée.

Le temps certifié avance de manière déterministe dans le banc d’essai accéléré. Une campagne d’une journée réelle, la mise en service indépendante et les vérifications de chaque plateforme publiée exigent leurs propres preuves.

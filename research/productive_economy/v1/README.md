# ALPHA GENESIS FLYWHEEL Ω × SOVEREIGN Ω

## The first productive economy · La première économie productive

A real internal delivery, an isolated payment experiment and a separate economic test. Read [opportunity selection](opportunities.md), [costs and incentives](economics/README.md), [the 42-height reconstruction](reconciled.json), [delivery verification](verification.json) and [the historical replay](historical.md). The dashboards read these results. No wallet connects to this folder.

**Decision.** Keep the offline recovery tool. Decline commercial rollout at the tested base assumptions. Nothing here authorizes spending, supply changes, a launch, transfer of external rights or work on behalf of a customer. All three service principals and all security roles used disposable credentials in one administrative environment. Reviewer code was written independently of the producer. The sponsor and arbitral decisions are native TEST actions under common administration. No unaffiliated economic principal signed.

**Décision.** Conserver l’outil de récupération hors ligne. Renoncer à la commercialisation selon les hypothèses de référence. Un même exploitant administrait les comptes d’essai, y compris ceux chargés de l’examen. Les contrôles techniques sont distincts. Aucune vente à un tiers, aucun transfert de droits réels ni aucune rentabilité commerciale ne sont établis.

### Restore a single record in your browser

Open **Restore-H15.html** from the release or alongside the public reader. Keep both standalone HTML files together. Select the affected range and provide the other extracted records from that range. The browser checks each expected name, size and SHA-256 locally, then offers the recovered record for download if exactly one is missing or damaged. Verify the chain independently before relying on it. The application embeds all three recovery shards. To rebuild it after restore, use `python3 -B companion/build.py` and compare the generated file with the release. The browser test uses Python Playwright.

**Récupération locale.** Ouvrez **Restore-H15.html**, choisissez la tranche et sélectionnez les fichiers extraits qui restent dans cette tranche. Si un seul fichier manque ou a été endommagé, le navigateur permet d’enregistrer sa copie reconstituée. Aucune donnée ne quitte l’appareil. La vérification des signatures demeure une étape distincte.

### Use the delivery

In the published research directory, download the adjacent Pages file Evidence.zip if you do not have a full checkout. In the complete offline release the original records and all signed receipts are already present. Run the commands from this directory. Use a new output directory for every write.

```sh
python3 -B operate.py restore
python3 -B review.py H05 run/H05/records.tar.xz
python3 -B repair_review.py H05 run/H05/repair.xor
python3 -B operate.py inspect
python3 -B operate.py study
```

Use Python 3.12 with assertions enabled and Node 24.24 with ML-DSA and SLH-DSA for inspect. Restore validates the release archive before reading it and reassembles the inventory if absent. Review each range before extraction. The three ranges cover Genesis and heights 1–5, 6–10 and 11–15. Each later range relies on its predecessors. For a single lost or corrupt file in an extracted range, run `python3 -B pack.py H10 /path/to/remaining/new-or-old-files /path/to/fresh-output --repair run/H10/repair.xor`. Only the expected names are read. Compare all identities again. A second loss requires another original or a trusted backup. Preserve the shard separately. It cannot restore a destroyed compressed archive. Prefer ordinary retrieval if always online. For 28 of 31 records that uses fewer bytes.

**Mode d’emploi.** Exécutez les commandes dans le répertoire de l’étude. Vérifiez d’abord le lot H05, puis les lots H10 et H15. Gardez les fichiers de réparation à part. Pour restaurer un fichier manquant ou altéré, indiquez le lot, le dossier des originaux restants et un nouveau dossier de sortie. S’il manque deux fichiers dans le même lot, récupérez d’abord un des originaux. La vérification du contenu et la vérification du règlement sont deux opérations distinctes.

### Reproduce native settlement

The operating system tested was Linux x86-64 with OpenSSL 3.5.10, libsodium, libseccomp and Python 3.12.16. Use a clean environment with the approved Wasmtime 51.0.0 Linux x86-64 wheel. Its SHA-256 is cb4a48bae3de3c0ca99a67e05debbe4bfe48bea7f25ac71ee42fb3fd681ef93c. Install the wheel in the active virtual environment. The isolated worker ignores PYTHONPATH for Wasmtime. Choose a local disk with low startup latency. The original worker deadline and isolation apply.

The complete release includes the exact needed source subset next to this directory. For a repository checkout use the two explicit roots below. A launch requires no network once sources and dependencies are local.

```sh
# S points to MontrealAI/CRYPTOGENESIS at e182f87cda44834c68e74d972fd1a9135703f575
# F points to MontrealAI/AGI-Alpha-Invention-Flywheel-Lab at ee2d08580578eef0b6042d8393e8376df99952f6
# Select the installed OpenSSL 3.5 runtime on this Linux host.
export CRYPTOGENESIS_BUNDLED_LIBCRYPTO=/lib/x86_64-linux-gnu/libcrypto.so.3
python3 -B operate.py replay --sovereign "$S" --flywheel "$F"
python3 -B operate.py new-test --sovereign "$S" --flywheel "$F" --output "$PWD/fresh-test"
```

With the bundled roots omit both source flags. Replay validates the dependency inventory, authenticates all seals, recomputes all balances independently and compares both verification reports. The original pin file has SHA-256 `6a33879eeb190b6b80e3ce59b5d631a5fb2a36619271b4f311796c5ef5e9e8b2`. Compare with the release record obtained independently before trusting the package. The manifest proves byte identity relative to its anchor. It does not establish a trusted publisher by itself.

New-test creates an isolated origin. It has no online signing option, enrollment interface or operational controller. Its random identities, roots, order salts and timings must differ. Compare amounts, height order, proof checks and delivered bytes. Keep failed prefixes separately. Never resume a private account from these records. Record the new checkpoint independently as soon as it prints. If verification times out after a complete new-test, keep the failure and run `python3 -B operate.py replay --input "$PWD/fresh-test" --pin "$FRESH_PIN"` with the same source roots. Without those two options replay checks the original history. A partial history has no terminal pin. No key is written. A stopped producer with lost ephemeral credentials cannot continue signing. A fully persistent, independently fenced service remains unqualified.

**Relecture.** La commande replay vérifie les preuves publiques sans clé privée. La commande new-test crée une origine de recherche distincte avec des identités éphémères. Ne confondez jamais cette origine avec TEST-Y. Les identifiants et les signatures changent à chaque exécution. En cas de perte de confirmation, recherchez la transaction d’origine avant toute nouvelle tentative. Aucun TEST ne donne droit à des SOV.

### Participant and Founder guide

1. Identify the beneficiary and the ordinary alternative. Inspect work.json, both acceptance policies and terms.json. Check committed software, inventory, role separation, costs and disposal rights before commissioning. No commercial mandate is present.
2. Commission only against the current head. H1 escrows 2,000. H2 carries the actual Flywheel sponsor-bound handoff. H3 attests the independent restoration checks. H4 records beneficiary acceptance. H5 settles once. H6 registers the qualified asset. A replay at H6 refuses the expired packet.
3. H8 and H21 acquire two nonexclusive TEST operating rights. The issuer retains the module. H10 and H23 allocate 3,500 each from different certified purchases. Both deduct the sale-specific obligations first. H11–13 and H24–26 grant one submission, use it and revoke it. The combined ceiling is 9 each, including 3 for revocation. The agent never gains wallet title. Only the bound reviewer and sponsor can complete approval and acceptance. H16 and H29 settle the successor Jobs. H17–19 restore the owner credentials and replace a validator.
4. H30–42 are adverse fixtures. An atomic milestone pair remains reserved until cancellation and refund. An adverse review survives dispute. Withheld acceptance expires without payment. Reviewers may still face strategic refusal. Inspect the exact height, actor, original transaction, Job, proof, liability and recipient in reconciled.json. A recorded failure reason from the controller is weaker evidence than a certified state change.
5. Before any live order, verify the true controllers, authority, voluntary price, appropriate rights, independent review financing, buyer acceptance, reserve and collections. No party has been contacted. The one decision worth bringing to the Founder is whether to invite one actual operator with intermittent access to propose a funded restoration trial against the operator’s cheapest complete alternative. Require a separate quote, explicit rights, acceptance period, remedy and cost ceiling. Stop if offline continuity is unnecessary or the net benefit is nonpositive.

**Pour la présidence.** La seule décision commerciale proposée consiste à autoriser, le moment venu, une invitation à un exploitant qui doit rétablir des données sans réseau. Comparer une mise à jour complète à sa meilleure solution actuelle. Fixer par écrit le prix, les droits, le financement de la vérification, les délais et les recours. Aucun engagement n’a été pris. Conserver le mécanisme interne si le gain après tous les coûts ne justifie pas une vente.

### Limits of the evidence

The seller opened with 3 and ended with 6,430 TEST. Of that, 700 represents assumed complete-cost allowances and 400 remains reserved for possible refunds. Those are explicit constraints in the controller and reconciliation, not separate encrypted custody. The remaining 5,330 includes the original 3. The 5,327 increase is conditional TEST liquidity only. Of this, 3,330 comes from the two licences after all seller fees attributable to those sales and the successor acceptances. Across every account 240,547 is conserved. The separate historical ledger contains 10^18 TEST atoms. There is no exchange rate, roll-over or test-to-production conversion.

The programme used the native strict valueless profile. Sponsor-bound Jobs, economic delegation and licence-funded successor allocations require explicit TEST enrollment. The module executes right management in Wasm. Pack construction is off chain. R3.18, all five allocations, 163 operational holds, prior research deficits and the founding release remain untouched. No production parity or independent administration is claimed.

Use [the full event index](reconciled.json), [bounded mechanisms](economics/register.csv), [assumptions](economics/design.md) and [capacity scenarios](economics/scaling.json). Time billed by the host, inference, real wages, power, distribution and commercial acquisition costs were unavailable. The recorded successful cycle took 244.434 seconds, including checks and failure cases. This is one host observation, unsuitable as a production throughput estimate. No verified external profit, general equilibrium, scalable customer acquisition or recursive self-improvement is established.

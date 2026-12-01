# EVOLUTION · Requalification of the independent proof checker

## English

Nanoda's upstream correction at 7aa17cf6d5aca6a298db935f5a317076db2d1e25 postdates the historical checker revision 0da9f98feadd3a0a2ef4b3dbcf52a298a6fef929. The original proof runs, published inventories and archives remain immutable. [Upstream change](https://github.com/ammkrn/nanoda_lib/pull/98) · [Original evidence](EVOLUTION-ARCHIVE.md)

The requalification harness pins both checker sources, Rust 1.91.1, Lean 4.34.1, lean4export, Comparator, Landrun, and the publisher's exact lattice source. It records executable and lockfile digests, each public input hash, process status, timings, resource logs, and an exact-source manifest. In the lattice jobs, Comparator prepares one solution export per partition, checks its trusted theorem interface and axiom policy, and passes the same export to both independent checkers. Both file digests must match. The existing Lean check remains in the comparison. In the consensus lane, both checkers must accept the same five-theorem export and independently reject both previously recorded controls for the expected reason. An aborted runner, sandbox failure or unresolved disagreement has no positive qualification verdict.

Both checker revisions accepted all five consensus targets, checked 1,783 declarations, and rejected both controls. The detached audit matched the regenerated consensus export to the original SHA-256 and found that the wrong-term checker messages identify the same failed assertion at different source lines. Both revisions also accepted all 63 machine-model targets on matching input bytes. The combined gate remains open for the other 322 statements and the fresh axiom inventory. [Durable receipt](../evidence/nanoda-requalification-progress.json) · [Detached consensus audit](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/46590196291)

The coverage contract requires 185, 137 and 63 unique lattice targets, five named consensus targets, and the exact original axiom scope. The archive checks do not rewrite historical evidence or authorize production changes. The workflow is triggered on the named requalification branches and can be run explicitly. [Lattice comparison and resources](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/46589205682) · [Consensus runs](https://github.com/MontrealAI/CRYPTOGENESIS/actions/workflows/nanoda-requalification.yml?query=branch%3Acodex%2Fnanoda-consensus)

For a detached review, independently authenticate the exact run and harness, then arrange the verified published ZIPs in consensus, build, paper1, papers2to4 and machine directories. A separately retried consensus lane requires its own commit, run and attempt identifiers. Reconcile its source and both checker pins with the lattice lanes.

~~~sh
python3 -m qualification.nanoda_aggregate EVIDENCE \
  --harness HARNESS_SHA --run RUN_ID --attempt ATTEMPT \
  --consensus-harness CONSENSUS_SHA --consensus-run CONSENSUS_RUN --consensus-attempt ATTEMPT
~~~

### Continuous monitoring and retained routing

The existing source observer retains publisher bytes. The offline Continuum worker projects stable release or immutable Git identities for nanoda, Lean, lean4export, OpenSSL 3.5 and libsodium. It records a content-addressed work order in the worker's requalifications collection for a changed candidate. The work order lists the affected claims, unchanged claims, exact observed publisher body and bounded public checks. The portal and signing infrastructure grant no authority through these receipts. A reviewer still approves the exact candidate build and runner before a queued check can execute against candidate binaries.

The monitored dependency graph distinguishes Lean's original consensus check, the dependent independent nanoda checks, native signer correspondence, the peer TLS trial, historical provider replay and archived evidence integrity. A nanoda revision reopens only the two nanoda assurances. Historical commitments and original verdicts remain available regardless of a candidate's result.

A retrospective run loaded the pinned HARNESS and Graph code, used SUCCESSOR to qualify the two other publisher changes, and stored and retrieved the exact routing instrument with the Flywheel. The monitored route, a direct dependency lookup, and the published historical scope agreed on the three routing cases. A full replay inventory would request additional checks for each single-component change. This is a scope comparison. Replay savings and superiority over the direct lookup remain unestablished. [14 tests and transfer evidence](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/46589203314)

## Français

La correction nanoda est postérieure à la révision qui avait vérifié les cinq théorèmes du consensus et les 385 énoncés du dépôt Anthropic. Les preuves, les résultats et les inventaires historiques restent accessibles. La requalification épingle les deux révisions, Lean, l'exportateur, Comparator et la politique des axiomes. Les empreintes des fichiers remis aux deux vérificateurs doivent être identiques. Le vérificateur doit accepter les théorèmes du consensus et refuser les deux contrôles existants pour la raison attendue. Les trois lots Anthropic doivent couvrir les mêmes 385 énoncés et leurs relevés d'axiomes. Une erreur d'infrastructure laisse la qualification en suspens.

La veille existante conserve les réponses des éditeurs. Le travailleur hors ligne rattache chaque changement aux vérifications qui en dépendent et enregistre une demande vérifiable avec les contrôles à effectuer. La qualification de la révision candidate exige une compilation épinglée et un exécuteur autorisé. Le portage sur les signaux OpenSSL et libsodium a retrouvé le même périmètre que la méthode conventionnelle. La réduction du coût des rejeux reste à mesurer. Les revues externes et l'autorité de production demeurent gouvernées par leurs procédures propres.

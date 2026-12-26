# Replay a hosted ceremony offline

Download the public artifact for the desired four- or seven-validator cohort from the recorded GitHub Actions run. In a fresh directory, extract the public `exchange/` messages and `runner-private/{ledger.jsonl,policy.json,summary.json}`. The latter directory name is part of the artifact layout. It contains only public records in this release. No wallet, private key, runner token or network connection is needed for replay.

Obtain the expected native chain ID and witness policy digest through an independently trusted channel. Supply both explicitly. The verifier ignores the artifact's included `pins.json`.

```sh
python -m qualification.hosted_replay extracted-ceremony \
  --chain-id "$TRUSTED_CHAIN_ID" --policy-digest "$TRUSTED_WITNESS_POLICY"
```

The default checks the signed checkpoint against the current clock. For audit of an expired ceremony, pass `--at-unix "$TRUSTED_HISTORICAL_UNIX_TIME"`. Choose a time supported by the historical record and within the witness statement's validity window. The result labels this as a historical check. An archive beside its own pins permits reproducibility only. For the ephemeral CI demonstration one may compare the pins independently against the previously recorded returning-validator job log, while recognizing the common GitHub administrative domain.

A successful verification independently reconstructs the registered genesis and witness policy, authenticates three witness approvals and the full native archive, and matches the three recorded block certificates to the relay votes. It verifies all separately signed participant results, the detached governance fragments, balances, retired family, installation records and reported architectures against the summary. Guest IDs, architecture and installation progress are signed role reports; they cannot establish physical location or operator independence.

## Relecture hors ligne

Télécharger l’archive publique du groupe de quatre ou sept validateurs. Extraire `exchange/` et les trois fichiers publics `ledger.jsonl`, `policy.json` et `summary.json` sous `runner-private/`. Obtenir séparément l’identifiant de la chaîne et l’empreinte de la politique des témoins, puis lancer la commande ci-dessus. Aucune clé privée n’est requise.

Par défaut, le vérificateur contrôle la validité du point de contrôle à l’heure actuelle. Pour un audit rétrospectif, ajouter `--at-unix "$TRUSTED_HISTORICAL_UNIX_TIME"` avec un instant historique établi indépendamment. Le résultat authentifie les trois témoins, les certificats de blocs, les reçus signés de chaque participant et les soldes. Une relecture historique ne rend pas l’ancien point de contrôle valable pour un nouveau client aujourd’hui.

## Hosted scheduling

In run 47027699320, the proposer published its registration at 04:18:14 UTC and reached its registration deadline at 04:33:14 UTC. Five of its peers had still to publish. All seven registrations eventually appeared. The last arrived at 05:15:24 UTC. The three late participants that verified the registrations then waited for the departed proposer. The seven-validator stage was skipped. The retained incident record identifies each runner job, the missing messages at its deadline, and the original registration ZIPs with their GitHub SHA-256 digests. The registration signatures and reported guest IDs can be verified offline. [Original run](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47027699320) · [Evidence and original archives](../evidence/hosted-ceremony-47027699320/observation.json)

The repository queues entire ceremonies before allocating competing cohorts. Each assigned guest finishes setup, checks its commit and publishes a public readiness notice. Every guest checks all seven or ten notices against the cohort, role, workflow attempt and commit before generating its own keys. This admission step has a 75-minute budget and polls at one-minute intervals. Signed registration still has 15 minutes, subsequent message exchanges have ten minutes each, and a local monotonic clock bounds all signed protocol phases together to 25 minutes. An interrupted process on the same guest retains that deadline. A missing guest prevents admission. If a guest disappears after admission, the missing signed messages prevent qualification. A complete retry uses a new attempt and new keys on newly assigned guests. [Workflow concurrency](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#concurrency)

Each verified readiness notice can shorten the wait immediately, even if another guest is missing. An expired notice ends admission before key generation. On restart, saved notices can shorten the wait but every guest still has to match its published artifact. A provider cooldown can outlast the admission window and remains in force.

Run the deterministic incident replay with `python -m unittest -v tests.test_runner_admission tests.test_artifact_relay tests.test_history`. It checks the historical publication offsets, the seven signed registrations, interruption and stale inputs. The four- and seven-validator hosted results must still be obtained for the evaluated commit.

## Admission du groupe hébergé

Lors de la tentative 47027699320, le proposant a quitté son travail 42 minutes avant la dernière inscription. Les sept archives originales et leurs empreintes figurent dans le relevé ci-dessus. La nouvelle procédure place les cérémonies dans une file commune. Chaque machine vérifie la révision puis publie un avis de disponibilité. Les sept ou dix machines doivent annoncer la même tentative et la même révision avant la création des clés locales. Le délai d’admission est de 75 minutes. L’inscription signée dispose ensuite de 15 minutes, chaque échange suivant de dix minutes, et l’ensemble du protocole signé de 25 minutes. Une nouvelle tentative utilise de nouvelles clés. La qualification hébergée exige les deux cohortes sur la révision évaluée.

Chaque avis de disponibilité vérifié peut immédiatement raccourcir l’attente, même si une machine manque encore. Un avis expiré met fin à l’admission avant la création des clés. À la reprise, les avis conservés peuvent réduire l’attente, mais chacun doit toujours correspondre à l’archive publiée. Le délai imposé par le fournisseur reste en vigueur au-delà de la fenêtre d’admission.

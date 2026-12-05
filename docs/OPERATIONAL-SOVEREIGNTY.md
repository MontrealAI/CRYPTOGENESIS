# R13 Operational Sovereignty

## Original campaign and cold-start finding

The certified h45 campaign remained intact after the initial failure. Four validator stores agreed on h45 and had no queued expiry intent. The original readiness wait ended after 150 seconds. Instrumentation subsequently showed the active peers still verifying retained sustained-round certificates at heights 14–15 at the old cutoff. All four reached authenticated h45 readiness after 225.669 seconds and then certified the original expiry at h46.

The pinned peer constructor verifies the native database as an observer, reopens and verifies it under its existing signing identity, and checks the sustained-round certificates separately. The observed failure is a readiness deadline exceeded during retained-history verification. The available traces do not isolate CPU, disk I/O, or a per-certificate cryptographic cost. There was no observed child exit or startup transport rejection before the deadline.

The retained h46 native certificate is independently pinned at SHA-256 `cd9d43aa9e33edf2ca4a3a5131a8a2c971a61968db9ad62ed6eb592180da80ae`. Installed-product verification replayed all 46 certificates. The h46 expiry certified at 17:51:14 Montréal time on December 4, 2026, 833 certified seconds past the cutoff. The employer received 10,000,000 mock-token micro-units of principal and a 1,000,360-micro-unit forfeited agent bond. The signed transaction charged 900,003 TEST and used 98,967 EVM gas. Token supply remained 210,000,000 micro-units, with 100,000,000 still escrowed for the separate one-day approval.

## Warm operation

The recovered operator workflow separates starting peers from submitting an economic operation. It starts under the original exclusive lock, replays the retained h45 and h46 pins, and compares the original four durable peer stores. It opens the same retained identity and query connection for each long-lived, valueless peer before the deadline. The readiness gate fetches the checkpoint from each current process, validates its native quorum certificate against h45, checks process and durable heights, and requires empty intake. It independently reports clock health and elapsed eligibility. Local transport and the wall clock remain single-host.

The supervisor uses the original wall and monotonic floors. The strict certified cutoff is December 5 at 16:40:14 Montréal time. The conservative projected earliest attempt is 16:40:42.010937, dependent on the unchanged same-boot anchor and the live clock. A private scoped operational permit binds the exact chain, h46 parent, original Job, action, source and checkpointed schedule. The supervisor records the dispatch boundary durably before calling the qualified application interface. Any unresolved evidence or already recorded attempt requires reconciliation. The independent heartbeat process can flag loss of the supervisor even when application state remains available. Ordinary duplicate protection and interrupted dispatch are covered by fixture tests.

The running supervisor uses exact V4 source `70c7108b7dffb8efdaac259c203223412c7e3829` (tree `e6c8d637e51f876bf2cbd2cf704eb440ff186c9e`). The operator readiness layer does not change protocol, certificate replay, timestamp policy or contract bytecode. Its process lifetime is bounded to one hour after the retained monotonic eligibility floor. Source and receipt samples are in [operational evidence](evidence/operational-sovereignty).

On December 4 at 18:17:26 Montréal time, four live peers served the exact h46 certificate, reported matching durable state and empty intake, and cleared the local clock check. Three validators are required for a quorum. The second original-history cold start reached peer readiness in 225.492 seconds. The operator armed the single valueless approval only after verification. The pre-deadline sample still showed the temporal gate closed. The separately running installed-replay watcher is waiting for a real terminal certificate. See the [operational acceptance register](evidence/operational-sovereignty/acceptance.json).

## Qualification

| Campaign | Result |
| --- | --- |
| Original h45 cold start | 150-second failure preserved. The instrumented recovery reached peer readiness in 225.669 seconds and certified h46. |
| Two disposable cold starts | 2.612 s and 2.567 s on exact V4 with a seven-certificate prefix. |
| Two controlled one-peer interruptions | Three processes remained available. Full readiness returned with new PIDs in 1.793 s and 1.736 s. |
| Subsequent disposable operation | The restarted fixture certified an ordinary transfer at h8 and the observer replayed it keylessly. |
| Readiness and admission tests | 16 focused checks passed. |
| Operator dispatch fences | Four checks passed, including competing supervisor, early/out-of-quorum, permit mismatch, and interruption with durable no-retry disposition. |
| Independent heartbeat watch | Two checks passed, including stale heartbeat, wrong boot and pending terminal replay. |

The disposable run used 17.764 seconds of child user CPU, 7.315 seconds of child system CPU, and 49,356 KiB maximum child RSS. The two small-fixture samples do not establish a production latency distribution or a matched protocol advantage. Prewarming removes cold replay from the time-critical submission path when the host and processes survive.

## Operational limits

The original campaign's boot-bound proof and signing stores must remain on its original host. A separate Ubuntu installation can qualify disposable operations and service management. It cannot substitute a different kernel's monotonic time for the original interval.

On a durable host, supervise the same command through an operator-managed service and monitor the readiness result. A process start signal alone is insufficient. The current executor lacks an active user systemd instance, so the observed supervisor and independent watcher were launched as retained local processes. Continued survival through the elapsed-day window requires fresh evidence from the original host.

Release qualification retains separate decisions for local valueless operation, independently administered validators, sustained operational monitoring, terminal replay of the elapsed-day approval and production deployment. No Ethereum operational superiority has been measured.

## Reproduction en français

Le refus initial et la reprise demeurent vérifiables. Les quatre validateurs réexécutaient encore l’historique au seuil de 150 secondes. Ils sont devenus prêts après 225,669 secondes. Le bloc 46 a confirmé l’expiration de l’offre initiale. Le rejeu du produit installé a réconcilié 11 000 360 micro-unités sans valeur créditées à l’employeur et un séquestre restant de 100 000 000 pour l’offre d’un jour.

Le superviseur ouvre les validateurs avant l’échéance. Il vérifie depuis chaque processus actif le certificat du point de contrôle indépendant, l’état durable et l’absence de demande en attente. Le contrôle distinct de l’horloge exige le même démarrage du noyau et les 86 400 secondes monotones prévues dans la campagne. La première tentative demeure conditionnelle à 16 h 40 min 42 s le 5 décembre à Montréal. Le certificat final et son rejeu indépendant constituent la preuve du règlement.

À 18 h 17 min 26 s le 4 décembre, les quatre processus étaient prêts et le certificat du bloc 46 était vérifié. Le quorum exige trois validateurs. Le règlement sans valeur est armé; son délai d’admissibilité reste en vigueur.

Pour l’essai jetable, lancez `python -m unittest -v tests.test_live_readiness` et le reproducteur indiqué dans le dossier. Comparez les empreintes des pièces avant de relire les résultats. La procédure de surveillance et le contrôle de reprise ne nécessitent aucune exportation de clé.

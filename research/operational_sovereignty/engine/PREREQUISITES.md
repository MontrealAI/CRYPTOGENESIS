# Decision prerequisites · Conditions préalables

Run `node --test requirements.test.cjs` beside `rules.js`. These isolated TEST fixtures exercise the proposed edition identified by the SHA-256 of its source commitment manifest. The examples intentionally synthesize evidence flags. **Never populate a real case from these fixtures.** This checker neither authenticates signatures nor constructs a certificate. It can only return `HOLD` or `REVIEW_ONLY`.

Exécutez `node --test requirements.test.cjs` à côté de `rules.js`. Ces essais TEST isolés visent la version proposée identifiée par le SHA-256 de son manifeste. Les indicateurs de preuve sont fictifs. **Ne les utilisez jamais pour un dossier réel.** Le module ne vérifie aucune signature et ne produit aucun certificat. Il indique uniquement un blocage ou un dossier à examiner.

| Input / Entrée | English | Français |
|---|---|---|
| `bindingFor(request, contextPin)` | Commits exact string fields and edition to an independently established context. Include origin, predecessor, generation, case, roles, complete rosters, evidence, clocks and effects in that context. | Lie les champs textuels exacts et la version à un contexte établi indépendamment. Inclure origine, prédécesseur, génération, dossier, fonctions, collèges complets, preuves, horloges et effets. |
| `inspect(request, snapshot)` | Bind request, snapshot, each verified finding in `checked`, each applicable roster and affirmative vote to that digest. Rebuild from current evidence at execution. Missing or stale checks remain listed. | Lier à cette empreinte la demande, l’état, chaque constat vérifié dans `checked`, les collèges concernés et chaque vote favorable. Tout revérifier à l’exécution. Les contrôles absents ou périmés restent indiqués. |
| `bodies`, `excludedControllers` | Include every seat and stricter threshold. Identify barred controllers independently, including earlier adjudicators on appeal. A refusal differs from insufficient eligible capacity. | Inclure tous les sièges et tout seuil plus strict. Recenser indépendamment les contrôleurs exclus, y compris ceux de la décision antérieure en appel. Distinguer refus et incapacité à atteindre le seuil. |
| `window(observationsRecord)` | Use the shared clock only with verified contiguous observations. A pause cannot authorize a payment or decide a dispute. | Utiliser l’horloge commune avec des observations consécutives vérifiées. Une pause ne peut autoriser un paiement ni trancher un litige. |

The checked profile supports disjoint voting groups and full UTC-day amendment notice. Other procedures require separate verification. Numerical amounts use decimal atom strings. A digest alone establishes neither the truth of the facts nor anyone’s authority. The existing ledger decides what it can actually execute.

Le profil couvre des groupes de vote distincts et le préavis de modification en journées UTC complètes. Les autres procédures exigent une vérification séparée. Les montants sont des chaînes décimales en atomes. Une empreinte seule ne prouve ni les faits ni les pouvoirs. Le registre existant détermine les actes exécutables.

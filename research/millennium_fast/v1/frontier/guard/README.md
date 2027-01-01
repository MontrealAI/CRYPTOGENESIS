# Admission of evidence · Admission des preuves

**2026-12-31.1 · 0 coefficients revised / 0 coefficient révisé**

From this directory, use Python 3.12. Node 24 is needed for the complete replay. For release verification, obtain the digest separately from a trusted source-controlled revision.

À partir de ce dossier, utilisez Python 3.12. Le rejeu complet exige Node 24. Pour authentifier la version, obtenez l’empreinte séparément dans une révision de confiance du dépôt.

```sh
python3 -IB check.py --pin 03187b98d2a3f9a96379714bf71fa1f677d174c5c41950526dd29bcd562caf29 --replay
python3 -IB tests.py
```

## English

The seven latest public references remain under observation. The [source history](../history.json) and [admission register](admissions.ndjson) are distinct append-only chains. Each digest covers the UTF-8, sorted-key, compact JSON record excluding its own digest. Each next record includes its predecessor. The [release](release.json) binds both heads, the policy, original modules, adapters, inputs, decisions and results. The supplied [pin](PIN.sha256) checks consistency inside this copy. Independent origin assurance requires a separately trusted digest. The check authenticates neither an organization nor the identity of an individual.

Use **check.py** as the release entry point. It reconstructs the approved inputs and rejects edits to the proposed input or approval set, including user-supplied paths through `--input` and `--approvals`. The optional replay regenerates the exact report from the verified decisions. Running the research engine alone can produce any conditional experiment. It gives no admission authority.

For a new proposal against this history, pass its version, reviewed date, action, note, change and study to `python3 -IB stage.py PIN < proposal.json`. The program emits a proposed append and derived inputs only. Retain every prior record, append evidence separately when the source changes, then issue a new version and pin through reviewed source control. An independent reviewer must inspect raw public evidence, controller relationships, comparative quality, cost coverage and applicability. A new release requires a public measurement artifact at `evidence/<evidenceDigest>.json`. Its study field reproduces the decision’s measured details except the artifact’s own digest. Never republish private data.

The bounded rule uses the endpoint of the relative uncertainty interval nearest 10,000 basis points. It applies only the measured coverage share and rounds the change toward zero. An interval touching neutrality, unmatched conditions, lower quality, a generic archive benchmark, missing provenance, overlapping scope, a late review or an unsupported date fails this rule. The interval is supplied by the study. The checker cannot establish its statistical validity or discover hidden common control. The two directional examples in [tests.py](tests.py) are synthetic. The 33 refusals include altered command-line inputs. No extra watch or authority is created.

## Français

Les sept références publiques les plus récentes demeurent à l’étude. L’[historique des sources](../history.json) et le [registre d’admission](admissions.ndjson) constituent deux chaînes distinctes auxquelles on ne fait qu’ajouter des entrées. Chaque empreinte porte sur l’enregistrement JSON compact en UTF-8, avec clés triées, à l’exclusion de sa propre empreinte. L’entrée suivante reprend l’empreinte précédente. La [version](release.json) lie les deux dernières empreintes, la règle de contrôle, les modules d’origine, les adaptations, les paramètres, les décisions et les résultats. L’[empreinte fournie](PIN.sha256) permet un contrôle de cohérence interne. Il faut une empreinte obtenue séparément d’une source de confiance pour établir l’origine de la version. Le contrôle n’authentifie aucune organisation ni personne.

Utilisez **check.py** pour vérifier la version. Le programme reconstitue les paramètres autorisés et refuse toute modification des données proposées ou des approbations, y compris avec les options `--input` et `--approvals`. Le rejeu facultatif reproduit le rapport exact à partir des décisions vérifiées. L’exécution autonome du moteur permet des essais conditionnels sans accorder de pouvoir d’admission.

Pour proposer une nouvelle entrée à partir de cet historique, fournissez la version, la date d’examen, l’action, la note, le changement et l’étude à `python3 -IB stage.py PIN < proposal.json`. La commande produit uniquement une proposition et les paramètres qui en découlent. Conservez chaque entrée antérieure, ajoutez séparément les nouvelles preuves en cas de changement des sources, puis soumettez la version et son empreinte à un examen dans le dépôt. L’examen indépendant doit porter sur les données publiques brutes, les liens de contrôle, la qualité comparative, les coûts et le champ d’application. Toute nouvelle admission exige une pièce publique dans `evidence/<evidenceDigest>.json`. Son champ study reprend les mesures de la décision, à l’exception de l’empreinte de la pièce elle-même. Ne publiez aucune donnée privée.

La règle retient la borne de l’intervalle d’incertitude la plus proche de 10 000 points de base. Elle pondère l’effet selon la part mesurée et arrondit la variation vers zéro. Elle refuse notamment un intervalle qui touche la neutralité, des conditions différentes, une qualité moindre, une simple mesure de lecture d’archives, une provenance absente, des périodes qui se chevauchent ou une révision rétroactive. L’étude fournit l’intervalle. Le programme ne peut établir sa validité statistique ni révéler un contrôle commun dissimulé. Les deux exemples de sens opposés dans [tests.py](tests.py) sont fictifs. Les 33 refus comprennent les paramètres modifiés en ligne de commande. Aucune nouvelle veille ni autorité n’est créée.

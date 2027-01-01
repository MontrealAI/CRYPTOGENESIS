# CENTURY Ω × FAST TAKEOFF Ω · Supplement 1

[Century-Fast-Verification-v1.zip](Century-Fast-Verification-v1.zip) · SHA-256 `c00625e77bc12135ad2f056fd16274bbc57f9be2cc172a23920ec8fa75a5dc4b`

## The 474-byte gap · Les 474 octets de trop

**What was measured.** The report estimates the direct certificate size from three signatures. A new [measurement](Century-Fast-Verification-v1.zip) uses 77 fresh, single-controller TEST identities to sign a separate diagnostic message. Each signature has two components. The actual map with identifiers v1…v77 occupies 2,097,626 bytes. The unchanged encoder and decoder reject it, even without a transaction, at their 2,097,152-byte limit. Holding the signatures fixed, two detached maps of 39 and 38 fit separately and reverify. Moving from one map to two adds one byte in total before framing. This verifies a representation only. Full block, round, custody, receipt, transport, timeout, reassembly cost, durable commit and recovery are unqualified at 115 seats. Never reduce the 77-signature threshold simply to make this encoding fit.

**Mesure.** Le rapport extrapole la taille du certificat direct à partir de trois signatures. Une [mesure complémentaire](Century-Fast-Verification-v1.zip) emploie 77 identités TEST sous contrôle commun pour signer un message de diagnostic distinct. Chaque signature comporte deux composantes. Avec les identifiants v1 à v77, la structure occupe 2 097 626 octets. L’encodeur et le décodeur d’origine la refusent, même sans transaction, dès que la limite de 2 097 152 octets est dépassée. Deux structures distinctes de 39 et de 38 signatures permettent de revérifier toutes les signatures. Le total augmente d’un seul octet avant l’encapsulation. L’essai ne qualifie ni les blocs et les tours complets, ni la garde, les reçus, le transport, les délais, le coût du réassemblage, l’enregistrement durable et la reprise à 115 sièges. La taille admise ne justifie aucune réduction du seuil de 77 signatures.

### What happens to the economy? · Que devient l’économie?

The single change in [frame.py](Century-Fast-Verification-v1.zip) is a prerequisite for service. It preserves previous economic assumptions, including that purchases through either channel need a common evaluation service. Detection costs nothing and no availability contract is earned while blocked. The v1 storage, price, risk and committee formulae stay fixed. For each of 29 paths the first run is byte-identical to the study, the second rechecks whether the bare map fits every month, and the third requires an unavailable redesign after the first refusal. The third run stays stopped by construction. Actual native service could stop earlier. Even a fitting signature map does not establish a fitting block. Other settlement facilities might continue independently in real life.

Dans [frame.py](Century-Fast-Verification-v1.zip), une seule condition s’ajoute au service. Toutes les hypothèses économiques demeurent, y compris le recours à une évaluation commune aux deux modes de règlement. La détection est gratuite et l’indisponibilité ne donne droit à aucune rémunération de service. Les formules de stockage, de prix, de risque et de sélection restent inchangées. Pour chacun des 29 parcours, le premier calcul reproduit le dossier initial à l’octet près. Le deuxième vérifie chaque mois si les signatures seules respectent la limite. Le troisième suppose qu’une refonte indispensable après le premier refus n’arrive jamais. Cet arrêt définitif résulte du scénario. Le service natif pourrait s’interrompre plus tôt, car un certificat admissible ne garantit pas que le bloc complet le sera. Dans la réalité, d’autres modes de règlement pourraient fonctionner de façon indépendante.

| FAST · 2027–2127 | Service months / Mois de service | Settled instructions / Instructions réglées | Net USD / Valeur nette en $ US |
|---|---:|---:|---:|
| Published conditional path / Parcours conditionnel | 1 199 | 20 541 424 076 | 578 601 109 120 069 |
| Monthly size check / Vérification mensuelle | 138 | 124 096 694 | 3 003 256 306 797 |
| No redesign / Aucune refonte | 107 | 2 505 639 | 132 284 029 909 |

December 2035 is the first modeled refusal. When service contracts, the simulated controller pool shrinks. A smaller eligible committee can fit again, then growth brings back the original limit. There are 31 such reopenings on FAST. The net decline of 99.48% assumes this feedback and the shared dependency. It measures the sensitivity of the model, never a field failure probability. With two-part transport there is no basis yet for crediting any part of the lost value. The next qualification target is the complete authenticated block round trip with the same prior authority, quorum and one-time settlement, including an interrupted write.

Décembre 2035 marque le premier refus simulé. Après une interruption, le nombre de groupes de contrôle diminue. Un comité plus petit peut redevenir admissible, puis la croissance rétablit la contrainte. Le scénario FAST compte 31 réouvertures. La baisse de valeur nette de 99,48 % dépend de ce mécanisme et du service commun. Il s’agit d’une sensibilité du modèle. On ne peut en déduire la probabilité d’une panne réelle ni attribuer une récupération de valeur au transport en deux parties. Le prochain essai devrait vérifier la transmission et le retour du bloc complet authentifié avec les mêmes pouvoirs, le même quorum et un seul règlement, y compris en cas d’interruption de l’écriture.

[Results / Résultats](Century-Fast-Verification-v1.zip) · The compressed CSV files hold the 58 additional paths. The table pins uncompressed contents. The field *resumptions* counts reopenings of the size gate alone. The shared reason *security* includes refusals for size. / Les fichiers CSV compressés contiennent les 58 parcours supplémentaires. Le tableau donne l’empreinte du contenu décompressé. La colonne *resumptions* compte les réouvertures liées à la taille sans garantir la reprise du service. La catégorie *security* inclut les refus liés à la taille.

Run from the extracted ZIP directory using Python 3.12 and Node 24. / À exécuter dans le dossier extrait avec Python 3.12 et Node 24.

```sh
python3 -IB frame.py fresh | cmp - frame.json
cmp fresh/wire.csv constrained/wire.csv
```


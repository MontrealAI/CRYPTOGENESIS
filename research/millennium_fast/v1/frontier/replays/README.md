# Two delivery costs · Deux coûts de livraison

**31 December 2026 · 31 décembre 2026**  
[Measured outputs / Résultats](results.json) · [Input digests / Empreintes](pins.json) · [Replay / Rejeu](replay.py)

### Which quantity changed?

The measured unit is the number of compressed bytes for a specific request. A 16-record request covering eight pages cost **84.13% more** in an ordinary XZ batch than the published 16-record prefix covering one page. Sharing the pages explicitly saved less than 2% in either case. A general multiplier based on request count alone would misprice delivery.

### Quelle mesure a changé?

L’unité mesurée est le nombre d’octets comprimés pour une demande précise. Dans un lot XZ ordinaire, une demande de 16 éléments répartis sur huit pages a exigé **84,13 % de plus** que les 16 premiers éléments de la série publiée, qui tiennent sur une seule page. La mise en commun explicite des pages a économisé moins de 2 % dans les deux cas. Un multiplicateur fondé uniquement sur le nombre d’éléments fausserait le coût de livraison.

| Request · Demande | Pages | XZ batch · Lot XZ | XZ shared pages · Pages partagées | XZ indexed · Index XZ |
| --- | ---: | ---: | ---: | ---: |
| First 16 · 16 premiers | 1 | 25 332 | 25 000 | 81 668 |
| Spread 16 · 16 répartis | 8 | 46 644 | 46 192 | 81 668 |
| First 64 · 64 premiers | 4 | 35 276 | 34 152 | 81 668 |
| Spread 64 · 64 répartis | 17 | 72 064 | 70 628 | 81 668 |
| All 257 in order · 257 en ordre | 17 | 75 816 | 71 080 | 81 668 |

### One fixed state · Un seul état

The [published measurement](https://github.com/MontrealAI/AGI-Alpha-Invention-Flywheel-Lab/blob/9211bbb12645780ecfc585e3d88686c4c572a4a6/docs/research/frontier-omega-alpha/research-cases/stellar-horizons/transfer-result.json) was committed at 2026-12-03 17:55:35 UTC. [PR 650](https://github.com/MontrealAI/AGI-Alpha-Invention-Flywheel-Lab/pull/650) merged at 18:48:07 UTC. We used the [pinned release of the case](https://github.com/MontrealAI/AGI-Alpha-Invention-Flywheel-Lab/tree/ee2d08580578eef0b6042d8393e8376df99952f6/docs/research/frontier-omega-alpha/research-cases/stellar-horizons) and its public 257-record index. A separate reader verified each distinct Job against both digest components of the supplied terminal state commitment and the appropriate page. Four negative controls were refused. We reproduced all 18 published byte sizes with lossless decoding. We could not retrieve the upstream verifier revision 3cd4377b through the connector. This check uses the [public page definition](https://github.com/MontrealAI/CRYPTOGENESIS/blob/e14ad05f386ddd345debae1613b08224e5eea714/cryptogenesis/state_pages.py) and [record format](https://github.com/MontrealAI/CRYPTOGENESIS/blob/e14ad05f386ddd345debae1613b08224e5eea714/cryptogenesis/state_proof.py) independently. It assumes the supplied root and does not establish network finality.

La [mesure publiée](https://github.com/MontrealAI/AGI-Alpha-Invention-Flywheel-Lab/blob/9211bbb12645780ecfc585e3d88686c4c572a4a6/docs/research/frontier-omega-alpha/research-cases/stellar-horizons/transfer-result.json) date du 3 décembre 2026 à 17 h 55 min 35 s UTC. L’intégration a suivi à 18 h 48 min 07 s UTC. Un lecteur distinct a vérifié les 257 tâches de l’index public, les deux composantes de l’empreinte d’état et la page correspondante. Les quatre contrôles négatifs ont échoué comme prévu. Les 18 tailles publiées ont été reproduites avec décompression sans perte. La révision 3cd4377b du vérificateur d’origine n’était pas accessible par le connecteur. Le contrôle indépendant repose sur la définition publique des pages et des enregistrements. Il suppose la racine fournie et ne démontre pas la finalité du réseau.

The exploratory alternative transmits one manifest, each referenced page once and the ordered list of requested identifiers and page numbers. The decoder reconstructed every original frame byte for byte. Spread requests use zero-based indices (17 + 73i) mod 257. This deterministic permutation changes page locality within one corpus. It supplies no fresh independent dataset. A complete compressed SQLite index additionally supports arbitrary later lookups. The 4,736-byte saving on 257 ordered records is relative to standard batch XZ. The 400,016 bytes needed for 16 separate XZ packets are a weaker comparison. One record tied under ordinary batching.

La variante exploratoire transmet un manifeste, un seul exemplaire de chaque page visée et la liste ordonnée des identifiants et numéros de page. Chaque trame originale a été reconstituée octet pour octet. Les demandes réparties utilisent les indices (17 + 73i) modulo 257 à partir de zéro. Cette permutation ne constitue pas un jeu de données indépendant. L’index SQLite comprimé permet en plus des recherches ultérieures arbitraires. L’économie de 4 736 octets sur les 257 éléments ordonnés se mesure par rapport au lot XZ ordinaire. Les 400 016 octets de 16 envois XZ séparés constituent une comparaison moins exigeante. Avec un seul élément, le regroupement ordinaire ne procure aucun gain.

### What does recovery buy? · Que procure la récupération?

[PR 662](https://github.com/MontrealAI/AGI-Alpha-Invention-Flywheel-Lab/pull/662) was open at inspection. The [order](https://github.com/MontrealAI/AGI-Alpha-Invention-Flywheel-Lab/blob/ab24289daddca98d96d9f4e6af48e7703733b3ae/research/productive_economy/v1/work.json) dates to 2026-12-31 14:46:50 UTC. We ran the unmodified [producer and both review programs](https://github.com/MontrealAI/AGI-Alpha-Invention-Flywheel-Lab/tree/f14ddc4d0110e916ee79e786d70c0ee05dba3597/research/productive_economy/v1) at the 14:53:20 UTC revision on [31 public TEST-Y records](https://github.com/MontrealAI/CRYPTOGENESIS/tree/e182f87cda44834c68e74d972fd1a9135703f575/docs/test-y/ledger). Three tar.xz archives totaled 1,922,268 bytes, only 9,423 fewer than tar.gz. ZIP used 1,933,344 bytes. The optional recovery data added 332,287 bytes, or 17.29%. It restored all 31 individual deletions, 31 corruptions and 31 truncations. The programs rejected 580 two-loss variants and 21 other invalid inputs. Recovery applies to extracted records with a separate intact shard. Each shard is as large as the largest record in its batch. An online single-record retrieval therefore costs at most as many payload bytes. Offline access is the capability gained.

La proposition 662 était ouverte à l’examen. La commande a été enregistrée le 31 décembre 2026 à 14 h 46 min 50 s UTC. Les programmes originaux de production et de double vérification de la révision de 14 h 53 min 20 s UTC ont traité les 31 enregistrements publics de TEST-Y. Les trois archives tar.xz totalisent 1 922 268 octets, soit seulement 9 423 de moins que tar.gz. Le format ZIP en exige 1 933 344. Les données de récupération facultatives ajoutent 332 287 octets, soit 17,29 %. Les 31 suppressions, 31 altérations et 31 troncations individuelles ont été réparées. Les programmes ont refusé 580 variantes de perte double et 21 autres entrées invalides. Cette récupération exige les fichiers extraits et un fragment distinct intact, aussi long que le plus grand fichier du lot. Un seul fichier récupéré en ligne ne coûte donc jamais plus d’octets utiles que ce fragment. Le bénéfice est de pouvoir rétablir un fichier hors ligne.

### Calibration boundary · Limite d’application

Apply these byte counts only to their precise corpus, root, codec, order and service. No inference, energy, operating-cost, customer, revenue, AGI date, validator capacity or settlement-rate change follows. A future transfer decision requires representative changing roots and measured end-to-end costs. The [grid contingency refusal](https://github.com/MontrealAI/AGI-Alpha-Invention-Flywheel-Lab/pull/657) and [physical tank tie](https://github.com/MontrealAI/AGI-Alpha-Invention-Flywheel-Lab/pull/660) remain separate author-reported results. Neither was rerun here.

Ces mesures ne s’appliquent qu’au corpus, à la racine, au mode de compression, à l’ordre et au service étudiés. Elles ne modifient ni l’inférence, ni l’énergie, ni les coûts d’exploitation, ni la clientèle, ni les revenus, ni la date de l’IAG, ni la capacité des validateurs, ni le débit de règlement. Toute généralisation exige des racines changeantes représentatives et la mesure des coûts de bout en bout. Le refus relatif aux aléas du réseau électrique et l’égalité sur le banc d’essai physique sont deux résultats distincts des auteurs. Aucun n’a été reproduit ici.

### Reproduce · Reproduire

Use local Git repositories containing the public commits in the pins and the order. The run here used exact source blobs staged by the GitHub connector. Review the pinned programs before execution. The script reads Git objects without checkout changes. Compare the JSON under matching codec versions. Python 3.12.16, zlib 1.4, liblzma 5.8.1 and SQLite 3.55.0 were used here.

Utilisez des dépôts Git locaux contenant les révisions publiques indiquées dans les empreintes et la commande. L’essai a utilisé les objets exacts fournis par le connecteur GitHub. Examinez le code avant exécution. Le programme lit les objets sans modifier les copies de travail. Comparez les résultats JSON avec les mêmes versions de bibliothèques.

~~~sh
python3 -IB replay.py --alpha "$ALPHA" --crypto "$CRYPTOGENESIS" > replayed.json
cmp results.json replayed.json
~~~

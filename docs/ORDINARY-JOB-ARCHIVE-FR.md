# Récupérer les octets réservés aux Jobs ordinaires terminés

Une nouvelle chaîne de recherche sans valeur financière a financé son **258e Job** avec la même réservation signée de 17 pages et de 526 336 octets qui venait de le refuser. Les commanditaires ont archivé un Job payé et un Job remboursé. Chaque résultat reste vérifiable dans le nouvel état et dans son historique certifié d’origine. La chaîne a refusé le 259e Job. L’historique antérieur des 257 Jobs conserve ses 257 entrées dans la table des Jobs actifs.

| Hauteur certifiée | Événement | Entrées dans la table active | Entrées archivées | Octets réservés | Unités sous séquestre |
|---:|---|---:|---:|---:|---:|
| 258 | 257 Jobs financés, 258e refusé | 257 | 0 | 526 336 | 277 |
| 263 | 17 unités payées et 5 remboursées, 258e toujours refusé | 257 | 0 | 526 336 | 255 |
| 264 | Le commanditaire archive le Job payé | 256 | 1 | 525 230 | 255 |
| 265 | Le commanditaire archive le Job remboursé | 255 | 2 | 523 749 | 255 |
| 266 | Financement du 258e Job avec 7 unités | 256 | 2 | 525 797 | 262 |
| 522 | Les 258 Jobs sont clos, 259e refusé | 256 | 2 | 525 797 | 0 |

Quatre commanditaires ordinaires ont engagé 284 unités. Les prestataires ont reçu 17 unités et les commanditaires en ont récupéré 267. Les 521 actions applicatives ont versé 1 563 unités au compte de perception des frais. La totalité des 260 000 unités attribuées à la genèse se retrouve dans les comptes natifs. À la hauteur 1, la procédure de gouvernance existante avait installé les règles de consensus.

## Garanties de l’écriture native

L’option de genèse signée `ordinary_job_archive = sponsor-terminal-pages-v1` exige le profil strict des Jobs ordinaires liés à leur commanditaire sur une chaîne sans valeur financière. Le commanditaire initial peut soumettre `job_retire` avec l’empreinte de l’entrée complète, après paiement ou remboursement intégral. Le solde du séquestre doit être nul. Les pages terminales authentifiées conservent tous les champs et l’identifiant typé d’origine. Le protocole libère la réservation de 2 048 octets du Job actif et comptabilise la taille canonique exacte des pages terminales, crochets et séparateurs inclus. Une opération qui dépasserait le plafond partagé de pages ou d’octets est refusée sans modifier l’état.

Une deuxième chaîne, limitée à 6 096 octets, a refusé le troisième Job alors que 22 unités étaient sous séquestre, puis de nouveau après la clôture des deux Jobs. Leur archivage a ramené la consommation de 4 096 à 1 505 octets. Deux nouveaux Jobs signés ont alors engagé 18 unités. Un deuxième commanditaire a pu financer la même occasion sous sa propre identité. Deux témoins sur trois ont authentifié le point de reprise. Une relecture sans clé a restitué cet état, appliqué les remboursements restants et retrouvé exactement le bloc de hauteur 13. Les contrôles signés ont confirmé l’exclusivité du commanditaire initial sous les deux formes d’identifiant et le refus d’un second paiement.

Sur une troisième chaîne de huit blocs, un actif a enregistré sa qualification en s’appuyant sur le Job payé, avant son archivage. Sa preuve groupée a ensuite confirmé la même qualification. L’examinateur initial a conservé son pouvoir d’invalidation et l’a effectivement exercé. Une base SQLite a retrouvé les deux entrées d’origine par clé primaire. La comparaison avec l’état certifié a détecté la modification d’une entrée par l’opérateur.

Les essais ont couvert les deux issues financières simulées, les pouvoirs de signature et d’examen, une page manquante ou altérée, une racine périmée, une cible incorrecte, une signature de témoin retenue ou réattribuée, l’expiration du témoignage, la sous-déclaration du nombre d’octets et la tentative de réutiliser un droit protégé. L’archive antérieure de 257 Jobs et 523 blocs a été relue suivant ses règles d’origine. Les 1 090 unités financées se répartissent en 4 unités payées et 1 086 remboursées, avec 1 560 unités de frais natifs.

## Reproduire l’essai à partir des données publiques

Le dossier fournit le paquet Python du candidat, les sources Git, quatre fichiers d’ancrage distincts, les certificats publics, les pages de reprise et l’archive d’origine des 257 Jobs. Vérifiez l’empreinte SHA-256 de l’archive des entrées publiques, `4cde53f903a87f9f7180e394025bf49fa887011182b534884fe44e2c0ecf3b44`. Sous Linux, avec CPython 3.12 ou ultérieur, Wasmtime 51.0.0 et un fournisseur OpenSSL 3.5, extrayez le dossier de qualification et exécutez cette commande depuis sa racine. Choisissez un nouveau répertoire de résultats et le chemin propre à votre bibliothèque OpenSSL.

```sh
python replay.py --inputs Native_Job_Archive_Public_Histories.zip \
  --witness-script witness.py --work replay-work \
  --libcrypto /usr/lib/x86_64-linux-gnu/libcrypto.so.3
```

Le lecteur installe le paquet fourni sans téléchargement, contrôle chaque entrée et écrit quatre reçus JSON. L’essai a utilisé CPython 3.12.16 et OpenSSL 3.5.9. Le paquet Git contient le critère figé `74e5de4e2079adc1f9b98155389da3473fc4a09f` et l’implémentation `28ba5691f94398a9b2c7e4df5b09f954b39c2e7f`. Il nécessite l’ancêtre `2cac66b797d044c3d6ba751f424926f1819c352b`. Le vérificateur complémentaire des témoins est identifié par `2ea58f839d042227c2670228323e5be0bce922e0`.

Tous les validateurs et témoins étaient placés sous une même administration. Les entrées archivées, les pages de preuve et les blocs occupent toujours du stockage. Le refus suivant a été mesuré pour cette composition des données et ce budget précis. Le profil est réservé aux nouvelles chaînes de recherche qui l’activent à la genèse. Les décisions antérieures sur les éditions publiées, la mise en service indépendante et l’autorité monétaire restent applicables.

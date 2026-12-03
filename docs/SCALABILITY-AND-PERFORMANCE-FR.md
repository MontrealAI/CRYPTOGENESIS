# Capacité et performances mesurées

[English](SCALABILITY-AND-PERFORMANCE.md)

**32 776 comptes approvisionnés et 4 710 blocs certifiés.** Sur la version candidate RC.6 `41115a5a4383d9f4aab3ba38b0ec492114fb5c22`, 59 unités sans valeur financière sont restées engagées pendant les mises à niveau de Prague et du stockage. Après une reprise authentifiée, le coffre a versé 29 unités, une tâche a payé 15 unités et une autre en a remboursé 15. La licence d’exploitation de l’Ω Asset est restée utilisable. Une deuxième machine a téléchargé l’historique, vérifié les ancrages de confiance obtenus séparément et reproduit la racine finale ainsi que le solde total de 80 502 104 unités. [Exécution hébergée](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47140874102/job/144375692188) · [Mesures et empreintes](../evidence/populated-performance-41115a5.json)

## Écritures natives

Chaque ligne correspond à un historique de test distinct produit sur une seule machine avec des clés temporaires. Les essais utilisent le même code, le même scénario et les mêmes règles d’autorisation. Le volume des inscriptions varie. Le chronométrage inclut la signature et l’inscription des comptes. Chaque bloc contient une transaction signée. Une inscription parrainée peut approvisionner jusqu’à sept propriétaires distincts, chacun fournissant sa preuve de possession. [Producteur](../qualification/native_account_expansion.py) · [Essai de continuité](../qualification/populated_continuity.py)

| Producteur | Comptes finaux | Transactions certifiées | Temps de production | Transactions/s | Nouveaux comptes/s |
|---|---:|---:|---:|---:|---:|
| Deuxième machine, petit essai | 31 | 31 | 14,061 s | 2,20 | 1,21 |
| Deuxième machine, essai complet | 32 776 | 4 710 | 1 263,873 s | 3,73 | 25,92 |
| Machine hébergée, essai complet | 32 776 | 4 710 | 542,438 s | 8,68 | 60,40 |

L’archive complète contient 4 682 transactions d’inscription, 20 transactions Compute, sept changements de capacité et un transfert. Le registre est passé de 14 comptes de départ à des réservations signées de 32 768, 32 769 puis 32 776 comptes. Chaque hausse demande le quorum des gouverneurs, l’examen du responsable du stockage et la qualification des ressources proposées. Chaque validateur de ce profil conserve l’état natif complet. Le quorum direct dépend du proposant désigné et ne prévoit pas de changement de vue. [Politique des comptes](NATIVE-ACCOUNT-STATE-FR.md) · [Règles de consensus](../qualification/direct_round.py)

## Preuves, ressources et reprise

| Observation | Résultat mesuré |
|---|---|
| Archive ZIP hébergée et segments de certificats compressés | Respectivement 1 359 108 320 octets et 1 159 569 342 octets |
| Instantané complet de l’état | 94 279 898 octets au point de reprise de la mise à niveau et 94 281 600 octets en fin d’historique |
| Taille canonique des certificats, sur les 4 710 blocs | Médiane et 95e centile de 320 704 octets. Maximum de 497 411 octets. Total de 1 505 374 807 octets avant compression et ajout des en-têtes réseau. |
| Preuves d’inclusion de 31 comptes approvisionnés distincts | Construction en 1,899 ms à la médiane et 3,285 ms au 95e centile. Vérification en 1,247 ms et 2,379 ms respectivement. Taille canonique de 82 198 et 99 271 octets. |
| Production complète sur la deuxième machine | Temps écoulé de 1 272,170 s. Temps processeur de 2 337,562 s en mode utilisateur et de 71,120 s en mode système. Maximum de mémoire résidente d’un processus de 451 700 Kio. |
| Relecture de l’archive hébergée sur la deuxième machine | Temps écoulé de 390,734 s. Temps processeur de 336,114 s en mode utilisateur et de 11,041 s en mode système. Maximum résident de 480 548 Kio par processus. La relecture native a pris 367,027 s sur cette machine et 130,344 s sur la machine hébergée. |
| Interruption d’un observateur | Linux a arrêté brutalement l’observateur sans clé après le retrait, au bloc 4 706. À compter de la demande d’arrêt, la tête persistée a été authentifiée en 16,791 s et la tête finale au bloc 4 710, en 20,213 s. Le certificat présenté une deuxième fois a été refusé. |

L’échantillon couvre à intervalles réguliers les propriétaires du premier au dernier compte inscrit, après un essai d’échauffement. Les centiles utilisent le rang entier supérieur. Les temps processeur incluent les processus enfants. La mémoire indiquée est le maximum observé pour un seul processus. L’essai de reprise utilise l’historique SQLite local et un point de contrôle signé par les témoins. Une panne d’alimentation, une restauration hors site et un objectif contractuel de reprise exigent des essais distincts. [Données brutes](../evidence/populated-performance-41115a5.json) · [Essai d’interruption](../qualification/populated_process_interruption.py)

Les cinq actions suivant le point de reprise ont coûté 781 215 unités de test en frais, dont 390 003 pour le retrait en double annulé par le contrat. Aucun revenu externe n’a été enregistré. L’essai a mesuré les octets des certificats et de l’archive. Les délais de confirmation à l’échelle internationale, le trafic complet entre pairs avec TLS et retransmissions, la capacité sous forte contention sur un compte, l’énergie, l’hébergement, la bande passante, le personnel, la garde et les frais d’exploitation complets restent à mesurer. La cérémonie distincte à quatre puis sept validateurs comptait trois témoins par groupe sous une administration commune. L’indépendance internationale des opérateurs et la finalité soutenue sur réseau étendu restent à qualifier. [Cérémonie hébergée](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47140873809) · [Vérification indépendante des opérateurs](https://github.com/MontrealAI/CRYPTOGENESIS/issues/13)

## Autres capacités qualifiées

Chaque campagne antérieure utilisait son propre historique certifié et ses propres règles d’admission. [Sept campagnes de capacité et comparaisons](STELLAR-SCALE-FR.md)

| Domaine | Capacité démontrée et règle applicable |
|---|---|
| Historique des commandes | 129 tâches natives simultanées. Un fonds Prague distinct a réservé 4 097 obligations. Son financement et la réserve d’origine relèvent d’autorités distinctes. |
| Historique des évolutions | 65 changements signés, archivage par groupes de 16 et 24 emplacements simultanément actifs dans le profil testé. |
| Catalogue d’actifs | 129 actifs certifiés et un index synthétique interrogeable de 16 384 entrées. Chaque page renvoie au plus huit résultats. |
| Processus intelligents | 34 étapes natives réparties sur 55 blocs. Un essai structurel distinct a reconstitué 1 025 étapes. |
| Comptes natifs | 32 776 comptes inscrits au registre canonique. Un observateur en lecture seule a projeté séparément 131 073 comptes synthétiques. |
| État applicatif | 159 contrats Wasm et une tâche ont rempli le profil de 160 pages. Un essai Prague distinct est passé de 16 à 28 enregistrements EVM. |
| Composition | Huit niveaux d’appel synchrone sous Wasm et douze dans l’application Prague qualifiée. Un programme en lecture seule a repris 40 étapes sur cinq pages. |

Un essai mTLS distinct à quatre processus a mesuré 17,798 s pour huit expéditeurs concurrents avec des blocs à transaction unique et 3,268 s pour un bloc contenant huit paiements. Pour 129 entrées certifiées, une recherche avec production de preuve a pris 0,405 ms à la médiane, contre 0,021 ms pour une recherche SQLite indexée sur une connexion déjà ouverte. La preuve portable permet au lecteur distant de vérifier la réponse par rapport à son point de contrôle du catalogue. [Charges de travail et méthodes de référence](STELLAR-SCALE-FR.md)

## Reproduire les mesures

Utilisez une copie Linux contenant ce guide, Python 3.12 ou plus récent, libsodium, libseccomp, les dépendances Prague aux versions fixées et OpenSSL 3.5 ou plus récent avec les fournisseurs requis. Téléchargez les deux archives de l’exécution indiquée avec un compte ayant accès en lecture. L’argument `--source` sélectionne la version candidate archivée. La commande authentifie le ZIP et les ancrages, recompte les transactions, redémarre un nouvel observateur temporaire et chronomètre les preuves de portefeuille. Le matériel et la charge concurrente influencent les temps obtenus. [Historique](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47140874102/artifacts/15746140834) · [Ancrages obtenus séparément](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47140874102/artifacts/15745866150)

GitHub indique le 3 mars 2027 comme date d’expiration des deux archives Actions. Conservez les deux ZIP d’origine dans des archives sous le contrôle des opérateurs. Les mêmes commandes acceptent toute copie conforme aux empreintes publiées.

```bash
python -m pip install -r sovereign_compute/prague-requirements.txt
repo=MontrealAI/CRYPTOGENESIS
gh api "repos/$repo/actions/artifacts/15746140834/zip" > populated-continuity.zip
gh api "repos/$repo/actions/artifacts/15745866150/zip" > populated-pins.zip
echo '1c406d50957d54dc836492e3298166c1d6a8102bf92988f41e5b120edef0834e  populated-pins.zip' | sha256sum --check
python -m zipfile -e populated-pins.zip populated-pins
python -m qualification.populated_performance populated-continuity.zip \
  --source 41115a5a4383d9f4aab3ba38b0ec492114fb5c22 \
  --archive-sha256 374915702dbc1075b4fbb1e570c13e81143676564f69ce3a0e985ec2ed187706 \
  --head populated-pins/head.json --recovery-pin populated-pins/recovery-pin.json \
  --libcrypto /lib/x86_64-linux-gnu/libcrypto.so.3 > performance.json
```

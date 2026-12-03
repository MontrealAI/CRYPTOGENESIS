# Vérifier un achat de récupération d’archives

L’expérience R01 demande à un acheteur de récupérer des objets d’archives signés d’origine sur une liaison contrainte. Elle emploie de véritables lectures par plages, des flux Zstandard, des points de contrôle natifs conservés séparément, un achat en unités d’essai et un instrument d’acceptation réalisé à part. L’acheteur et les deux évaluateurs relèvent de la même organisation. Tous les prix et soldes de cette expérience sont exprimés en unités d’essai.

## Consulter les commandes d’origine

Le contrat `qualification/civilization_evaluation/contract.json` porte l’empreinte SHA-256 `ce59336d741e622d31d24bc908eff93bc72e9313ec37e7199e06b1a14498481c`. Le cahier des charges destiné aux solveurs et un exemple public se trouvent dans le même dossier. Toutes les méthodes peuvent utiliser les mêmes représentations littérales, compressées ou calculées par rapport à une base. Le compteur débite une fois le corps réellement reçu et les octets d’en-tête déclarés. Une même réponse peut servir deux destinataires autorisés. Chaque destinataire doit déjà posséder le dictionnaire authentifié requis pour le décodage relatif.

Le vérificateur compact emploie l’historique complet du domaine à cinq blocs et un extrait de treize fichiers provenant de l’archive à 4 719 blocs. Cet extrait contient le point de contrôle natif, le manifeste et onze pages d’état référencées. Le lecteur recalcule la racine et tous les engagements des pages. Pour la première chaîne, il vérifie les cinq blocs depuis la genèse. Pour la seconde, il vérifie l’état sélectionné à partir du point de contrôle conservé séparément. La relecture intégrale des 4 719 blocs possède ses propres preuves.

## Exécuter le vérificateur public

Utiliser Python 3.12, les dépendances du projet, SciPy avec HiGHS, NumPy et python-zstandard. Pour relancer un solveur, utiliser Linux avec `unshare`, des espaces de noms de montage et de réseau, `chroot` et `setpriv`. La vérification distincte du droit d’utilisation exige aussi Wasmtime 51 et le fournisseur de signatures post-quantiques. Depuis une copie du dépôt qui contient cet évaluateur, affecter à `packet` le chemin du dossier expérimental décompressé.

```sh
python -m qualification.civilization_evaluation.replay --packet "$packet"
python -m qualification.civilization_evaluation.replay --packet "$packet" --stage FC-C --rerun-solvers --output relecture-client.json
python -m qualification.civilization_evaluation.interruption --packet "$packet" --stage FC-C --output reprise-reelle.json
python -m qualification.civilization_evaluation.format_ablation --packet "$packet" --output formats-usuels.json
```

Le receveur régénère les paquets à partir de la valeur aléatoire publiée pour chaque étape. Il authentifie les objets du destinataire, relit les plages réellement demandées, applique les plafonds de transfert et vérifie les fichiers récupérés. Il compare la chaîne native et les pages d’état, puis vérifie le plan avec HiGHS et une énumération entière indépendante. Chaque décision lie les conditions enregistrées, le financement, l’instrument, la livraison et le rapport technique complet. Une nouvelle relecture possède ses propres durées et conserve les preuves d’origine.

L’essai de panne tue réellement un processus après l’écriture durable de la première réponse. Le receveur valide la commande, la plage sauvegardée et son empreinte indépendante. Il réutilise ces octets et télécharge les plages manquantes. Une commande étrangère, un octet modifié ou une plage tronquée doivent échouer. La réexécution de la commande d’un client conserve le paiement initial.

## Interpréter les résultats

Les huit cas de qualification de l’instrument initial ont donné six récupérations physiques et deux refus d’ordres irréalisables. L’instrument intégré, l’optimiseur exact indépendant et le véritable modèle de pointe sur la tâche initiale ont atteint le même minimum de 2 001 122 octets pour ces six commandes. Une commande différente a écrit et vérifié 1 729 944 octets d’origine avec 445 709 octets utiles et 288 octets d’en-tête. La commande défavorable sans capacité de transfert a échoué selon ses conditions initiales. Ces mesures couvrent les opérations et autorisations indiquées.

La qualification du successeur porte sur une tâche inédite avec deux destinataires. Dans un dossier de successeur effectivement achevé, `comparison.json` présente la comparaison appariée C–D, les témoins conventionnels, le modèle de pointe et le service réutilisé, l’essai de procédure E, les coûts inconnus et tous les échecs. Le seuil enregistré exige au moins 14 paires réalisables plus rapides sur 18, un coût complet inférieur d’au moins 10 % à C et une qualité exacte sur l’ensemble des cas. La liaison modélisée transporte un Mio par seconde avec 25 ms par requête. Les lectures physiques, la durée réelle, le temps processeur et les objets détenus sont mesurés séparément. La méthode conventionnelle en cache conserve sa victoire historique sur les 108 cas antérieurs et le refus de la récompense correspondante.

Le nouveau marché natif de capital a été observé ouvert à la hauteur 29 après une vente en unités d’essai, une utilisation sous licence et une dépense auprès du fournisseur. Le premier réviseur proposé occupait un rôle constitutionnel incompatible avec la fonction de réviseur du capital commercial. Avant les essais de confirmation, l’avenant a conservé la décision scientifique de reviewer-1 et confié la contresignature native distincte à reviewer-3. Le programme initial de 9 976 octets a été récupéré avec une autorisation de recherche du propriétaire. Le refus initial, le financement corrigé et les conditions d’inscription des constructeurs restent vérifiables séparément. L’incertitude temporelle porte sur ce matériel partagé, cette famille de cas et la liaison définie. L’échantillon ne représente pas des sites ou des marchés indépendants.

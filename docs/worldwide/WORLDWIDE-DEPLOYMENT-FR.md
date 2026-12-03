# Déploiement international

**Restriction de déploiement RC.6.** La sauvegarde Ubuntu horaire d’origine a démarré puis quitté avec le code 1 avant de consigner un instantané. La procédure par version décrit le complément local éprouvé et le modèle de l’unité qui lui succède. Avant de compter sur une reprise sans intervention, exigez sur le site visé une exécution planifiée validée puis une restauration jusqu’au repère conservé indépendamment. [État des sauvegardes par version](DISASTER-RECOVERY-FR.md#scheduled-backups)

<a id="international"></a>

## Mettre en service un groupe international

Choisissez un réseau d’essai convenu, financez la période d’exploitation et nommez une autorité pour chaque rôle. La cible internationale initiale prévoit sept validateurs, cinq voix pour certifier et trois témoins distincts. L’autre profil comporte quatre validateurs, trois voix et trois témoins. Dans les cérémonies publiées, la politique exigeait les trois témoins. La perte d’un témoin empêche un nouveau point de contrôle attesté même si le quorum de validateurs continue de certifier des blocs.

1. Recensez l’organisation, l’exploitant responsable, la région, le fournisseur, la machine, le réseau et le transporteur, le gardien des clés, le fournisseur de sauvegarde, l’équipe de relève, le canal de version et les dépendances cryptographiques partagées. Réutilisez le même identifiant pour une dépendance commune. Exercez sa perte.
2. Convenez de la version, de la genèse, de la topologie, de l’autorité de transport et de la politique des témoins avant l’installation des clés. Transmettez chaque empreinte par un canal indépendant de son archive. Chaque exploitant conserve ses identifiants.
3. Établissez des connexions natives directes mutuellement authentifiées entre identités inscrites. Limitez le port convenu aux sources inscrites et isolez administration et passerelles. Comparez la tête certifiée obtenue par des observateurs inscrits séparément.
4. Commencez sans valeur financière pendant une fenêtre approuvée. Mesurez finalité depuis l’admission, délais entre pairs, file de travail, mémoire, croissance du disque, trafic sortant, âge des sauvegardes, durée de restauration et coût mensuel complet. Consignez régions, topologie, charge, durée et quantiles.
5. Fixez les seuils avant la campagne. Exercez redémarrage, perte de réseau ou de fournisseur, témoin absent, restauration, neutralisation d’un signataire et remplacement gouverné. Recueillez les conclusions signées de chaque exploitant et les incidents ouverts. Consignez la disponibilité mesurée, la durée de reprise et le point de restauration des sites nommés avant de déclarer le groupe international opérationnel. [Contrôle préalable](../SOVEREIGN-DEPLOYMENT-PREFLIGHT.md) · [Performances](../SCALABILITY-AND-PERFORMANCE-FR.md)

Utilisez la [fiche publique de mise en service](site-evidence-template.json) pour consigner la topologie approuvée et les résultats observés. Cette fiche sert au compte rendu. La configuration du réseau inscrit provient de l’autorité du site.

<a id="roles"></a>

## Rôles et domaines de panne

| Rôle | Preuve à conserver par la partie responsable |
|---|---|
| Exploitant validateur | Identité inscrite, journal de vote durable, tête certifiée et procédure antiretour. |
| Autorité témoin | Chaîne et politique choisies séparément, historique vérifié et fragment signé. |
| Archiviste | Historique public immuable, empreintes, restauration hors site et calendrier de conservation. |
| Dépositaire de points de contrôle | Engagement actuel authentifié et ancrage précédent, diffusés séparément de l’archive. |
| Passerelle publique | TLS public et accès borné aux données vérifiées. Garder la signature privée. |
| Autorité de signature | Dispositif approuvé, contrôle par rôle, cérémonie des clés, sauvegarde et rotation. |
| Évaluateur de sécurité | Périmètre, révision, dépendances, constats, corrections et verdict authentifié. |
| Exploitant de recherche | Observation isolée, ressources mesurées et propositions examinées. |

Sur matériel dédié, consignez alimentation, relève hors bande, disques, médias et garde physique. En nuage, consignez fournisseur, région, compte de contrôle, administrateur de relève et droits sur volumes et instantanés. Deux régions dépendant du même compte en partagent le domaine de panne. Les organisations responsables choisissent leurs juridictions. Un agencement local ou CI ne mesure pas le réseau international.

## Dimensionner le stockage des travaux financés

Un historique sans valeur de 32 776 comptes a conservé ses engagements financés pendant deux mises à niveau approuvées. Un vérificateur installé séparément a relu les 4 719 blocs certifiés en 271,465 secondes. Lors d’un autre essai portant sur 257 tâches, quatre commanditaires ont engagé 1 090 unités d’essai. Quatre unités ont rémunéré le travail et 1 086 ont été rendues aux commanditaires. Les tâches réglées occupaient toujours leur espace réservé. La 258e tâche dépassait la réservation signée de 526 336 octets. Ces mesures permettent de choisir une charge de travail locale et d’en tester les besoins en stockage et en reprise. [Mises à niveau et reprise](../POPULATED-FRONTIER-CONTINUITY-FR.md) · [Capacité des tâches et coûts de consultation](../SPONSOR-BOUND-JOB-CAPACITY-FR.md)

<a id="research"></a>

## Séparer recherche et signature à Montréal et ailleurs

Le poste montréalais autorisé est `montrealaimachinev5`. L’exploitant local vérifie l’accès au gestionnaire systemd actif, au moteur OpenSSL 3.5+ approuvé séparément, à l’inscription et aux droits de garde. Il mesure localement processeur, mémoire, disque, réseau et matériel. Validateur et observateur utilisent le processeur. Réservez un autre compte et une tranche de ressources bornée à la recherche. Excluez du compte de recherche les répertoires de signature, points d’accès autorisés et secrets. Vérifiez les deux GPU depuis ce compte avant de déclarer un résultat GPU. [Services Ubuntu](../UBUNTU-TESTNET-SERVICES-FR.md) · [Travailleur défensif isolé](../EVOLUTION-PORTABLE-RESEARCH.md)

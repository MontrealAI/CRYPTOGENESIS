# AGIJobManager — qualification native reproductible de capacité v7

**Recherche TEST sans activation financière ni dépôt de fonds réels.**

La reconstruction indépendante utilise la source publique AGIJobManager `4d59ede09854e43b7c2928c8e8b2978fd01a3eb2`, solc 0.8.37 et OpenZeppelin 4.9.6. Les 249 unités sources et les quatre fichiers de compilation correspondent exactement, octet par octet, aux empreintes attendues. Seul le constructeur du contrat principal reçoit un paramètre explicite de domaine natif; le modèle du code exécutable déployé reste identique (24 477 octets).

L'expérience native isolée a atteint H43 : 18 créations réussies, 13 appels réussis et cinq refus attendus. La création d'AGIJobManager a consommé 5 638 446 gas. Deux travaux ont démontré le règlement et le remboursement. Les cinq réserves applicatives et le solde du jeton de règlement fictif détenu par le gestionnaire sont revenus à zéro.

La mémoire récente des reçus est bornée à 32 entrées. Le premier harnais renforcé a tenté à tort de relire 36 anciens reçus dans cette mémoire finale. Le correctif vérifie chaque reçu authentifié à sa hauteur certifiée d'origine, sans augmenter arbitrairement la mémoire. Voir [le protocole anglais](README.md).

La qualification du réseau distribué, des transactions Ethereum complètes et de la garde indépendante, ainsi que l'admission publique et la production, restent distinctes.

**Relecture corrigée et indépendante : RÉUSSIE.** Les 36 reçus ont été vérifiés à leur hauteur certifiée; les racines et la quantité totale correspondent exactement. La mémoire récente reste limitée à 32.

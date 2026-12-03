# Dépannage et soutien

<a id="troubleshooting"></a>

## Diagnostiquer à partir du symptôme

| Symptôme | Vérification | Action sûre et signal d’acceptation |
|---|---|---|
| La minuterie RC.6 attend, mais aucune archive vérifiée n’apparaît | Examiner l’identifiant d’invocation, le code de sortie et le journal du service de sauvegarde. `choose a real backup directory` correspond au cas observé du répertoire d’état dynamique. | Conserver la tête retenue et vérifier la version exacte et ses compléments avant de suivre la [procédure de reprise propre à la version](DISASTER-RECOVERY-FR.md#scheduled-backups). |
| Échec du manifeste ou de signature | Processus signataire, référence source, SHA, horloge, octets exacts. | Conservez les octets. Exigez la version revue obtenue séparément, l’empreinte originale et l’attestation. |
| Algorithme absent du diagnostic | Exécutable OpenSSL réel, fournisseur par défaut, bibliothèques et PATH de service. | Employez un moteur parallèle approuvé. Répétez le diagnostic sous le compte de service. Conservez le moteur système. |
| Configuration divergente | Rôle, chaîne, topologie, autorité de certification et fichiers existants. | Examinez la différence avec l’autorité d’inscription dans une nouvelle préparation, en préservant le signataire actif. |
| systemctl ne voit aucun gestionnaire | PID 1 et bus système de l’hôte autorisé. | Préparez sans privilège, puis remettez les fichiers validés à l’administrateur local. |
| Connexion refusée entre pairs | Adresse source autorisée, autorité, certificat de rôle, pare-feu, horloge et route. | Corrigez le trajet inscrit. Exigez un état authentifié et une tête certifiée avant de modifier l’admission. |
| Contrôle réussi mais tête immobile | Travaux admis en attente, quorum et tête indépendante. | Distinguez réseau inactif et quorum perdu; comparez les reçus de pairs et d’observateurs. |
| Témoin absent ou attestation périmée | Politique, heure, hauteur et dernier ancrage protégé. | Demandez des fragments récents et signés. Conservez tout conflit et exigez le quorum autorisé. |
| Disque, inœuds ou sauvegarde en alarme | Capacité libre, minuterie, droits de l’archive et copie hors site. | Ajoutez une capacité approuvée, restaurez dans un nouvel emplacement et comparez les engagements finaux. |

Pour un problème public, consignez version, système/architecture, fournisseurs, commande, heure, résultat public attendu et constaté, et reproduction. Utilisez le canal de sécurité du dépôt pour un constat sensible. Un exploitant indépendant peut déposer un avis signé dans le dossier 13 en identifiant la version réellement revue. Excluez secrets, données clients, topologie privée et données de portefeuille. [Signalement de sécurité](../../SECURITY.md) · [Dossier des exploitants indépendants](https://github.com/MontrealAI/CRYPTOGENESIS/issues/13)

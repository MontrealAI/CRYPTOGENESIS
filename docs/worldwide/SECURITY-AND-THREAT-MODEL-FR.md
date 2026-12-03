# Modèle de menace, garde et décisions en cas d’incident

<a id="threat-model"></a>

## Identifier ce que protège le quorum

Un certificat de validateurs authentifie un bloc selon les politiques actives chez son parent. Dans un ensemble fixe à 3 sur 4, deux quorums partagent au moins deux sièges. À 5 sur 7, ils en partagent au moins trois. Avec au plus un ou deux sièges byzantins respectivement, au moins un siège commun est honnête. Le signataire doit encore disposer d’une implémentation correcte, d’un parent authentifié et d’un journal durable préservant votes et verrous au redémarrage. Comptez les sièges compromis sur l’ensemble des tours concernés. L’absence du proposant prévu peut bloquer le profil facultatif à quorum direct. L’observateur relève la dernière hauteur certifiée et son engagement, le tour de proposition, les signataires et l’état d’un pair authentifié indépendamment. [Hypothèses du consensus](../EVOLUTION-CONSENSUS.md) · [Continuité du protocole](../NATIVE-PROTOCOL-CONTINUITY.md)

Les témoins signent les points de contrôle selon une politique distincte. Relevez seuil, membres, chaîne, heure, hauteur et engagement. Trois signatures de témoins, sept inscriptions de validateurs et dix processus de rôle constituent des observations différentes. Un certificat historique valide exige une référence obtenue indépendamment et l’heure appropriée à la décision de fraîcheur. Avant une nouvelle restauration, obtenez un engagement actuel et indépendant. [Vérification des témoins et archives](WITNESS-AND-ARCHIVE-GUIDE-FR.md#history) · [Rétablissement protégé du point de contrôle](../SOVEREIGN-PIN-FLOOR.md)

<a id="security-domains"></a>

## Repérer les autorités communes avant de compter les sites indépendants

| Dépendances pouvant tomber ensemble | Éléments à relever par l’exploitant et l’évaluateur |
|---|---|
| Administration ou hébergement | Identifiez l’organisation et les personnes responsables de chaque validateur, témoin, registre et archive. Relevez locataire infonuagique, fournisseur d’identités privilégiées, automatisation, électricité, réseau et responsable de reprise. Deux régions d’un même compte peuvent avoir le même administrateur. |
| Signature et récupération | Identifiez politique de garde, dispositif ou instance logicielle, fournisseur, aléa, micrologiciel, dépositaire des sauvegardes et autorité de restauration. Gouvernance et vote du validateur natif emploient des transcriptions distinctes sous la politique de clés en vigueur. Consignez les moyens de garde communs à ces fonctions. [Périmètre de la garde](../SOVEREIGN-CUSTODY.md) |
| Transport et horloges | Consignez séparément l’autorité de certification, l’identité du certificat terminal, la topologie inscrite, le journal de renouvellement et son engagement approuvé. Les signatures postquantiques du registre ne qualifient pas le transport. Une autorité de certification ou une source de temps commune peut interrompre plusieurs sites. [Renouvellement et limites du transport](../EMERGENCE-TRANSPORT-RENEWAL.md) |
| Publication et supports de reprise | Un seul compte peut substituer ensemble manifeste, archive et engagement terminal. Authentifiez publication et source, obtenez séparément l’engagement du gardien autorisé, puis comparez le rejeu d’un nouvel observateur. Identifiez qui peut modifier la sauvegarde chiffrée et le seuil historique conservé indépendamment. [Vérification de la publication](VALIDATOR-OPERATOR-GUIDE-FR.md#release) · [Reprise](DISASTER-RECOVERY-FR.md#recovery) |

<a id="incident-evidence"></a>

## Réagir aux symptômes observés

| Symptôme | Action immédiate et preuves publiques | Condition de reprise |
|---|---|---|
| Deux têtes signées à la même hauteur, ou un signataire restauré en deçà de son vote enregistré | Suspendez le signataire concerné, conservez son journal d’origine en lecture seule et gardez les deux certificats publics, la composition du groupe, la révision candidate et le parent. Soumettez la remise en service à un double contrôle. | Le vérificateur établit la chaîne authentifiée et le dernier vote permis. Le responsable de garde et un évaluateur indépendant acceptent une récupération préservant les verrous de vote. |
| Un nouvel observateur relève une hauteur inférieure, une politique inattendue ou un témoin absent | Conservez les deux enveloppes publiques, engagements attendus, source de temps, seuil configuré et dernier engagement retenu. Préservez le pointeur accepté. | Les témoins inscrits fournissent les preuves fraîches requises et le rejeu rejoint la tête approuvée séparément. |
| Un renouvellement de certificat laisse le processus en marche et déconnecté | Relevez empreintes, validité, autorité de certification, empreinte de topologie, phase approuvée et résultat de négociation. Consultez un autre pair inscrit. | L’engagement de renouvellement correspond, la liaison authentifiée revient et l’observateur voit un successeur certifié ou l’état au repos attendu. |
| Le fournisseur installé refuse une signature exigée, ou le manifeste et la source divergent | Isolez la version ou le rôle de signature concerné. Conservez diagnostic public, empreinte du paquet, version du fournisseur et horodatage. | Une version révisée correspond à l’artefact authentifié indépendamment, les deux suites passent pour cette politique et le rejeu rejoint l’engagement conservé séparément. |

Le responsable d’incident peut suspendre l’admission locale et préserver les preuves. Un second gardien nommé examine la récupération ou le retrait, puis un observateur indépendant vérifie le résultat. Gouvernance, changement de membres et activation financière conservent leurs autorités propres. Pour une vulnérabilité présumée, utilisez le signalement privé de GitHub si disponible, sinon un canal privé permettant de joindre le propriétaire. Fournissez la révision, la plateforme, les versions et les comportements attendu et observé, expurgés, dans un environnement autorisé. Conservez clés privées, identifiants, renseignements clients et écritures financières réelles dans le dépôt de preuves protégé de l’organisation. [Signalement de sécurité](../../SECURITY.md) · [Autorité de mise en service](PRODUCTION-COMMISSIONING-FR.md#financial)

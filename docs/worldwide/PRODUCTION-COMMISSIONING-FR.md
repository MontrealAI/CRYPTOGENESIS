# Mise en service de production et sécurité

<a id="security"></a>

## Modèle de menace et évolution cryptographique

Le [guide de sécurité et de gestion d’incident](SECURITY-AND-THREAT-MODEL-FR.md#threat-model) aide à attribuer la garde, repérer les risques communs et déterminer quand un signataire peut reprendre. Consultez le [guide d’évolution cryptographique](CRYPTOGRAPHIC-EVOLUTION-FR.md#crypto-evolution) avant le renouvellement, la migration ou le retrait d’une clé ou d’une famille.

Pour les profils 3-sur-4 et 5-sur-7 observés, la sûreté suppose respectivement un ou deux validateurs byzantins au maximum, la vérification honnête des parents certifiés et un journal de vote durable empêchant les votes incompatibles. Connectivité, changements de proposant, disponibilité des témoins nécessaires, empreintes récentes indépendantes, moteurs et défaillances communes des fournisseurs ou gardes ont leurs propres hypothèses. Testez le protocole précis. Le profil optionnel à proposant rotatif et quorum direct peut attendre indéfiniment un proposant absent. [Périmètre de sécurité](../../SECURITY.md) · [Consensus](../EVOLUTION-CONSENSUS.md)

Pour une transition cryptographique, recensez signatures, portefeuilles, consensus, témoins, archives et fournisseurs communs. Exigez l’autorisation de propriété et de gouvernance prévue, démontrez la possession des clés de relève, fixez un point d’activation certifié, répétez le retrait avec obligations ouvertes et vérifiez la garde et le renouvellement des engagements historiques. Consignez la reprise prévue et l’acceptation indépendante avant admission. Les candidats de recherche et les essais fournisseurs conservent leur qualification. [Évolution gouvernée](../UNIVERSAL-EVOLUTION.md) · [Profil qualifié](../SOVEREIGN-PQ-ONLY-LAUNCH.md)

<a id="financial"></a>

## Autoriser un profil financier de production

**Décision financière : NO-GO.** Le dossier doit lier code, environnement, topologie, genèse, contrôles monétaires, manifeste signé, fournisseurs et dispositifs au profil financier précis. Exploitants et témoins externes, responsables de garde et évaluateurs cryptographiques, moteurs, sécurité, finances, droit et reprise authentifient leurs décisions. L’autorité monétaire rapproche offre, frais et chaque séquestre ou dette selon la constitution confidentielle approuvée. Exigez la décision d’activation distincte et authentifiée du propriétaire avant toute exposition de fonds. Monnaie de base, Compute et commerce Assets/Frontier Capture exigent une décision propre. Une signature de rejeu ne confère aucun pouvoir de dépenser. [Critères de lancement](../SOVEREIGN-GATES.md) · [Mise en service externe](../SOVEREIGN-EXTERNAL-REVIEW.md)

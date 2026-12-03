# Témoins, observateurs et archives publiques

<a id="observer"></a>

## Exploiter un observateur sans clé de signature

Inscrivez un certificat lecteur distinct dans la topologie native. « Sans clé de signature » concerne le registre : l’observateur utilise son propre identifiant mTLS. Rendez inaccessibles les clés des validateurs et témoins. Le service lit les certificats publics et écrit un reçu de santé. Obtenez autorité, topologie, genèse et tête actuelle par des canaux fiables indépendants. Amorcez l’observateur vide à la genèse approuvée ou fournissez le préfixe public complet validé jusqu’à un point ultérieur. [Installation, autorisations et surveillance](../UBUNTU-TESTNET-SERVICES-FR.md)

<a id="history"></a>

## Vérifier propriété et règlement historiques

Le bloc de vérification de version a téléchargé et authentifié l’archive à quatre validateurs. Conservez l’identité de chaîne, l’empreinte de la politique des témoins et l’heure historique du relevé distinct du validateur de retour. HISTORY_CHAIN, HISTORY_POLICY et HISTORY_TIME sont ces trois valeurs exactes. Vérifiez aussi le reçu spécifique au compte, actif, travail ou transfert revendiqué. Un solde final seul n’identifie pas un paiement donné. [Journal du validateur](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47042889153/job/144045186944) · [Groupe de sept](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47042889153/job/144050112851)

```bash
: "${HISTORY_CHAIN:?}" "${HISTORY_POLICY:?}" "${HISTORY_TIME:?}"
"$PYTHON" -I -m zipfile -e "$ASSETS/cross-host-4.zip" "$PWD/history-4"
"$PYTHON" -I -m qualification.hosted_replay "$PWD/history-4" \
  --chain-id "$HISTORY_CHAIN" --policy-digest "$HISTORY_POLICY" --at-unix "$HISTORY_TIME"
```

Le rejeu historique de RC.5 confirme la hauteur 3, sept reçus de rôle signés et des soldes de 72 et 28. L’archive à sept validateurs contient dix reçus de rôle. Cette heure historique convient à l’audit rétrospectif. Un nœud qui rejoint le réseau exige un point de contrôle actuel et autorisé. Partager l’administration de l’archive et des empreintes laisse une dépendance commune. [Vérificateur historique](../HOSTED-CEREMONY-REPLAY.md)

<a id="witness"></a>

## Autoriser et conserver un point de contrôle

Un témoin autorisé vérifie la politique exacte et choisit la tête indépendamment. Il rejoue l’archive avant de signer l’énoncé commun liant chaîne, hauteur, tête, état et période de validité. Le collecteur assemble les fragments publics concordants. Chaque lecteur vérifie la fraîcheur avec une horloge fiable et son ancrage antérieur puis conserve séparément le nouvel ancrage. ARCHIVE désigne le registre public, POLICY la politique, CHECKPOINT l’attestation signée, WITNESS_PIN l’empreinte de politique obtenue indépendamment, MIN_HEIGHT la hauteur minimale exigée localement. Utilisez un répertoire de travail neuf. [Inscription et signatures des témoins](../HISTORY.md)

```bash
: "${ARCHIVE:?}" "${POLICY:?}" "${CHECKPOINT:?}" "${WITNESS_PIN:?}" "${MIN_HEIGHT:?}"
"$PYTHON" -I -m cryptogenesis.history verify "$ARCHIVE" --policy "$POLICY" --policy-digest "$WITNESS_PIN" \
  --checkpoint "$CHECKPOINT" --minimum-height "$MIN_HEIGHT" --anchor-out newly-verified-anchor.json
```

Lors des vérifications suivantes, ajoutez `--previous` avec l’ancrage protégé précédent. Conservez l’expiration, les versions des fournisseurs et les approbations. Refusez un conflit, un quorum insuffisant, un franchissement du plancher de confiance ou une preuve expirée. Figez les fichiers litigieux et demandez une attestation authentifiée aux autorités inscrites.

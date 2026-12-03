# Reprise après sinistre

<a id="recovery"></a>

## Sauvegarder et restaurer l’historique public

Utilisez le kit opérateur authentifié et son paquet Python associé. GENESIS désigne la genèse native approuvée, SEALS les rondes publiques certifiées, PIN_FILE la tête publique retenue séparément avec identité, hauteur et tête, ARCHIVE_ROOT la destination des sauvegardes publiques, RESTORE_PARENT un répertoire de relève accessible en écriture. Les archives de rondes natives et les registres JSONL attestés ont des vérificateurs distincts. Confirmez que le site utilise ce profil natif.

```bash
: "${GENESIS:?}" "${SEALS:?}" "${PIN_FILE:?}" "${ARCHIVE_ROOT:?}" "${RESTORE_PARENT:?}"
test -d "$RESTORE_PARENT"
test ! -e "$RESTORE_PARENT/observer"
"$PYTHON" -IB "$KIT/qualification/testnet_history_ops.py" health --genesis "$GENESIS" --seals "$SEALS" --pin "$PIN_FILE"
"$PYTHON" -IB "$KIT/qualification/testnet_history_ops.py" backup --genesis "$GENESIS" --seals "$SEALS" \
  --pin "$PIN_FILE" --archive-root "$ARCHIVE_ROOT"
"$PYTHON" -IB "$KIT/qualification/testnet_history_ops.py" recover --archive-root "$ARCHIVE_ROOT" \
  --pin "$PIN_FILE" --observer "$RESTORE_PARENT/observer"
```

Comparez identité, hauteur certifiée, tête et racine d’état au point de contrôle et à l’observateur indépendant. Copiez la sauvegarde publique hors site puis restaurez-la sur un autre système autorisé dans un nouvel emplacement. Mesurez la perte de données maximale (RPO), le délai de rétablissement (RTO) et le coût opérateur. Un lien physique ou instantané sur le même disque en partage le risque. La sauvegarde publique sert à un observateur. La garde conserve séparément les données de reprise privées.

<a id="incident"></a>

## Contenir, rétablir et mettre à niveau

1. Préservez les entrées signées, la dernière tête acceptée indépendamment, l’heure, la commande précise et les obligations ouvertes. Calculez l’empreinte des preuves publiques. Communiquez les éléments restreints par les canaux inscrits.
2. Si l’observateur détecte des successeurs certifiés incompatibles, suspendez l’admission et mettez les preuves en quarantaine. Si la continuité d’un signataire est incertaine, neutralisez-le avant tout remplacement. Avisez le responsable d’incident et les témoins indépendants.
3. Reconstruisez un observateur sans clé de signature depuis les preuves hors site, comparez sa tête, puis vérifiez les obligations ouvertes et leur règlement unique. Exigez la confirmation du dépositaire indépendant et une décision de reprise autorisée.
4. Pour une mise à niveau, vérifiez la nouvelle version signée et préparez-la sous une racine distincte. Sauvegardez le registre public, testez le repli logiciel et la compatibilité avec l’état finalisé. Si la transition gouvernée est activée, reprenez vers l’avant selon ses règles. Ne rembobinez ni le signataire ni une transition d’époque. [Reprise gouvernée](../NATIVE-PROTOCOL-CONTINUITY.md) · [Remplacement d’un validateur](../VALIDATOR-REPLACEMENT.md)

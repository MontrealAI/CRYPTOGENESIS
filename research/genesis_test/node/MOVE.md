# Move to a new machine · Changer d’ordinateur

**Observer.** Join again with a commissioned kit or restore an observer backup
against the separately held floor. A restored observer never becomes a signer.
The offline kit shows the last historical change and first counted duty only.

**Validator.** Only on the replacement host, join with the commissioned kit.
In a dedicated operator account run the following after sync. Use an unused
target outside both NODE and the observer home. Protect its parent with mode 0700.

```bash
umask 077
mkdir -m 700 "$HOME/standby"
bash node dashboard --standby "$HOME/standby/incoming"
```

Open **Move to a new machine**. Create fresh keys once. Send only
`policy-public.json` to the approved governance intake. Place the approved
`proposal.json` (body and approvals) in the incoming directory. Check the move,
compare the old and new seat, canonical policy hash and raw proposal hash against
independent records. Confirm only that request. Give only the resulting
`possession-<proposal SHA-256>.json` to the authorized intake for certification.
Never post these files to GitHub. Keep wallet-1.json private on this host.

Stop on any disagreement. After interruption reopen the same standby session and
check again. Before certification there is no new seat. Activation here means
membership in the certified roster. This console cannot enable voting. The
authorized native validator service must independently catch up, replay any
persisted seal, verify retirement and use exclusive custody of the new key
and journal in place. Do not promote a disk copy. Check again after a new block
to see the first height with both a precommit and certificate from this policy.
No public validator intake or commissioned service is included.

**Observateur.** Rejoignez le réseau avec une trousse autorisée ou vérifiez la
sauvegarde avec le point de contrôle conservé séparément. La restauration ne
confère aucun droit de signature. La trousse hors ligne montre un exemple passé.

**Validateur.** Sur la nouvelle machine synchronisée, utilisez les commandes
ci-dessus avec un compte dédié. Choisissez un dossier neuf hors du nœud et de
l’observateur. Ouvrez **Passer à un nouvel ordinateur**. Créez les clés une seule
fois. Transmettez uniquement `policy-public.json` au service de gouvernance.
Placez `proposal.json` dans le dossier de relève. Comparez les sièges et les deux
empreintes au registre indépendant avant de confirmer. Transmettez uniquement
la preuve publique de possession au service autorisé. Gardez les clés sur place.

Après une interruption, rouvrez la même session et revérifiez. En cas de doute,
laissez la signature arrêtée. Seul le registre certifié établit la relève.
La console ne vote jamais. Le service de validation autorisé doit vérifier les
certificats durables, le retrait et la garde exclusive des clés et du journal.
N’activez jamais une image disque. Revérifiez le premier vote comptabilisé après
un nouveau bloc. L’admission publique reste fermée.

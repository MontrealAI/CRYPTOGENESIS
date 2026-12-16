# Four seats, five operators · Quatre sièges, cinq exploitants

**HOLD · En attente.** This is a private exercise plan. No invitations, network opening or enrollment. Valueless TEST only. No reward or conversion to SOV. No roster growth. No launch condition.

**Exercice privé en préparation.** Aucune invitation, ouverture ou admission. TEST sans valeur, sans récompense ni conversion en SOV. Le nombre de sièges reste fixe. Aucun effet sur les conditions de lancement.

## 1. Authorize and prepare · Autoriser et préparer

The Deployment Authority must identify the approved private intake and scope. The site coordinator obtains five overlapping C$0 acceptances for separately administered machines, a community payer and recipient, one independent witness administrator and an operator responsible for coordination and shutdown. Keep authorizations, custody, site identifiers, transport credentials, personal information and addresses in that private process. Dotty’s Ubuntu staging is a different task. One host with five VMs earns no independent credit.

L’autorité de déploiement doit confirmer le canal privé et le périmètre autorisés. Le responsable des sites confirme cinq machines sous administrations distinctes pendant la même période, à coût supplémentaire nul, un payeur de la communauté, un destinataire, un responsable indépendant des attestations et un responsable de la coordination et de l’arrêt. Garder les autorisations, les identités, les accès et les adresses dans ce canal. La préparation d’Ubuntu par Dotty demeure séparée. Cinq machines virtuelles sous une seule administration ne suffisent pas.

Use the existing **SOVEREIGN-TEST-Validator-EN-FR.zip** only after locally checking SHA-256 `ba0ff689a091b9c0ae32bd0420508e336badefd12fddcc17eeb8685381008100`. Read guide-en.html or guide-fr.html. On each isolated Linux x86-64 machine use a private account, install offline, verify the example and create a fresh policy. The bundled archive and its fixed six-block audit belong to a different chain. Its old browser note predates #196. For this exercise use the common profile and audit below.

Contrôler le SHA-256 de la trousse avant extraction. Lire guide-fr.html. Chaque exploitant installe hors ligne, vérifie l’exemple et crée ses propres clés sur son hôte Linux x86-64 isolé. L’archive de six blocs de la trousse concerne une autre chaîne. Sa note sur le navigateur précède le changement de la demande #196. Pour cet exercice, utiliser le profil commun et le contrôle ci-dessous.

```bash
umask 077
bash run install
mkdir -m 700 "$HOME/pilot-custody"
bash run keys "$HOME/pilot-custody/seat"
```

Each operator retains exclusive custody of wallet-1.json, a durable vote journal and protected backup. Transmit only policy-public.json and its independently confirmed SHA-256 via the approved route. Transport enrollment is separate. Never clone or roll back signer state. Use the same approved runtime, genesis and pinned profile on all machines. Verify the admitted peer transport and a single active signer per seat before enabling any duty. The fifth machine catches up as an enrolled non-voting peer. It can prove possession only for the exact reviewed replacement.

Chaque exploitant garde son fichier wallet-1.json, son journal de votes durable et sa sauvegarde sous contrôle exclusif. Seuls policy-public.json et son empreinte confirmée séparément passent par le canal approuvé. L’accès au transport est distinct. Ne jamais cloner ni restaurer une version antérieure du journal de signature. Vérifier partout les mêmes logiciels, origine et profil, le transport privé autorisé et un seul signataire actif par siège. Le cinquième hôte rattrape l’historique sans droit de vote. Sa preuve de possession vise uniquement le remplacement examiné.

Run from this directory with the installed wheel. Replace names with the exact admitted IDs. These checks validate key material and roster correspondence only.

Depuis ce répertoire, utiliser la roue installée et les identifiants exacts des exploitants. Ce contrôle confirme la concordance des politiques publiques. Il ne prouve pas l’indépendance des machines.

```bash
"$PY" -IB cohort.py "$PROFILE" "$PROFILE_PIN" "$E" \
  --policy "$A" "$A_FILE" "$A_SHA" --policy "$B" "$B_FILE" "$B_SHA" \
  --policy "$C" "$C_FILE" "$C_SHA" --policy "$D" "$D_FILE" "$D_SHA" \
  --policy "$E" "$E_FILE" "$E_SHA"
```

## 2. One continuous history · Un seul historique

| Step | Evidence required | Preuve attendue |
| --- | --- | --- |
| Baseline | Agree the binding, first witness checkpoint, roster A–D, admission records, exact runtime, archive origin and recovery floor out of band. Record C on a precommit and certificate. | Confirmer séparément les empreintes, le premier point attesté, les quatre sièges, les admissions, les logiciels, l’origine et le dernier état à préserver. Observer C dans le préengagement et le certificat. |
| Disconnect | Stop C cleanly. With A, B and D, fund two fresh wallets. Require one certificate and precommit without C. Record stop and tip independently. | Arrêter C proprement. Financer deux nouveaux portefeuilles avec A, B et D. Relever un certificat et un préengagement sans C, l’arrêt et la tête attestée. |
| Quorum | With C still offline, stop B. Submit one 7 TEST payment to the second address. Record ID and unchanged certified tip and balances across attempted rounds. No finalized display or receipt. | C restant hors ligne, arrêter B. Envoyer 7 TEST à la deuxième adresse. Conserver l’identifiant, la tête et les soldes inchangés pendant les tentatives. Aucune finalisation affichée. |
| Resume | Rejoin B with its journal. Retry the identical bytes if needed. Require D in both precommit and certificate. Verify one debit of 16, one credit of 7 and fee of 9. Save before.json. Recover C from its journal, verify catch-up and record a later duty. | Réintégrer B avec son journal. Renvoyer les mêmes octets au besoin. Exiger D dans les deux preuves, un débit de 16, un crédit de 7 et des frais de 9. Garder before.json. Rétablir C avec son journal et confirmer son rattrapage puis un vote ultérieur. |
| D → E | Obtain the governed 3-of-4 approval and E’s two possession signatures. Require the outgoing roster including D to certify the exact change. Save change.json. Verify no balance change. Fence D, remove its transport authorization, retain its last journal, and independently confirm the new roster before E votes. | Obtenir trois approbations sur quatre et les deux preuves de possession de E. Exiger le certificat du groupe sortant avec D. Conserver change.json. Soldes inchangés. Isoler D, retirer son accès, garder son dernier journal et confirmer le nouveau groupe avant le premier vote de E. |
| Return | Send 3 TEST back. Require E in both proofs, no D, exactly one debit of 12, credit of 3 and fee of 9. Save after.json. Use a fresh client and the pre-change browser. Reopen all three receipts after restart. Verify retired-seat refusal using an offline negative control, without asking D to sign again. | Renvoyer 3 TEST. Exiger E dans les deux preuves, aucune signature de D, un seul débit de 12, un crédit de 3 et des frais de 9. Conserver after.json. Vérifier les trois reçus après redémarrage depuis un navigateur neuf et celui d’avant le changement. Vérifier le refus hors ligne sans faire signer D de nouveau. |

If a specific signer is absent from a valid quorum, record that duty as unobserved. Do not lower quorum, force selection, discard adverse results or change genesis. Compare each checkpoint and tip across hosts. Require independent timing and outage evidence, the prior journal floor, retirement and custody observations. Absence of a signature alone proves none of those facts.

Si un signataire manque dans un quorum valide, noter que sa participation reste à confirmer. Ne pas réduire le quorum, imposer la sélection, écarter les incidents ni changer l’origine. Comparer les points de contrôle sur chaque hôte. Les horaires, les interruptions, le dernier journal, la mise hors service et la garde des clés exigent des observations indépendantes. Une signature absente ne suffit pas.

## 3. Independent replay · Relecture indépendante

Use a clean verifier with no signers. Provide a read-only directory with binding.json, profile.json, history.jsonl, 1.json through N.json, fresh head.json, full seal-1.json through seal-N.json from the same history, and the exact unmodified GET proof response bodies before.json, change.json, after.json. Keep headers and trailing line breaks out of those response files. Obtain the SHA-256 of pilot.json independently from the witness. No keys or host records go in this directory.

Sur un poste de vérification vierge sans clés, réunir les fichiers ci-dessus en lecture seule. Les trois réponses JSON sont les octets originaux sans en-têtes ni saut de ligne ajouté. Obtenir séparément le SHA-256 de pilot.json auprès du témoin. Ne joindre aucune clé ni donnée privée des sites.

| pilot.json fields | Meaning · Sens |
| --- | --- |
| binding, history | SHA-256 of exact binding.json and history.jsonl files · octets exacts des fichiers |
| chain, profile, first | TEST chain ID, profile pin, SHA-256 of canonical first checkpoint without LF · chaîne, empreinte du profil, SHA-256 du premier point canonique sans saut de ligne |
| head | SHA-256 of canonical head.json without LF · tête courante canonique sans saut de ligne |
| before, change, after | Three transaction IDs, in order · trois identifiants de transaction dans l’ordre |
| returning, outgoing, incoming | Identities of C, D, E · identifiants de C, D et E |
| entrant | SHA-256 of E’s exact policy-public.json including LF · fichier original de E avec saut de ligne |
| duty_heights | Array of three increasing integer heights with C present in both proofs, absent from both, present again in both · trois hauteurs croissantes avec présence, absence et retour de C dans les deux preuves |

```bash
"$PY" -IB audit.py --pilot "$EVIDENCE" "$WITNESS_MANIFEST_SHA256"
```

The audit checks the certified ledger and native round seals separately, each transfer and fee, receipt bytes, duties, membership and terminal state. Record test build, independent administration and operator acceptances separately. Do not combine archives. Escalate discrepancies privately. Seek approval for another replacement only after the evidence supports it. Expansion needs separate same-chain evidence.

Le contrôle vérifie séparément le registre certifié et les preuves de tours, les paiements et frais, les reçus, les votes, le remplacement et l’état final. Consigner à part la version déployée et les attestations d’administration distincte. Ne pas assembler des historiques. Signaler les écarts en privé. Une autre relève nécessite des résultats suffisants et une autorisation. L’augmentation du nombre de sièges exige sa propre preuve sur la même chaîne.

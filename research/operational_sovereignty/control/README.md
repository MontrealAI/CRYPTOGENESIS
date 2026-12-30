# GENESIS CONTROL Ω · R3.15 review

This is the offline review mode of the existing #434 interface. All instructions, signatures and receipts in this exercise belong to isolated, valueless TEST origins. A role selection changes the explanation. It cannot confer authority. No network calls, key entry, biometric data, credential handling, transaction transport or persistent storage. Private builds contain protected source text and evidence. Never commit them.

Ce mode d’examen hors ligne enrichit l’interface existante nº 434. Tous les actes, signatures et reçus de l’essai appartiennent à des origines TEST isolées et sans valeur. Le choix du rôle change l’explication et ne confère aucun pouvoir. Aucune connexion, saisie de clé, biométrie, gestion d’identifiants, transmission d’actes ou conservation persistante. Les versions privées contiennent des textes et justificatifs protégés. Gardez-les hors du dépôt.

## Quickstart

1. Open the local HTML. Choose a role under **Decisions**. Select a task. Check the proposed terms, alternatives, phase, signers, cost, exclusions and language. Review any exported preference before leaving. A preference remains unsigned. Editing the scope invalidates the current preference.
2. In a protected build, open **TEST histories**. Choose the intended origin first. Read the same record from different perspectives. Compare payments against one claim. For a missing response, choose the original effect, compare its file locally and confirm the pinned history using the separate native audit. Retain conflicting evidence and hold the affected act. Never retry a certified installment.
3. **Handoff · #433** is an earlier history. Preserve its original identifiers. **Sources** connects clauses, assurance schedules and cases both ways, with separate filters for precise references and context. Local fragments such as #ref=12.6 open a record. The unsigned English source and the bilingual interface establish no controlling language.
4. **Lost access?** opens an unsent request outline without login. Verify the independent intake route separately. Keep personal evidence outside this tool. A request starts no clock here and grants no authority.
5. **Operating trials** preserves the 20 supplied prompts and records observations separately from qualification. **Workload** compares methods across eight role groups. Use matched demand, risk and protections. Include setup, advance orders, approval, support, recovery, renewal and exit. Count a person’s time once. Leave unknown fields blank. Export before closing.
6. Use Tab, Enter and Escape for navigation, selection and dialogs. **Français** switches languages without changing the selected record.

## Démarrage

1. Ouvrez le fichier HTML local et choisissez **Français**. Dans **Décisions**, choisissez votre rôle et une tâche. Vérifiez les conditions proposées, les options, la phase, les signataires, les coûts, les exclusions et la langue. Relisez tout avis exporté. L’avis demeure non signé. Modifier la portée invalide l’avis courant.
2. Dans une version protégée, ouvrez **Historiques TEST**. Choisissez d’abord la bonne origine. Consultez le même dossier sous plusieurs angles. Rapprochez les paiements d’une seule créance. Si une réponse manque, retrouvez l’effet initial, comparez son fichier localement et confirmez l’historique de référence avec l’audit natif distinct. Conservez les preuves divergentes et suspendez l’acte touché. Ne répétez jamais une tranche certifiée.
3. **Transition · nº 433** conserve ses propres identifiants historiques. **Sources** relie clauses, annexes et cas dans les deux sens. Distinguez les références précises du contexte grâce aux filtres. Un fragment local comme #ref=12.6 ouvre une fiche. Ni la source anglaise non signée ni l’interface bilingue n’établissent la langue faisant foi.
4. **Accès perdu ?** prépare une demande sans authentification ni envoi. Vérifiez séparément la voie de réception indépendante. Gardez les preuves personnelles hors de l’outil. La demande ne déclenche ici aucun délai et ne confère aucun pouvoir.
5. **Essais opérationnels** conserve les 20 consignes fournies. Les observations demeurent distinctes de la qualification. **Charge de travail** compare les méthodes pour huit groupes de rôles, à demande, risque et protections équivalents. Incluez préparation, ordres préalables, approbation, soutien, rétablissement, renouvellement et sortie. Comptez le temps de chacun une seule fois. Laissez les inconnues en blanc. Exportez avant de fermer.
6. Tab permet de naviguer, Entrée de choisir et Échap de fermer les boîtes de dialogue. Le changement de langue conserve le dossier sélectionné.

## Build and verify / Génération et vérification

Use Python 3.10 or later and the matching adjacent engine. Run these commands from this folder. The first build contains no private input. Use existing Playwright, Chromium and axe-core installations. CHROMIUM_PATH and AXE_PATH may identify explicit local binaries and scripts.

Utilisez Python 3.10 ou une version ultérieure et le moteur correspondant du dossier voisin. Exécutez ces commandes depuis ce dossier. La première version ne contient aucune donnée privée. Utilisez les installations existantes de Playwright, Chromium et axe-core. CHROMIUM_PATH et AXE_PATH peuvent désigner les fichiers locaux.

~~~sh
python3 build.py "$PUBLIC_HTML"
node test-control.cjs "$PUBLIC_HTML"
~~~

For the protected build, use the extracted R3.15 review root, authenticated #433 binder, three audited native origins and two separate installed histories. The SHA-256 map must come from a separately checked inventory. Its keys are profile/file, with installed- prefixed to installed profiles. For each origin include origin, summary.json, audit.json and numbered history files. Omit --binder when no historical evidence is available. The full browser test below expects that binder.

Pour la version protégée, utilisez le dossier extrait du projet R3.15, le dossier authentifié nº 433, les trois origines natives vérifiées et les deux historiques d’installation distincts. Le registre SHA-256 doit provenir d’un inventaire vérifié séparément. Ses clés suivent la forme profil/fichier avec le préfixe installed- pour les profils installés. Pour chaque origine, incluez origin, summary.json, audit.json et les fichiers numérotés. Omettez --binder si le dossier historique manque. L’essai complet ci-dessous suppose sa présence.

~~~sh
python3 build.py "$PRIVATE_HTML" --review-root "$REVIEW" --binder "$BINDER" \
  --histories "$HISTORIES" --installed "$INSTALLED" --pins "$PINS"
TEST_HISTORIES="$HISTORIES" TEST_INSTALLED="$INSTALLED" node test-control.cjs "$PRIVATE_HTML"
~~~

The builder checks digest pins, parent and state continuity, supply, partial amounts, approval references and role counts against the supplied audit. It does not independently verify signatures. Use the native verifier, its separate audit and the receipt lookup before relying on TEST output. Browser checks cover automated component behavior only. Real users, assistive technology, devices, independent operation and release acceptance require separate evidence.

La génération vérifie les empreintes, l’enchaînement des blocs et des états, la masse, les montants partiels, les références d’accord et les comptes par rôle en lien avec l’audit fourni. Elle ne vérifie pas elle-même les signatures. Utilisez le vérificateur natif, l’audit distinct et la recherche de reçus avant de vous fier au résultat TEST. Les essais automatisés portent sur le composant. Les utilisateurs réels, les aides techniques, les appareils, l’exploitation indépendante et l’acceptation de la version exigent des preuves distinctes.

## Reading the results / Lecture des résultats

A preference is an unsigned local draft. A history is a read-only snapshot of certified TEST results. Distinguish a funding envelope, an exact advance order, a standing grant and a fresh decision on the balance. The projection derives `instrumentKind` from the certified terms, `decisionBasis` from those terms and the action, and `lossExceptionUsed` from the admitted execution route. The original capacity code can be shared by different methods. The legacy event flag `standing` marks only an execution preserved during quorum loss. Never use that flag to classify the original method.

Un avis est un brouillon local non signé. Un historique est une copie en lecture seule de résultats TEST certifiés. Distinguez l’enveloppe de financement, l’ordre préalable exact, l’autorisation permanente et un nouvel accord sur le solde. La vue déduit `instrumentKind` des modalités certifiées, `decisionBasis` des modalités et de l’acte, et `lossExceptionUsed` de la voie d’exécution admise. Des méthodes différentes peuvent partager le même code de capacité. Le champ original `standing` indique uniquement une exécution maintenue malgré la perte de quorum. Ne l’utilisez jamais pour classer la méthode initiale.

### Protective review / Examen d’une contestation

An optional sixth TEST origin shows the [individual hold exercise](../engine/HOLDS.md). Put the verified history in the hold subdirectory of HISTORIES and include its separate hold/ entries in the authenticated pins. Follow the protected reference, specific hold, handoff, hearing and appeal. No payment follows from a ruling alone. The browser offers no protected intake, real hearing, notification delivery or operational remedy. A pending balance alone establishes no delinquency.

Une sixième origine TEST facultative montre [le blocage ciblé](../engine/HOLDS.md). Placer l’historique vérifié dans le sous-dossier hold de HISTORIES et inscrire ses entrées hold/ dans le registre authentifié. Suivre la référence protégée, le blocage ciblé, la transition, l’audience et l’appel. Une décision seule ne produit aucun paiement. Le navigateur ne fournit ni dépôt protégé, ni audience réelle, ni envoi d’avis, ni recours opérationnel. Un solde impayé ne prouve à lui seul aucun retard.

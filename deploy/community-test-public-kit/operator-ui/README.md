# SOVEREIGN Ω · One-click operator readiness / Préparation de l’opérateur

**Offline release-input verifier only. Not a live launcher. / Vérificateur hors ligne uniquement. Aucun lancement réel.**

## English

1. Open **index.html** directly in a modern browser with local Web Crypto support.
2. Select the intended deployment profile: AWS-only (default), hybrid or self-hosted. This is a local preference, not an operator enrollment or authorization.
3. Select the **public source-kit TAR** and enter its 64-digit SHA-256 from an independently authenticated source. Never select a vault, keys, credentials, original-chain state or private operator configuration.
4. Click **LAUNCH · verify offline** to perform a real SHA-256 comparison on the selected file. A match checks only the file’s identity relative to your expected hash. A mismatch or unreadable file causes HOLD.
5. **STOP local check** invalidates any in-progress result; the browser's underlying file read or digest may finish privately, but nothing is uploaded or executed. **Reset / recover check** clears the inputs and starts a new local check. No selection is persisted.

For structural verification, separately follow the [parent source-kit guide](../README.md), including its Python or isolated Docker verifier. A source-kit PASS is **not** a live deployment PASS; publisher/source authentication, authorized operator/custody and current certified history, C$0 coverage, STOP and cleanup, and live independent browser settlement remain separate gates.

Integration boundary: this page does not provide or consume any deployment API. It does not accept or expose credentials, private configuration or signing material, host addresses or chain state. It has no network capability, analytics, persistent storage or real LAUNCH/STOP authority. Do not wire a matched hash directly to an infrastructure action. Any eventual deployment integration is separately reviewed and must independently enforce authorization and its fail-closed launch gates.

## Français

1. Ouvrez **index.html** directement dans un navigateur moderne doté de Web Crypto en contexte local.
2. Choisissez AWS uniquement (par défaut), hybride ou auto-hébergé. Ce choix local ne confère aucune autorité.
3. Sélectionnez exclusivement l’archive TAR publique et saisissez les 64 caractères du SHA-256 provenant d’une source authentifiée de façon indépendante. Aucun coffre, état de chaîne privé, identifiant ni clé.
4. Cliquez sur **LAUNCH · vérifier hors ligne**. Le navigateur calcule et compare réellement le SHA-256 du fichier. Une correspondance ne confirme que l’identité relative à l’empreinte fournie. Une différence ou une lecture impossible bloque la vérification.
5. **STOP de la vérification locale** ignore tout résultat en cours, même si la lecture ou le calcul se termine localement. **Réinitialiser / reprendre la vérification** efface les entrées. Rien n’est conservé ni transmis.

Utilisez séparément le vérificateur Python ou Docker du [guide de la trousse publique](../README.md). Une trousse vérifiée ne prouve ni l’authenticité de la publication, ni l’autorité de déploiement, ni la disponibilité réelle du réseau. Les validations de garde, historique certifié actuel, couverture C$0, arrêt, nettoyage et règlement sur navigateur restent distinctes.

La page ne fait aucun appel réseau ou infonuagique, n’effectue aucune signature et n’ouvre aucun accès. Toute future intégration de déploiement devra vérifier indépendamment ses critères de sécurité et d’autorisation.

## Tests / Vérifications

From the repository root / Depuis la racine du dépôt:

    node --test deploy/community-test-public-kit/operator-ui/test.cjs

No external dependencies. Tests enforce the exact inline CSP, absent network/storage APIs, bilingual strings, and execute the actual inline JS with a local DOM fixture and real Web Crypto (match, mismatch, language, profile change, cancel, local error, recovery).

Optional actual browser test (requires existing Playwright and Chromium installation; no network needed during test):

    node --test deploy/community-test-public-kit/operator-ui/browser.test.cjs

Set CHROMIUM_BIN only if using an already installed system Chromium binary. The test uses a local file URL, offline browser context and synthetic public data. It verifies no other request occurs and checks responsive mobile-width layout as well as the UI flow.

Qualification in the engineering environment: 4/4 built-in Node tests passed. Actual headless Chromium test attempted, not verified because the system Chromium wrapper has no executable installed. A real browser run, physical Safari and all live deployment/settlement tests remain pending.

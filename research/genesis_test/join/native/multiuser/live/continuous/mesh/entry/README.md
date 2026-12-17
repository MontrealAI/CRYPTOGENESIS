# Community TESTnet · Réseau TEST communautaire

**Private preview only · Aperçu privé uniquement**

The first homepage action leads to a bilingual participation panel. By default, access is closed and the only panel link leads to the original receipts. The original room, five-block archive, links, scripts and content policy are preserved. A static page never infers availability or displays a block counter. Only the viewer can report network conditions.

La première action mène au panneau de participation. Par défaut, l’accès est fermé et le seul lien du panneau mène aux reçus d’origine. La salle historique, les cinq blocs et leurs liens restent intacts. Seul l’explorateur peut indiquer l’état du réseau.

## Preview and check · Prévisualiser et vérifier

Run from the repository root using the normal Explorer build environment. Choose a new private directory under a local temporary parent. The optional browser check requires Playwright and Chromium. It uses local files and never follows the external link. No server starts.

À la racine du dépôt, utiliser l’environnement habituel de l’explorateur et un nouveau dossier temporaire privé. Le test facultatif avec Playwright et Chromium s’exécute hors ligne. Aucun serveur ne démarre.

~~~sh
set -eu
umask 077
entry=research/genesis_test/join/native/multiuser/live/continuous/mesh/entry
tmp=$(mktemp -d)
python -B scripts/stage_public_explorer.py --output "$tmp/stock"
python -B "$entry/check_entry.py" "$tmp/stock" "$CHROMIUM"
PYTHONPATH="scripts:$entry" python -B - "$tmp/stock" "$tmp/preview" <<'PY'
from pathlib import Path
import sys
import entry
import stage_public_explorer as explorer
root, output = map(Path, sys.argv[1:])
original = {f.relative_to(root).as_posix(): f.read_bytes() for f in root.rglob('*') if f.is_file()}
explorer.stage(output, entry.project(original))
PY
~~~

Omit the final Chromium argument for structure and refusal checks only. Open the two home pages inside the private preview. Keep the regular release pipeline unchanged.

Omettre le dernier argument de Chromium pour ne vérifier que la structure et les refus. Ouvrir les deux pages d’accueil de l’aperçu. Conserver la procédure de publication existante.

## Future integration · Intégration ultérieure

Only after the [operating decision](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184) and [exact field results](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188) authorize public TEST payments, review the call to `entry.project(original, handoff, pin, manifest, trust)` in the Explorer generator. Include the new inputs in the publisher’s change detection and byte-for-byte checks. No automatic activation is wired here.

Use exact bytes for the handoff, deployment manifest and browser trust file. Obtain the expected handoff SHA-256 independently from the authorized operator. The JSON handoff binds five strings. Set `scope` to `community-test-payments-approved`. Set `decision` and `evidence` to the exact #184 and #188 comment URLs. Set `manifest_sha256` to the approved deployment digest and `url` to the single approved HTTPS viewer URL including its `?net=` trust digest. Both languages preserve the identical URL. Confirm that the viewer language switch preserves the network pin. This offline check binds the supplied bytes. It cannot establish authorization, review, custody or availability. Never derive the expected digest from a candidate under test.

Après décision explicite dans le fil 184 et validation sur le terrain dans le fil 188, vérifier les cinq champs ci-dessus et leur concordance avec la version déployée. Obtenir séparément l’empreinte approuvée du dossier. Les deux langues conservent le même lien. Vérifier que le choix de langue dans l’explorateur conserve l’empreinte du réseau. Ce contrôle hors ligne ne peut attester ni l’autorisation, ni la garde des clés, ni la disponibilité du service. Toute intégration au processus de publication reste soumise à révision.

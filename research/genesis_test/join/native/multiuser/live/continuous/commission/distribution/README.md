# SOVEREIGN Ω TEST · Verify before installing / Vérifier avant installation

**HOLD.** Private, unsigned candidates. This operator tool changes no wallet, service, authority or chain. Ordinary participants have no installation step. [Operating decision](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7781712370) · [Measurements](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7781702101).

**En attente.** Versions privées non signées. Cet outil est destiné aux opérateurs. Aucune installation pour le public. Aucun changement au registre, aux pouvoirs de signature ou aux services. Les deux versions sont distinctes.

| Profile | Exact inputs | Clean installation after authentication |
| --- | --- | --- |
| pages1 · requested baseline | [a7c7bbc](https://github.com/MontrealAI/CRYPTOGENESIS/commit/a7c7bbc07073243f6267ef4918412de6300d5b77) · [candidate](../candidate.json) · [payment1 inventory](../evidence/client.json) · [statement](pages1.json) | [station1 and optional archive reader](../NODE.md) |
| beacon1 · separate research build | [409fe81](https://github.com/MontrealAI/CRYPTOGENESIS/commit/409fe81008e34e6927212f0b738785fe28d1936b) · [candidate](../../mesh/beacon/candidate.json) · [two fronts](../../mesh/fronts/evidence/FRONTS.json) · [statement](beacon1.json) | [Beacon installation](../../mesh/beacon/START-HERE.md) · [private peers](../../mesh/beacon/peer/README.md) |

## 1 · Verify a download / Vérifier le téléchargement

On a dedicated unprivileged Debian 13 amd64 account, use Node 24.24.0 and a private, immutable input directory. Get the reviewed verifier digest, selected source and authorized TEST distribution public key from a current, independently authenticated record outside the serving site. Never infer authority from this folder or ask a validator to sign a distribution. Confirm independent review and the chosen profile separately. Verify the tool first. No dependency install, listener, account creation or network request is needed for this step.

Utiliser un compte Debian 13 amd64 sans privilèges, Node 24.24.0 et des fichiers immuables. Confirmer la révision, l’examen indépendant, l’empreinte du vérificateur et la clé publique TEST auprès d’une autorité indépendante du site. Ne jamais utiliser une clé de validation. Le contrôle initial fonctionne hors ligne.

Run from this directory. Set ID to pages1 or beacon1, CANDIDATE to its candidate.json and ZIP to the corresponding original NODE archive. INSPECTED must be a new private output file. Inspection alone checks reproducibility. The proposed detached signature format is Ed25519 over the exact statement bytes, including the final LF. SIG is a 64-byte binary signature file. KEY is the independently pinned 32-byte TEST distribution **public** key encoded in unpadded base64url. No key or signature is supplied or selected by this tool. Both statements remain unsigned.

Choisir le profil exact avec ID et désigner le fichier candidate.json et l’archive d’origine. INSPECTED désigne un nouveau fichier privé. La comparaison seule vérifie les octets. SIG désigne la signature détachée de 64 octets du document exact, saut de ligne final compris. KEY correspond à la clé publique Ed25519 en base64url sans remplissage. Aucune clé officielle n’est fournie.

~~~sh
set -euC
umask 077
printf '%s  verify.mjs\n' "$VERIFIER_SHA256" | sha256sum -c -
node verify.mjs inspect "$ID" "$CANDIDATE" "$ZIP" > "$INSPECTED"
cmp "$INSPECTED" "$ID.json"
node verify.mjs release "$ID" "$CANDIDATE" "$ZIP" "$SIG" "$KEY"
~~~

**Stop before extraction on any error, missing review or missing signature.** A distribution signature authenticates only the named bytes. It carries no permission to run signers or publish a network. After approval use the corresponding clean-install guide above with a new empty destination. Do not replace the existing installation, create a chain or load signing journals. Retain an independent latest certified boundary for recovery.

**Arrêter avant extraction en cas d’erreur, de signature absente ou d’examen manquant.** Une signature de distribution n’autorise ni la mise en service ni la signature de blocs. Après autorisation, suivre le guide correspondant dans un dossier vide. Garder la dernière hauteur et sa racine certifiée sur un support indépendant.

## 2 · Bind software and chain / Relier logiciel et chaîne

APP is an immutable participant tree containing just the 30 static files. INVENTORY is the matching inventory in the table. Obtain the exact native pins file, browser trust.json and, for Beacon, the independent peer trust file, each with its SHA-256 from the authorized network record outside the site. The pins file contains the six native fields directly. Never derive the expected hashes from the incoming files. Keep routes and peer addresses private. Use canonical, unambiguous JSON from the approved publishers. Directory signatures, version floors, expiry, native quorum, prefix and settlement validation remain mandatory in the clients.

APP contient les 30 fichiers statiques. INVENTORY correspond au profil choisi. Obtenir par une voie indépendante les empreintes des références natives, du fichier de confiance du navigateur et, pour Beacon, des règles de découverte des pairs. Préserver la confidentialité des routes. Le client vérifie toujours les certificats, les règles, l’historique et les reçus.

~~~sh
set -- "$ID" "$CANDIDATE" "$ZIP" "$SIG" "$KEY" "$INVENTORY" "$APP" \
  "$PINS" "$PIN" "$BROWSER_TRUST" "$BROWSER_SHA256"
if [ "$ID" = beacon1 ]; then
  set -- "$@" "$PEER_TRUST" "$PEER_SHA256"
fi
node verify.mjs site "$@"
~~~

After placement and only on an authorized HTTPS entry with hard cost limits, run the separate command below in the same shell. Use the exact approved origin and path /?net= followed by the browser trust digest. It reads 36 responses, including both language paths, the wallet, trust and every static asset, with no credentials, redirects or writes. The 64 MiB decoded-body cap does not bound billed traffic. Record UTC, source and counters. A point-in-time observation cannot establish what a different device was served, guard a first visit against selective changes, or prove current finality. The physical-device and next-day journeys remain essential.

Une fois l’hébergement autorisé et les dépassements bloqués, utiliser uniquement le lien HTTPS approuvé. La commande lit 36 réponses sans authentifiants, redirections ni transactions. Cette observation ponctuelle ne garantit ni les octets servis à un autre appareil ni la finalité. Refaire les contrôles physiques et la vérification du lendemain.

~~~sh
node verify.mjs readback "$@" "$APPROVED_URL"
~~~

## 3 · Reproduce the offline checks / Reproduire les contrôles hors ligne

Use the [payment1 build](../README.md) and the [two-front assembly](../../mesh/fronts/README.md) with the matching private inputs. BASE points to commission, STATION to the original station1 installation and DUAL to the output of fronts/prepare.py. Only the h13 public pins are used. No chain, service or browser starts. The tests generate ephemeral keys, delete temporary test signatures and intercept all readback calls. [Recorded result](results.json). No official signing, physical trial or host assignment.

Utiliser les deux assemblages exacts et la référence historique publique h13. Les tests emploient des clés éphémères et des réponses interceptées. Aucun service, navigateur ou réseau de validation ne démarre.

~~~sh
node check.mjs "$BASE" "$PAGES_ZIP" "$PAYMENT1" "$STATION" \
  ../../mesh/beacon/candidate.json "$BEACON_ZIP" \
  ../../mesh/fronts/evidence/FRONTS.json "$DUAL/web"
~~~

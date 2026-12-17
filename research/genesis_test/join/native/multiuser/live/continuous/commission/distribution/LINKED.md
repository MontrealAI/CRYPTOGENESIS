# Community TEST · linked1 · Vérification avant déploiement

**HOLD · En attente.** [One operating record / Exploitation](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7782865666) · [Evidence / Résultats](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188) · [Exact inputs / Inventaire](assembly.json) · [Unsigned statement / Déclaration non signée](linked1.json)

This profile selects the combined bilingual wallet, both fronts with one fenced admission path, the bounded Debian reader, the original signer-free Beacon archive and a separate Helia proof store. The two original distribution statements remain unchanged. The archived 516-block experiment can be verified offline. It cannot be selected as this deployment. The software identity is fixed separately from the accepted chain, custody and physical placement.

Ce profil associe le portefeuille bilingue, deux passerelles partageant une seule file d’admission, le lecteur Debian, NODE sans clé de validation et l’archive IPFS de C. Le profil exclut la chaîne expérimentale clôturée. Aucun opérateur, service public, engagement financier ou droit de signature n’est attribué par ce document.

## 1 · Check exact bytes / Contrôler les fichiers

Use Node 24.24.0 on private immutable inputs. Authenticate the verifier and review scope independently. ROOT is the continuous directory from source 2c92ad80734846b5c1154835e7e7b14908f39f37. FRONTS contains the rebuilt FRONTS.json and files. PASSAGE contains the combined PASSAGE.json and web directory. DEBIAN contains the five original release assets. ZIP is the original downloaded SOVEREIGN-NODE-TEST-beacon1.zip. Follow the [build instructions](../../mesh/passage/bounded/README.md) to obtain the matching inputs.

Pour le contrôle local, utiliser des fichiers immuables. Confirmer les empreintes par une voie indépendante. ROOT est le répertoire continuous de la révision indiquée. Utiliser le répertoire FRONTS reconstruit, le répertoire PASSAGE de la version combinée, les cinq fichiers DEBIAN d’origine et le ZIP de Beacon. Exécuter les commandes depuis ce dossier. INSPECTED désigne un nouveau fichier privé.

~~~sh
set -euC
umask 077
printf '%s  verify.mjs\n' "$VERIFIER_SHA256" | sha256sum -c -
node verify.mjs assembly linked1 assembly.json "$ZIP" "$ROOT" "$FRONTS" \
  "$PASSAGE/PASSAGE.json" "$PASSAGE/web" "$DEBIAN"
node verify.mjs inspect linked1 assembly.json "$ZIP" > "$INSPECTED"
cmp "$INSPECTED" linked1.json
~~~

[Offline checks](linked_checks.json) can be repeated with the closed archive’s public pins file. The EN/FR test passes bytes directly to a response reader. It never calls a remote service. Le test de régression lit des fichiers locaux et ne produit aucune signature.

~~~sh
node check_linked.mjs "$ROOT" "$FRONTS" "$PASSAGE" "$ZIP" "$DEBIAN" "$CLOSED_PINS"
~~~

## 2 · Review and signature / Examen et signature

An independent reviewer must check the exact source, [verifier](verify.mjs) and statement. Use the [existing TEST signing procedure](README.md) with linked1.json including the final LF. SIG is the detached 64-byte signature and KEY the independently authenticated distribution public key. Never use validator keys. Stop before installation if review, signature or independent trust is missing. The proof operator installs the separate [retention role](../../mesh/passage/retention/README.md). It is outside the Beacon ZIP.

Faire examiner les fichiers exacts par une personne indépendante. La signature TEST doit couvrir le document linked1.json en entier, saut de ligne final inclus. Vérifier la clé publique hors du site. Ne jamais utiliser une clé de validation. En l’absence d’examen ou de signature, arrêter avant l’installation. Le rôle de conservation de C reste distinct du ZIP.

~~~sh
node verify.mjs release linked1 assembly.json "$ZIP" "$SIG" "$KEY"
~~~

After authorization use the [clean Beacon install and recovery guide](../../mesh/beacon/START-HERE.md) with an empty directory. Keep the last authenticated certified head independently. Never import signing state or resume an experimental chain.

## 3 · Bind the deployment / Identifier le déploiement

Use the independently approved native, browser and peer policy files and their exact hashes as in the [operator guide](README.md). PLACEMENT is a private, redacted copy of the accepted operating record. Include the accepted HTTPS entry, gateway paths, fenced admission configuration, failure domains and references to operator decisions. Keep secrets and journals out. Supply its approved digest separately. The tool checks the file digest. A person must still authenticate the acceptance and verify the actual running processes. Preserve the resulting fingerprint with the field observations. Never edit assembly.json to populate the unassigned fields.

Utiliser les références de confiance approuvées et le relevé privé du déploiement accepté. Vérifier séparément les autorisations, l’adresse HTTPS, les deux passerelles, les services installés et la garde exclusive. Conserver l’empreinte avec les observations de terrain. Ne pas inscrire de secrets dans le relevé. Le contrôle du fichier ne confirme pas l’exploitation effective.

~~~sh
set -- linked1 assembly.json "$ZIP" "$SIG" "$KEY" "$PASSAGE/PASSAGE.json" "$PASSAGE/web" \
  "$PINS" "$PIN" "$BROWSER_TRUST" "$BROWSER_SHA256" "$PEER_TRUST" "$PEER_SHA256" \
  "$PLACEMENT" "$PLACEMENT_SHA256" "$ROOT" "$FRONTS" "$DEBIAN"
node verify.mjs site "$@"
~~~

Only for an approved, cost-capped HTTPS origin, compare its 36 responses using the exact approved URL ending in /?net= and the browser trust hash. Le contrôle HTTPS exige une autorisation et un plafond de coût effectif. Il ne démontre ni la disponibilité le lendemain ni la finalité des paiements.

~~~sh
node verify.mjs readback "$@" "$URL"
~~~

Every command leaves public access on HOLD. Software, deployment fingerprint, actual on-device receipt verification and physical continuity are separate observations. Only the wallet checks native finality. L’ouverture reste en attente des preuves physiques et de l’autorisation. Seul le portefeuille vérifie la finalité des paiements.

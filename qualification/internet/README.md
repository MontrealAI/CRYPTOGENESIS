# NODE ∞ · Discover and verify / Découvrir et vérifier

**Unsigned TEST observer for disposable native profiles.** No enrollment, transaction submission, public entrance, financial authority, LIGHT access or controller service. The release distributor must authenticate the complete discovery settings. A Genesis digest alone has no routing information.

**Observateur TEST non signé pour profils temporaires.** Aucun droit de vote, envoi, accès à LIGHT ou lancement public. Le distributeur doit authentifier les paramètres complets. L’empreinte de la Genèse ne fournit aucune adresse.

## Try it locally / Essai local

Use the exact reviewed repository tree on Linux x86-64 with CPython 3.12.16, cryptography 50.0.0, OpenSSL 3.5.10, libsodium, IPv4 and IPv6 loopback. Node 24 is used only for the panel test. Run from the repository root, as an ordinary user. The campaign generates temporary keys and removes all state. To include private replication set OMEGA_TEST_KUBO to an absolute path to the verified Linux Kubo 0.43.2 binary from #397.

Utilisez la révision vérifiée sous Linux x86-64 avec ces versions et les boucles locales IPv4 et IPv6. Exécutez depuis la racine du dépôt, sans privilège administrateur. Les clés temporaires et les données sont supprimées à la fin. Pour la réplication privée, indiquez le chemin absolu de Kubo dans OMEGA_TEST_KUBO.

~~~sh
umask 077
python -m unittest qualification.internet.test_routes
python -m qualification.internet.check_cli
node qualification/internet/check_panel.mjs
python -m qualification.internet.trial
python -m qualification.internet.test_routes
~~~

## Operator / Exploitant

On an authorized disposable TEST deployment, obtain settings.json and its independent SHA-256 of canonical JSON from the release distributor. Set PIN to that digest. Start once for a single verification or add --watch to refresh every 30 seconds after completion. Add --receipt followed by a 64-character transaction ID to look up an existing payment. Keep the state directory across restarts. Use one private directory per profile. Open index.html locally and refresh to see updates. Agents read health.json or JSON lines on stdout. A single poll exits 0 on verified history and 1 on HOLD. Require a non-null matching receipt and check valid_until against a trusted clock. The witnessed height can trail the last certified block. No signing keys are required.

Pour un essai temporaire autorisé, obtenez settings.json et son empreinte SHA-256 canonique par une voie indépendante. Affectez cette empreinte à PIN. Ajoutez --watch pour répéter la vérification et --receipt suivi de l’identifiant pour rechercher un paiement. Conservez le dossier privé après le redémarrage. Ouvrez index.html localement et actualisez la page. Les agents lisent health.json ou la sortie standard. Vérifiez la présence du reçu demandé et la validité temporelle de l’attestation. Le dernier bloc certifié peut dépasser la hauteur attestée. Aucune clé de signature requise.

~~~sh
python -m qualification.internet.observer settings.json "$PIN" "$HOME/omega-observer" --watch
~~~

### Publishing a directory or replica / Publication

Settings contain profile (the native wallet network profile), pin (wallet_network.profile_pin) and seeds (signed contacts for multiple directories). Use an initial settings file with the profile and pin to create directory contacts. Distribute final settings with contacts inside the authenticated release. Operators serve only the exported directory at /omega/ on the advertised literal IP, TLS 1.3 port 443, with Content-Length and no redirects or compression. Provide the public leaf PEM, never a TLS private key. Keep identity and observer directories outside every web root. Supply --contacts with a JSON array of signed referrals. Add --observer with the private observer directory for a verified archive export. Atomically switch the web root after successful export. Renew before expiry using the same discovery identity and introduce replacements before retiring old routes. Discovery signing is Ed25519 only. Native witness and block verification retain both PQ families.

Le fichier contient le profil du portefeuille, son empreinte et les annonces signées des répertoires. Publiez exclusivement le dossier exporté sous /omega/ en TLS 1.3 sur le port 443. Fournissez uniquement le certificat public. Gardez les répertoires privés hors du site. Ajoutez --contacts pour les annonces et --observer pour exporter les blocs vérifiés. Renouvelez les annonces avant leur expiration. La signature Ed25519 sert à la découverte. Les attestations et les blocs gardent leurs deux familles postquantiques.

~~~sh
python -m qualification.internet.export settings.json leaf.pem "$PUBLIC_IP" new-public --identity "$HOME/route-identity"
~~~

## Boundaries and measurements / Limites et mesures

[Native trial](native.jsonl) and [local signature benchmark](scale.jsonl) are observations from one Linux host. The four validator processes used mutual TLS. Two stopped, duplicate intake was recognized, height stayed at one during the sampled interruption, three recovered finality and the fourth caught up. The replacement published a corrupted certificate before serving the correct one. SQLite retained the old receipt. An expired or missing checkpoint cannot authorize sync. The separate interrupted-write test terminates a SQLite writer before commit. The parent RSS excludes validator and Kubo children. Payload counts reserve declared response bodies, excluding TLS and protocol overhead. The benchmark excludes key generation and creates no live sockets. These are neither WAN nor transaction throughput measurements.

Les essais se déroulent sur une seule machine. Les quatre processus partagent une administration. Le lecteur a refusé le certificat corrompu puis retrouvé les deux reçus. Le banc mesure la vérification locale des annonces. Il ne mesure ni le débit mondial ni le nombre de validateurs indépendants.

The defaults limit a poll to 24 probes, four concurrent index requests, 16 referrals per directory and five seconds per request. Each contact expires within a day. The 32 MiB response reservation and 64-block page are local defaults for this experiment. Increase --mib and --page together to reach a later witness floor. Every accepted response replays the prefix. This is expensive on long chains. Prefix diversity and signed records do not establish administrative independence or defeat a Sybil majority. Use only trusted bootstrap publishers and restricted egress. The client can contact referred global addresses. No DNS, NAT hole punching, public relay provisioning, automatic directory signing, cross-host signer fencing or autonomous policy succession is supplied. If all signed contacts expire offline a refreshed trusted distribution is necessary. No link to a live chain is included.

Les budgets sont locaux. L’historique complet est revérifié. La diversité des adresses ne garantit pas celle des exploitants. Utilisez des sources de confiance et limitez les sorties réseau. Si toutes les annonces expirent hors ligne, il faut une nouvelle distribution authentifiée. Aucun lien vers une chaîne publique active.

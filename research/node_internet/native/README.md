# A survivor can teach a new observer
# Un relais peut remettre un observateur à jour

**SOVEREIGN Ω NODE v8.8.8 ∞ · Native TEST / Essai natif**

This program follows a pinned, valueless native TEST profile. An observer can use outbound connections only. An approved relay or archive can also serve verified public evidence. No wallet, validator credentials or transaction submission endpoint. This program requires a compatible profile and signed routing catalog. It cannot connect to the public TEST-Y H15 reader or open participation.

Ce programme suit un profil natif TEST sans valeur dont l’empreinte est connue. Un observateur peut se limiter aux connexions sortantes. Un relais ou un dépôt d’archives autorisé peut aussi diffuser les preuves publiques vérifiées. Aucun portefeuille, aucune clé de validation et aucun service d’envoi de transactions. Il faut un profil compatible et un catalogue signé. Le lecteur historique TEST-Y H15 demeure distinct. La participation publique reste fermée.

## 1 · Install / Installation

Use the ZIP SHA-256 obtained separately from the reviewed source. The package is unsigned. Compare before extracting or running any code. Dependencies on the tested host were Linux x86-64, Python 3.12.16, OpenSSL 3.5.10, libsodium, Python cryptography 50.0.0 and SQLite 3.55.0. The installer uses existing host dependencies. It never runs pip or downloads code. Run without administrator privileges. Pick a new application directory and a different, owner-only state directory.

Obtenez l’empreinte SHA-256 du ZIP par une voie distincte à partir de la révision examinée. Le paquet n’est pas signé. Comparez l’empreinte avant l’extraction. L’essai a utilisé Linux x86-64, Python 3.12.16, OpenSSL 3.5.10, libsodium, le module cryptography 50.0.0 et SQLite 3.55.0. L’installateur utilise les dépendances déjà présentes. Il ne télécharge rien. Lancez-le avec un compte ordinaire. Réservez un nouveau répertoire à l’application et un autre, privé, à son état.

~~~sh
sha256sum Omega-Native-Follower-TEST.zip
python3 -Im zipfile -e Omega-Native-Follower-TEST.zip omega-unpacked
python3 -IB omega-unpacked/install.py "$HOME/omega-native"
"$HOME/omega-native/omega-follow" doctor
"$HOME/omega-native/omega-follow" demo --validators
~~~

The demo generates a temporary native profile and four validator processes on a single host. All connections are loopback. It tests a missing seal, an invalid successor, seed loss, an IPv6 relay, a fresh client, rejoining with an approved catalog, a replacement source, restart and the original receipt. Omit --validators for the faster in-process signing fixture. Neither mode operates a live chain.

La démonstration crée un profil temporaire et quatre processus de validation sur une seule machine. Elle emploie uniquement la boucle locale. Elle vérifie la reprise après une interruption, le rejet d’un certificat invalide, la perte des points d’entrée, le recours à un relais IPv6, l’arrivée d’un nouvel observateur, le changement de source et la récupération du reçu initial. Omettez --validators pour effectuer les signatures dans un seul processus. Aucun mode ne met en service une chaîne publique.

## 2 · Observe / Observer

Obtain settings.json, the independent SHA-256 of its canonical JSON, and an optional original transaction ID. The settings fields are profile, pin, seeds and route_policy from the [reviewed reader](https://github.com/MontrealAI/CRYPTOGENESIS/tree/5be394da7b08ed262bf2d381026842e3790b1ccb/research/node_continuity/internet). Use distinct bootstrap identities. The native witness policy and separate route publishers each require both ML-DSA-65 and SLH-DSA-SHA2-128f. The release settings bind the Genesis and contacts. A chain ID alone supplies no route.

Obtenez settings.json, l’empreinte indépendante du JSON canonique et, au besoin, l’identifiant de la transaction d’origine. Les champs sont profile, pin, seeds et route_policy. Les identités des points d’entrée doivent être distinctes. Les témoins et les responsables du catalogue ont des clés différentes. Chacun doit valider les deux familles de signatures. L’identifiant de la chaîne ne fournit aucune adresse.

~~~sh
APP="$HOME/omega-native/omega-follow"
STATE="$HOME/.omega-test"
"$APP" watch settings.json "$PIN" "$STATE" --receipt "$TXID"
"$APP" audit settings.json "$PIN" "$STATE" --receipt "$TXID"
~~~

Stop watch with Ctrl+C before audit. The file health.json and standard output contain observations without route addresses. Check observed_at and the signed witness valid_until. **verified** means a valid history was reached in that pass. Check receipt_found separately. **hold** means the latest attempt did not confirm history. A previously replayed prefix may still be fit to serve until its approvals expire. **historical** is an offline audit with zero network requests. The last saved sample cannot establish present service. With --once, exit 0 indicates success, 1 indicates a hold or absent requested receipt, and 2 indicates a configuration or installation error.

Arrêtez la surveillance avec Ctrl+C avant la vérification hors ligne. Le fichier health.json et la sortie standard omettent les adresses réseau. Consultez observed_at et l’échéance signée valid_until. **verified** confirme l’historique examiné durant ce passage. Vérifiez séparément receipt_found. **hold** indique que la tentative n’a pas confirmé l’historique. Le relais peut encore diffuser un historique déjà vérifié dont les attestations restent valides. **historical** désigne une relecture hors ligne. Un relevé enregistré ne prouve pas que le service fonctionne à présent. Avec --once, le code 0 indique la réussite, le code 1 une mise en attente ou un reçu introuvable, et le code 2 un problème de configuration ou d’installation.

If all routes disappear, add --catalog routes.json to read a replacement from another channel. It must satisfy the original publisher policy. A disagreement at the same generation suspends use until an approved higher generation arrives. Restore the same private state after stopping the process. Retain an independent recent checkpoint for disaster recovery. Never substitute a fresh Genesis or repeat a payment. To upgrade, install in a new directory, stop the watcher, back up the private state and audit with the new version before resuming. Keep the old installation for rollback. Uninstall by removing only the stopped application directory.

Si tous les points d’entrée disparaissent, ajoutez --catalog routes.json pour lire un catalogue obtenu par une autre voie. La politique d’origine s’applique toujours. Deux catalogues incompatibles de même génération suspendent la reprise jusqu’à l’arrivée d’une génération supérieure approuvée. Arrêtez le processus avant de restaurer son dossier privé. Conservez un point de contrôle récent par une voie indépendante. Ne remplacez jamais la Genèse et ne renvoyez pas le paiement. Pour une mise à niveau, installez le programme dans un autre dossier, arrêtez la surveillance, sauvegardez les données et vérifiez-les hors ligne avant la reprise. Gardez l’ancienne version pour un retour en arrière. Une fois l’application arrêtée, supprimez uniquement son dossier pour la désinstaller.

## 3 · Serve only verified evidence / Diffuser les preuves vérifiées

~~~sh
"$APP" watch settings.json "$PIN" "$STATE" --mirror "$BIND_IP" 8443 leaf.pem private-tls.pem --advertise "$PUBLIC_IP"
~~~

Use a dedicated TLS key in an owner-only regular file. The approved IP on port 443 must map to this listener without changing the certificate. The operator provisions routing, firewall, certificate and public contact separately. No automatic port opening, NAT traversal or claim of external reachability. A catalog entry must match the advertised address, certificate fingerprint and role. The server accepts one TLS 1.3 GET per connection. It can return only the current signed /omega/routes.json, /omega/head.json and /omega/seals/00000001.json onward through the authenticated published head. Each seal is compared with the digest captured at native verification. A pending prefix never supplies a receipt. A mirror cannot use its own TLS identity as upstream.

Utilisez une clé TLS réservée à cet usage, dans un fichier privé ordinaire. L’adresse approuvée au port 443 doit mener à ce service sans substitution de certificat. L’exploitant configure le routage, le pare-feu, le certificat et les coordonnées publiques. Le programme n’ouvre aucun port sur le routeur. L’adresse, l’empreinte du certificat et le rôle doivent correspondre au catalogue. Une seule requête GET par connexion TLS 1.3 donne accès au catalogue signé, à l’en-tête ou à un sceau déjà vérifié. Le relais compare chaque sceau à l’empreinte calculée lors de la vérification native. Il exclut sa propre identité TLS des sources en amont.

| Setting / Réglage | Local effect / Effet local |
| --- | --- |
| --page 64, --mib 32 | Seals and reserved inbound bodies per poll / Sceaux et corps de réponse réservés par passage |
| --min-free-mib 128, --max-db-mib N | Free disk reserve plus transaction margin, optional SQLite cap / Réserve et marge de transaction, plafond SQLite facultatif |
| --in-mib-hour N, --out-mib-hour N | Optional persistent UTC-hour body budgets / Budgets horaires facultatifs conservés sur disque, en UTC |
| --connections 8, --timeout 10 | Concurrent handshakes and requests, seconds per operation / Négociations et requêtes simultanées, délai en secondes |
| --interval 30, --max-backoff 300 | Steady polling and maximum randomized retry delay in seconds / Cadence normale et délai aléatoire maximal en secondes |

Body counters exclude headers, handshakes and retransmissions. Persistent budgets charge the initial reservation hour. They do not guarantee a zero bill. Run only where actual costs are covered. No traffic budget or operator count is a consensus rule. Distinct TLS identities do not demonstrate independent administration. The operating system, trust pins, reliable clock and protection of the complete local state remain required.

Les compteurs excluent les en-têtes, la négociation TLS et les retransmissions. Les réservations sont imputées à l’heure de départ. Ces plafonds ne garantissent aucunement la gratuité. N’utilisez le service que si ses coûts sont couverts. Ces réglages locaux ne modifient pas le consensus. Des certificats différents ne prouvent pas une gestion indépendante. La sécurité repose aussi sur le système, les empreintes de confiance, l’horloge et la protection des données locales.

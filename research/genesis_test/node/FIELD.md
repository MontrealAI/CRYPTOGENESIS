# Founding host outage · Arrêt de la machine initiale

**HOLD · EN ATTENTE** — [#184 is the sole operating decision](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7726779140).
Keep the signed originals in the existing protected process. Only the redacted decision reference belongs in #184.
Use [#188](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188) for public-safe results.
No routable detail, personal identifier, custody record, recovery code or invitation belongs in either issue.
This sequence governs this specific trial. Keep the older partial-disconnect pilot as a separate control.
Give the newcomers only the approved installer, independent digest and normal [EN/FR guide](JOIN.md).

Conserver les pièces signées dans le processus protégé existant. Publier uniquement la référence expurgée de la décision
dans le billet nº 184 et les résultats publiables dans le nº 188. Ce parcours remplace, pour cet essai, l’ordre des étapes
de l’ancien pilote de déconnexion partielle. Fournir uniquement la trousse approuvée, son empreinte indépendante et le guide courant aux deux nouveaux participants.

## Preflight · Avant l’essai

1. **Site Coordination** — intersect accepted intervals including setup, witnessed outage, recovery and time to stop.
   Confirm five physical machines, independent administrators, exclusive signer journals and separate restoration authority.
   Reuse personnel only for compatible duties. Keep the witness independent of the systems being observed.
2. **Infrastructure** — in the private topology, trace dependencies from every role through host, administrator,
   power, uplink, relay, DNS, certificate renewal, shared account, storage and witness publication.
   Mark common dependencies once. Remove the designated host and every service that depends on it, recursively.
   Confirm the primary gateway and primary discovery disappear and exactly three active votes remain.
   Keep the alternate payment intake, fresh witness quorum, approved relay, installer distribution, stable wallet
   origin, standby, independent checkpoint copy and evidence collection reachable. Keep signing material outside
   both gateway environments. If the gateway is isolated on another machine, document exactly why the primary
   path will disappear. Never power down an unrelated system to manufacture the result.
3. **Infrastructure** — for each actual billing pool, add existing usage, measured peak workload, retries, failover,
   cold recovery and shutdown headroom. Confirm each sum fits below a tested hard stop within the free allocation.
   Include compute, DNS, TLS, transfer in both directions, storage, backups, retention and mirror retrieval.
   Account for separate full reads for each wallet action, plus one sealed round per height per new observer.
   An HTTP limit does not cap an invoice. No paid overflow, compulsory provider or router change.
4. **Release Engineering** — check the approved record against genesis, profile and the canonical bytes of the original
   and pre-loss numbered checkpoints. Bind the commissioned installer under [JOIN.md](JOIN.md), the actual
   payments-only and primary services under [GATEWAY.md](GATEWAY.md) and the unchanging wallet origin and path.
   Re-download and compare the exact ZIPs and inner manifests. Confirm the witness holds the reference copies
   independently. The uncommissioned package is for offline use only.
5. **Deployment Authority** — confirm all of the above through the existing process before activating any route or
   authorizing participants. If an acceptance, pin, signer boundary, expiry or spending limit is uncertain, hold.

Confirmer une plage commune, cinq machines physiques sous administrations distinctes et la garde exclusive des journaux.
Tracer les dépendances communes, puis retirer la machine initiale et tout ce qui en dépend. Vérifier les trois votes restants,
la publication indépendante, le relais, le site du portefeuille, le service de paiement de secours, la distribution et les sauvegardes.
Mesurer les coûts cumulés, y compris la reprise, et tester les coupures avant les plafonds gratuits. Aucun dépassement payant.
Vérifier les empreintes des téléchargements et les points de contrôle hors site avant toute autorisation de connexion.

## Continuous witness record · Constat continu

| Stage | Required observation | Constat requis |
|---|---|---|
| Baseline | Verify chain and pins off-host, record participation by the seat to be lost, prefund, retain a finalized receipt and drain grants. Confirm both gateways refuse new grants. | Vérifier la chaîne hors site et le vote du siège visé. Approvisionner, conserver un reçu finalisé et suspendre toute nouvelle attribution. |
| Outage | Witness the designated operator physically powering off the dedicated TEST machine. Record continuous off-state through finality, primary path loss from outside and fresh independent signed publication after loss. | Constater l’arrêt physique, le maintien hors tension jusqu’à la finalité, la perte des accès principaux depuis l’extérieur et une nouvelle attestation indépendante. |
| Blind joins | Two people, separate Internet connections, blank machines. Observe EN and FR without help, manual peers, state imports, automation or rescue routes. Verify the approved floor, physical reboot and automatic reconnection on both. Retain failures and retest from blank state after fixes. | Deux personnes, deux accès Internet, deux installations vierges. Aucune aide, copie, automatisation ni route provisoire. Vérifier le point convenu et la reconnexion après redémarrage physique. Conserver chaque échec. |
| Settlement | Use outside desktop and physical cellular phone over approved HTTPS. Require a phone-originated payment through B and verification on a separate reader. Match chain, transaction, inclusion, fresh head and three lawful votes. Lose one acknowledgment, retry the identical bytes and reconcile one debit, credit and fee per transfer plus total supply. | Depuis un ordinateur externe et un téléphone sur réseau cellulaire, vérifier le paiement du téléphone par B sur un lecteur distinct. Comparer les preuves, répéter les mêmes octets après perte de l’accusé et rapprocher chaque débit, crédit et frais une seule fois. |
| Safety | Lose another vote. Require pending with unchanged certified balances. Restore lawful quorum from the retained journal. Have the prior roster authorize replacement. Match incoming precommit and certificate. Verify retired inactivity after restart and cold restore. | Retirer un deuxième vote. Exiger un état en attente et des soldes certifiés inchangés. Rétablir le quorum, faire autoriser la relève par le groupe sortant et vérifier le premier vote entrant et le retrait après redémarrage et restauration. |
| Recovery | Reconstruct both original and successor receipts from the retained boundary without signing keys. Reconcile against independent observations. Keep grants paused until separate exclusive-custody recovery. Require the opening decision before publishing wallet links. | Reconstituer les deux reçus sans clés privées. Comparer avec les constats indépendants. Maintenir les distributions suspendues jusqu’à la reprise sous garde exclusive. Attendre la décision d’ouverture avant de publier les liens. |

Bind each observation privately to one trial, ordered times, chain, subject and supporting digest. Record any intervention,
ambiguous timing, conflicting pin or outage in witness coverage. A replay alone cannot establish physical independence.

## One private field window / Une plage commune

From the reviewed NODE **source** directory, Site Operations can run
`"$KIT/env/bin/python" -B commission.py PRIVATE_DIR EXPECTED_SHA256`
without starting any listener. KIT is an absolute path to the authenticated
installed r11 observer. The source-only helper leaves its ZIP unchanged.
Run the historical controls with
`"$KIT/env/bin/python" -B test_commission.py "$KIT/sample"` first. Use the SHA-256
of window.json obtained through the protected decision process, separately from
the files. Do not place these records in the distribution. The original
operator acceptances, no-overage controls, independent witness publication
and decision must be authenticated outside this program.

Le responsable des opérations obtient séparément l’empreinte de window.json
par le processus protégé. Le contrôle local calcule l’intervalle commun et
vérifie les empreintes et les signatures des points de contrôle. Conserver
les engagements et les noms d’hôtes en privé. Le résultat ne constitue ni
une autorisation, ni une preuve d’indépendance physique.

Use JSON with integer UTC seconds. The exact private input layout follows.

- window.json includes schema `omega-test-window-v1`, incremental_cents 0,
  overage false, roster, and SHA-256 commitments named network, binding,
  payments (exact bytes of network.json, binding.json and payments.json),
  decision (same as network.json), infrastructure (approved C$0 caps and
  route responsibilities) and witness_path (accepted off-host publication).
- roster has seat1 through seat4, incoming, newcomer1, newcomer2, shutdown,
  desktop, cellular, payer, recipient, gateway1, gateway2 and witness. Each
  records from, until, operator and acceptance. Use consistent pseudonymous
  operator commitments and accepted reservation digests, 64 lowercase hex.
  Keep original physical site and connection details outside the record.
- Include profile.json, 1.json and the numbered pre-outage checkpoint.
  The checker authenticates historical statements at issuance. A successful
  result reports only the overlap and floor and always leaves field_pass false.

Confirm the time still suffices, every participant can attend, independent
witness availability, actual TLS and route ownership, fresh head and complete
replay before the trial. If any item changes, recheck the approved inputs.
Only the subsequent witnessed outage, both clean joins, physical reboots,
cellular settlement, interruption and signer-free recovery can establish
field results. Opening requires a separate decision.

### Wallet read limits / Plafonds des lectures

For the source-only transport regression use Python with the verified r11
Wallet dependencies and Chromium. Put the matching #197 community source
directory on PYTHONPATH. Run `python -B test_shared_ip.py /path/to/app.js /path/to/chromium`.
The short test spends 152 ordinary requests per gateway before the browser
scan to force a real 429 inside it. The same page must succeed once after the
pause, with every certified page checked in order. Add `--long` for the
unloaded 641-block boundary. All addresses and identities are disposable
loopback fixtures. No live endpoint accepts this test as qualification.

Ces contrôles locaux utilisent deux passerelles temporaires. Chaque page
doit être vérifiée même après une interruption. Seul le constat indépendant
permet de qualifier le réseau réel.

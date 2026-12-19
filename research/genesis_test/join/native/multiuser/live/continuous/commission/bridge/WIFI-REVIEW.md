# Private Wi-Fi review · Essai Wi-Fi privé

**HOLD / En attente** · Historical TEST only. No activation, forwarding, DNS
changes, validator, signing, public endpoint or access to an installed chain.
The #251 lab socket and temporary trust store must stay in the lab.

## Operator review before approval

Use the source at the reviewed commit on a separate Linux NODE. Keep the
original private #249 HTML outside any web root. Obtain authenticated source
and response pins independently of the serving host. Reproducing the numbers
here checks consistency only. A source hash cannot establish publisher identity.

Use the #251 environment with Python 3.12 and cryptography 50.0.0. Run from
this directory. Supply only public PEM certificates, leaf first. The command
prompts privately for the proposed HTTPS root. No DNS, network or key access.

```sh
python -IB wifi_review.py "$PRIVATE_HTML" "$PUBLIC_CHAIN" "$START_UTC"
```

Use YYYY-MM-DDTHH:MM:SSZ. If a distinct renewed leaf is already available,
add `--replacement "$RENEWED_PUBLIC_CHAIN"` to check both chains for the same
interval. Reported dates are for each leaf. OpenSSL checks the chain and name
at both ends. A matching DNS SAN is also required. A replacement that does
not cover that window needs separate review. No conclusion about iOS trust,
revocation, scheduled renewal or route operation follows. Do not share the
hostname, PEM, IP addresses or private input on GitHub.

| Response | Bytes | Reference SHA-256 |
| --- | ---: | --- |
| / | 9636 | 5e0997779f17124f0c4611276f9633ab178812cb22a858b51e10baf3c1cbd012 |
| /app.bin | 9807778 | c2c9f94162dd2726e4c414ccb3bba440243455d83d46b6ff7a3051f74a4c2b93 |
| /verify.js inside app.bin | 9383 | 7469558d9bc0b7b4385beb8d46c3c102d8d069fcb063ff54e16af7ecdd167d39 |

The compressed runtime contains the worker. No standalone worker URL is
served. Nine approved proof bodies total 1,515,347 bytes per verification.
Each reserves 1 MiB. Two complete clients use 18 reads and 18 MiB of the
shared 36 reads / 36 MiB. One complete pair consumes 19,634,828 application
bytes before retries. The separate 128 MiB app cap and proof cap exclude TLS,
headers, denied traffic and storage. Confirm hard C$0 terms independently.
Do not use a proof GET for a health check. No fresh budget for cellular.

## Integration contract after explicit approval only

The operator must already control an isolated, dedicated, cookie-free HTTPS
origin and restrict access independently at the network boundary. This adapter
is limited to direct TLS on TCP 443 with one RFC 1918 IPv4 or IPv6 ULA target
and explicit consenting peer addresses of that family. No proxy, shared NAT,
public ingress or forwarded identity. Address filtering alone cannot identify
a person. Keep the DNS response and certificate under operator control and
demonstrate the selected family from each witness network. Do not change a
router, use a founder domain, install a CA or ignore a certificate warning.

The approved host supplies an initialized #250 Reader, authenticated app pins,
local address, witness addresses, approved (start,end) UTC Unix nanoseconds
and async attach(app) and withdraw() callbacks to wifi_origin.supervise.
The host must keep the same private SQLite file and original deadline across
process loss. Never initialize a new inventory, rearm or restore an older file.
The host owns TLS, cancellation-safe bounded callbacks and an independent
hard ingress cutoff even if Python dies. Disable caching and transformations.
No host automation or automatic startup is included here.

On emergency stop persist archive_window.stop on that state, remove ingress,
close established connections and verify refusal independently on each
approved network. Confirm refusal again after restart. Escalate any still-open
route to the operator immediately. Withhold approval until actual field
withdrawal and the independent cutoff can be demonstrated.

## Reproduction in an isolated lab

```sh
python -IB trial_wifi.py "$PRIVATE_HTML"
python -IBu full_window.py "$PRIVATE_HTML" "$CHROMIUM"
```

The first exercises the real response bodies through synthetic requests and
disposable certificates. The second runs for 30 minutes on IPv4 loopback
with a new temporary browser home, abrupt process loss, restart, two pairs
of concurrent clients, rejection of read 37 and a TCP refusal check. Use
only disposable test state. Neither command establishes a physical witness.

## Essai sur place

Avant toute activation, transmettre à Vincent en privé l’origine exacte, la
version authentifiée, l’identité de l’opérateur, la preuve du coût nul, le
créneau UTC et la procédure d’arrêt. Vérifier le renouvellement du certificat.
Après accord, ouvrir le lien dans Safari sur le Wi-Fi privé et toucher
**Vérifier**. Attendre **Vérifié — Bloc 2 — 100 TEST reçus**. En parallèle,
faire vérifier le reçu sur un ordinateur indépendant. Consigner uniquement
les résultats expurgés dans le registre. En cas de problème, arrêter le
service, retirer l’accès et confirmer la fermeture après redémarrage.
Le réseau cellulaire exige une autorisation distincte et conserve les mêmes
compteurs et la même échéance.

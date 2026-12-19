# Private NODE HTTPS | HTTPS privé du NŒUD

Historical TEST only. This adapter does not open a route on installation.
The signer-free NODE consumes a dedicated, pre-bound loopback socket and
a server TLS context. It does not modify a router, obtain a certificate,
create a public listener or start a validator. Never expose the test harness.

## 1 · Existing private Wi-Fi placement

The consenting operator can check the proposed hostname and the public
certificate chain locally before scheduling. Use the exact root HTTPS URL
with a DNS name, trailing slash and default port. Supply only an existing
public PEM certificate chain, leaf first. Never provide private keys.
The following check makes no connections, starts no services and changes no
trust settings. Use a future UTC time such as YYYY-MM-DDTHH:MM:SSZ.

```sh
python -I -B check_placement.py "$PUBLIC_PEM_CHAIN" "$PROPOSED_UTC_START"
```

The certificate fingerprint and host-chain checks at the start and end of
the 30-minute interval are local evidence only. The result always holds
activation. Do not infer iOS trust, independent release authentication,
certificate renewal, reachable DNS, access control, traffic cost or consent.

For #184 supply a redacted assignment reference. Return the exact URL, pins
and proposed window privately to the owner. Use an isolated signer-free NODE
with an existing permitted private Wi-Fi path. Confirm the route handles
TLS without rewriting bytes, Host or request headers. Require a dedicated
cookie-free origin, independently enforced network and disk limits, C$0 terms
including backups and rejected traffic, and an independent desktop witness.
No new listener or forwarding on the founder workstation. Keep cellular off
until separately placed and approved. Do not start a second budget.

## 2 · Reproduce on a disposable Linux lab host only

Use Python 3.12, aiohttp 3.14.5, Playwright 1.62, OpenSSL, NSS certutil,
the original pinned #249 private input and #233 Chromium. No public trust
change. The lab generates a temporary CA and stores trust only under the
temporary browser home. Browser certificate checks remain enabled.

```sh
python -I -B test_placement.py
python -I -B trial_node_https.py "$PRIVATE_HTML" "$CHROMIUM"
```

The IPv4 trial verifies the pinned HTML, refuses a request without the
reader header, then runs simultaneous English desktop and French touch
Chromium contexts. The IPv6 trial uses a distinct disposable 5-second
fixture for idle expiry. Neither trial claims physical independence.
The public chain checker does not run these listeners.

## 3 · Operator controls

Only after assignment, independent authentication and approval, provision one
private durable state directory and one inventory. Use the #250 proof and
application inventories, 36 reads, 36 MiB proof reservations, separate 128 MiB
application body budget, and an explicit absolute window up to 30 minutes.
A trusted operator must authenticate the exact application pins independently
before supplying them to preflight. Fixture pins are not release authority.
Reuse the same state after process interruption. Never arm again on restart.
A reboot or a different authority must fail closed.

Emergency stop requires the operator to call archive_window.stop on that
database, withdraw ingress and verify refusal independently on every approved
network. The supervisor closes its own socket on stop, expiry or invalid
state. Its shutdown cannot prove removal of an upstream route. Confirm
refusal after restart and retain counters. No separate public admin API.

## Consignes de terrain

Sur le Wi-Fi privé, vérifier d’abord le certificat public et l’autorisation
de l’opérateur. Garder les clés et les adresses privées hors de GitHub.
Le contrôle local ne valide ni Safari ni la connectivité. Après autorisation,
ouvrir le lien dans Safari et toucher **Vérifier**. Le résultat attendu est
**Vérifié — Bloc 2 — 100 TEST reçus**. Il s’agit d’un reçu historique.
Confirmer le même résultat sur un ordinateur indépendant. Passer au réseau
cellulaire uniquement après autorisation distincte. Conserver les mêmes
compteurs et la même échéance. À la fermeture, confirmer le refus des accès
depuis chaque réseau autorisé.

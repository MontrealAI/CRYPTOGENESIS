# Gateway · Passerelle | Valueless TEST · TEST sans valeur

## English

**Off on install and restart.** Read-only verification needs none of this. No validator keys, public listener, hostname provisioning, port forwarding or automatic enrollment. The NODE dashboard controls the wallet TLS listener. Its local status does not prove public reachability or finality. Closing the browser leaves the service running. Stopping the observer alone does **not** shut down the separate gateway.

1. Before installing a service, obtain infrastructure and Deployment Authority approval, C$0 limits and operator acceptance for one exact hostname, chain, wallet origin and ingress. The administrator records the approved scope on that host. An approval reference is an administrative attestation checked locally, not a signed authorization fetched from GitHub. The administrator is trusted. Keep the gateway on an isolated observer host without validator keys. Use the existing private intake and witness handoff. No enrollment by installing.
2. Follow the shared installation below. In the dashboard start the observer on a fresh authenticated feed, expand **Gateway**, compare the HTTPS name, role, deadline and approval digest with the independent record, then choose **Activate this gateway**. Archived mode cannot activate it. Check the wallet’s origin, chain, first checkpoint and a verified payment from the outside before opening. Never expose the console. Route approved TLS unchanged to the loopback port. No route is installed here.
3. Choose **Shut down gateway** before stopping the observer or restoring a backup. Confirm the listener and public path are closed. For emergency shutdown close ingress, stop the service and revoke the approval file. Losing console contact alone does not confirm shutdown. Rotate TLS by stopping, replacing the key and chain, recording a newly approved digest and opting in again. Follow the wallet runbook for worker pause, cold recovery and retained proofs. Restart never copies sponsor state to a second writer.

## Français

**Désactivée à l’installation et au redémarrage.** La vérification en lecture seule fonctionne sans cette option. Aucune clé de validation, ouverture de port public, création de nom d’hôte ou inscription automatique. La console NODE commande le service TLS du portefeuille. L’écoute locale ne prouve ni l’accès externe ni la finalité. Fermer le navigateur laisse le service actif. Arrêter seulement l’observateur **ne coupe pas** la passerelle.

1. Obtenir les accords du responsable de l’infrastructure et de l’autorité de déploiement, les plafonds à 0 $ CA et l’acceptation de l’opérateur pour le nom exact, la chaîne, l’origine du portefeuille et le chemin d’accès. L’administrateur de confiance consigne cette autorisation localement. Il s’agit d’une attestation administrative, sans validation de signature à distance. Isoler la passerelle sur un hôte observateur sans clés de validation. Conserver les interfaces d’admission et de témoignage privées.
2. Après l’installation ci-dessous, démarrer l’observateur sur une source authentifiée à jour. Ouvrir **Passerelle**, comparer l’adresse HTTPS, le rôle, l’échéance et l’empreinte avec la décision indépendante, puis choisir **Activer cette passerelle**. Une archive ne suffit pas. Vérifier de l’extérieur l’origine, la chaîne, le premier point de contrôle et un paiement avant ouverture. Garder la console privée. Acheminer le trafic TLS autorisé sans modification vers le port local. Aucune route n’est créée ici.
3. Choisir **Arrêter la passerelle** avant l’arrêt de l’observateur ou une restauration. Confirmer la fermeture locale et externe. En urgence, fermer l’accès, arrêter le service et retirer le fichier d’autorisation. Une perte de contact ne confirme pas l’arrêt. Pour renouveler TLS, arrêter le service, remplacer la clé et la chaîne de certificats, consigner la nouvelle empreinte approuvée et réactiver explicitement. Suivre le guide du portefeuille pour suspendre les demandes, restaurer à froid et conserver les reçus. Ne jamais dupliquer le service de distribution.

## Linux x86-64 · Administrator / Administration

- NODE r5 and [wallet r6](https://github.com/MontrealAI/CRYPTOGENESIS/tree/dc8168a5f562cc56782f58bf2f81f54e22cb8baa/research/genesis_test/community) are separate. Verify r6 ZIP SHA-256 `17f8ee3b13aefbe4f207afa2184f546043a2d6f8232e99f8b15e4bd8df68c1bf` and KIT.sha256 digest `4b2c34a91e76ef4e7c26437e73f1e98558b8be00eb8676a8b0bec7d61957681c`. Install the isolated r6 environment at /opt/omega-wallet, verify its manifest, transfer ownership of the clean software tree to root, remove non-root write access. Copy verified gatewayd.py to /opt/omega-node and omega-gateway.service to /etc/systemd/system, root-owned. Retain the separate observer installation. Use a dedicated non-login omega-edge account with only its own primary group. Give only the designated observer supplementary access to the control group omega-edge. No keys readable by that group. Worker socket /run/omega-wallet/worker authenticates the edge UID. Give the edge access to that socket only, never the worker state. Keep peers, backups, intake and signers private. Use separate operator machines and service accounts.
- Under /etc/omega-gateway (root, 0755) place root-owned 0644 approval.json, binding.json (exact primary or payments-only r6 binding) and fullchain.pem, plus tls.key (omega-edge, 0600, TLS only). The OS trust store must validate the exact hostname. The approved encrypted TCP forwarder terminates at 127.0.0.1 on the unprivileged port. Apply upstream request and transfer caps, block paid spillover and keep the fixed wallet origin. Never forward admin traffic. Keep the single sponsor on A. Pause grants for failover. B uses payments.json as binding.json and has no sponsor.
- The protected record uses JSON fields below. No approval is bundled. Use integer Unix seconds and numeric, distinct Linux UIDs. Copy chain, profile, first, origin and gateway from independently checked pins. Compare all digests against the protected record. Replace records atomically. Removing or changing the record stops the listener on manager recheck. A service restart, expiry or revocation requires fresh activation. No service auto-enablement.

| Field / Champ | Value / Valeur |
|---|---|
| scope, approved | TEST-wallet-https-v1, true |
| decision, infrastructure, operator | Three approved record references / Trois références approuvées |
| from, until, port | Start, expiry, loopback port / Début, échéance, port local |
| observer, edge, worker, validator | UIDs, never shared / Identifiants distincts |
| role | primary or payments / primary ou payments |
| gateway, origin | Exact HTTPS origins / Origines HTTPS exactes |
| chain, profile, first | TEST chain, profile pin, first checkpoint SHA-256 |
| binding, certificate | SHA-256 of binding.json and fullchain.pem |

Run systemctl daemon-reload then systemctl start omega-gateway.service only on the approved host. The service starts with no TCP listener. Administrative stop uses systemctl stop omega-gateway.service. Alternative local operator commands / Commandes locales de remplacement :

```bash
bash node gateway status
bash node gateway enable APPROVAL_SHA256
bash node gateway disable
```

**Evidence boundary / Portée.** Disposable Linux tests use separate identities, synthetic approvals and loopback TLS. A common host, authority, publisher and chain remain. Independent operation, host startup under systemd and the real HTTPS routes need separate verification. Les tests locaux utilisent des identités distinctes et des autorisations fictives sur une machine commune. L’exploitation indépendante, le démarrage sous systemd et les routes HTTPS réelles restent à vérifier.

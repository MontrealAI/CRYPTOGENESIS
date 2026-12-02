# ASCENSION live transfer admission

An operator can submit an already owner-signed transfer to one live native peer. The intake uses a single atomic request and receipt in the operator's private directory. It returns the pending transfer identifier after a durable SQLite commit. Settlement is a separate, verifiable native quorum certificate.

Each peer checks the current certified ledger, account policy, amount, recipient, expiry and nonce before admitting a transfer. Identical resubmissions receive the same identifier. The first admitted transfer occupies that account nonce while pending. A conflicting transfer is rejected at that peer. The queue holds up to eight 64 KiB envelopes. The round proposer selects the lowest canonical envelope commitment from its current queue. Once a prior prevote quorum is available, the existing round rules preserve that quorum's candidate.

The live admission profile gossips ordinary envelopes through bounded read-only peer paths. Receivers independently revalidate them. A candidate becomes eligible only after its body and parent pass validation and the scheduled proposer has signed its commitment. Peers retain up to one authenticated announcement per round. A local proposer records the announcement and its signed outbox entry in one durable transaction. Native lock and quorum rules remain responsible for voting and finality. Peers revalidate their pending queue when a certified block advances the ledger.

The qualification starts with an empty queue and creates each owner authorization after peer startup. It exercises a nonleader intake, missing and altered signatures, signed overdraft, conflicting nonce, idempotent resubmission, a process interruption with a pending transfer, proposer replacement, and history recovery by a restarted validator. The public verifier replays genesis possession, certified round proofs and ledger bytes using trusted chain and terminal commitments.

## Run the isolated qualification

```sh
python -m qualification.live_admission_campaign \
  --sqisign-archive runs/pq-submissions/sqisign.zip \
  --faest-archive runs/pq-submissions/faest.zip \
  --validators 4 --heights 8 --tls --output runs/live-admission
python -m qualification.live_admission_campaign \
  --sqisign-archive runs/pq-submissions/sqisign.zip \
  --faest-archive runs/pq-submissions/faest.zip \
  --verify runs/live-admission --chain-id "$TRUSTED_CHAIN_ID" --tip "$TRUSTED_TIP"
```

The campaign uses disposable keys and independent processes. The transport campaign can require mutually authenticated TLS 1.3 peers. Traffic remains on one host in this qualification. The intake originates one ordinary transfer per block. Reserve and governance operations belong to a separate authorized ceremony. Deployment requires independently administered peer and custody infrastructure, separately pinned transport trust, bounded connectivity, and external review.

## Français

Un opérateur soumet un transfert signé dans le répertoire privé de son pair. Chaque pair contrôle la politique, le montant et le nonce selon le registre certifié. Le reçu de dépôt confirme la conservation de la demande. Le certificat natif établit le règlement.

Les essais utilisent des clés jetables et des processus indépendants. Le rejeu vérifie les certificats et les soldes. Le service d'admission n'autorise que les transferts ordinaires. Les opérations de gouvernance et de réserve suivent une cérémonie distincte.

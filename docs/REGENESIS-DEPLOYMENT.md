# REGENESIS deployment candidate

This valueless testnet profile runs one coordinator and four or seven validator services. Every validator creates and keeps its own blockchain signing wallet. A coordinator gathers signed votes and delivers certified blocks, which nodes verify before persistence. Four validators require three votes and tolerate one Byzantine signer in the quorum intersection argument. Seven require five and tolerate two. The count is part of the pinned genesis.

The coordinator is an availability dependency. Possession of its bearer tokens allows requests and does not confer validator signing keys or authority to transfer another account's balance. A coordinator or network fault can leave incompatible durable vote locks. Restarting against a different proposal is unsafe. The transport supports connecting independent hosts, while the qualification fixture runs distinct services and OpenSSH servers on one machine. Geographic or administrative independence and automatic Byzantine view change require separate qualification.

## Ceremony and enrollment

Install the same reviewed release commit on each host. Assign a distinct loopback RPC port to each validator and keep the role names stable. Use host-specific OpenSSH Ed25519 host keys. On each validator host run:

```sh
python -m cryptogenesis.multihost prepare-validator --directory node-data \
  --validator validator-1 --port 8761
```

Each protected directory contains a private role wallet, a private role-specific bearer token file and a public `registration.json` with proofs of possession of the declared keys. Transfer the registration over an authenticated channel. Keep the signing wallet on the validator host. Transfer a copy of its token file over a separate private channel to the authorized coordinator, under a distinct filename with mode 0600. Never publish tokens or wallet files. The genesis coordinator needs only the public registrations for assembly.

```sh
python -m cryptogenesis.multihost assemble --directory coordinator-data \
  --name "CRYPTOGENESIS valueless rehearsal" --alice-balance 1000 --bob-balance 0 \
  --registration registrations/validator-1.json --registration registrations/validator-2.json \
  --registration registrations/validator-3.json --registration registrations/validator-4.json
```

For an isolated reserve rehearsal, add `--research-reserve` at assembly. This pins the experimental classical reserve profile at genesis and leaves the reserve inactive until detached governance authorizes its admission. The ordinary valueless profile remains the default. Keep the rehearsal on authorized private infrastructure.

Distribute the generated public `genesis.json` and separately communicate its `chain_id` over an independently authenticated channel. Verify the identifier on each host before exposing the link. All signed values and balances are test values.

```sh
python -m cryptogenesis.multihost install --directory node-data \
  --genesis genesis.json --expected-chain-id "$CHAIN_ID"
python -m cryptogenesis.multihost serve --directory node-data
```

Use one service account and protected storage directory per validator. The HTTP listener binds strictly to `127.0.0.1`. Permit a dedicated coordinator SSH key to forward only to this listener. For example, use the following `authorized_keys` restriction with an independently installed coordinator public key:

```text
restrict,port-forwarding,permitopen="127.0.0.1:8761" ssh-ed25519 PUBLIC_KEY
```

Configure SSH access to prevent shells or other channels for this identity. A dedicated SSH service can use `MaxSessions 0` and `AllowTcpForwarding local`. Confirm the actual effective server configuration on the target machine. Keep the SSH service on authorized networks and point firewall rules at expected operator addresses.

## Pinned transport

Create the operator's manifest with `schema`, `chain_id`, and `peers`. Every validator entry supplies `host`, `ssh_port`, `user`, `host_key`, and `rpc_port`. Obtain the complete host public key through an independently authenticated channel. Paste only the key type and base64 public key, omitting the comment. Provide every genesis role and each verified host key exactly once. Example shape for one entry:

```json
{
  "schema": "cryptogenesis.ssh-peers.v1",
  "chain_id": "verified chain identifier from ceremony.json",
  "peers": {
    "validator-1": {
      "host": "validator-1.example.org",
      "ssh_port": 22,
      "user": "cryptogenesis",
      "host_key": "ssh-ed25519 VERIFIED_BASE64_HOST_PUBLIC_KEY",
      "rpc_port": 8761
    }
  }
}
```

```sh
python -m cryptogenesis.multihost configure --directory coordinator-data \
  --manifest peers.json --control tokens/validator-1.json --control tokens/validator-2.json \
  --control tokens/validator-3.json --control tokens/validator-4.json
python -m cryptogenesis.multihost tunnel --directory coordinator-data --identity coordinator-ssh-key
```

Run the ordinary CLI in a second terminal:

```sh
python -m cryptogenesis status --directory coordinator-data
python -m cryptogenesis transfer --directory coordinator-data --sender alice --recipient bob --amount 10
python -m cryptogenesis.multihost snapshot --directory coordinator-data --output certified-chain.jsonl
```

The transport pins each host key, requests non-interactive authentication, and sends each bounded RPC through an OpenSSH direct channel. There is no local forwarding listener on the coordinator. A stale or missing tunnel fails closed. Session startup checks the role and genesis on every configured host. The default preflight requires all validators. A standby using `--allow-quorum-start` can start from a verified quorum. An active roster can tolerate outages while quorum remains. Each request authenticates its pinned host key. OpenSSH host and user authentication rely on their own assumptions. This profile uses classical Ed25519 SSH identities, so their authenticity requires independent evaluation under any real break of that family. The threshold and certificate checks remain part of every ledger authorization. Loss of SSH identity can affect link confidentiality, endpoint authenticity and availability.

## Recovery and rollout boundaries

The snapshot command exports public certified history. Use it with the [detached governance workflow](REGENESIS-PROTOCOL.md) to distribute current requests, collect approvals from the surviving key owners, and submit the assembled transaction through the coordinator. The coordinator never needs the validator signing wallets. A validator can stage the private replacement wallet on its own host as `wallets/<validator>.v<version>.wallet.json`. The node selects it after replay establishes the matching certified policy.

For a failed link, preserve the coordinator's saved proposal and original validator databases. Reconnect with the original configuration and the pinned host keys. Resume the exact pending proposal through the existing coordinator commands. The coordinator validates complete certified history from the pinned genesis before synchronizing a lagging validator. Where historical authorizations may be forgeable, establish a separately authenticated current checkpoint through the history verification workflow before trusting an archive as canonical.

Genesis accounts and signed amounts have no financial value. The deployment tooling prepares the valueless profile. Production custody, alternative SSH host authentication, automatic consensus failover, membership changes, independent host operation, and financial launch require their own qualification.


## Exploitation en français

Chaque validateur crée ses clés sur son propre hôte avec `prepare-validator`. Transmettez au coordonnateur le fichier d'inscription public. Conservez le portefeuille sur son hôte et remettez le jeton de contrôle par un canal privé distinct. La cérémonie `assemble` rassemble quatre ou sept inscriptions et produit la genèse. Vérifiez son identifiant par un canal indépendant avant d'exécuter `install`, puis `serve`.

Le service du validateur écoute sur l'interface de bouclage. Le coordonnateur utilise `configure` et `tunnel` avec une clé SSH et des clés d'hôtes vérifiées. La première configuration exige un port local distinct et une identité SSH distincte par validateur. `snapshot` produit une archive publique vérifiée. En cas de panne, conservez les bases du vote et soumettez de nouveau la proposition exacte. Le test répète cette récupération avec trois votes sur quatre et cinq votes sur sept, sur un même hôte. L'exploitation de domaines de panne indépendants reste à qualifier.

References [OpenSSH client](https://man.openbsd.org/ssh) · [OpenSSH server](https://man.openbsd.org/sshd)

# AGIJobManager scale qualification on Geth

The adapter runs the issue #72 frozen workload using the unchanged AGIJobManager v1.20.2 Manager and mock token. Use the authenticated compiler output from the retained [head-to-head fixture](https://github.com/MontrealAI/CRYPTOGENESIS/tree/d06f4da7b86c3d790c4906722da629f8c73a7cd5/qualification/agijobmanager_head_to_head). The pinned execution client is Geth v1.17.11, commit `8f1cb1550562e2066276b9b815af025758e03926`, on the Osaka fork of a disposable chain 1337. The launcher uses a single loopback-only development sealer and requires fresh valueless roles.

## Execute and replay

Choose an empty campaign directory. Keep the signed plan file available by its SHA-256 and keep the entire campaign private while the fixture wallets exist. The launcher uses an exclusive local lock.

```bash
campaign="$(mktemp -d)"
SOVEREIGN_LAB_PLAN_SHA256="$trusted_plan_sha" \
  bash qualification/agijobmanager_transcendence/geth-local.sh \
    "$authenticated_assets" "$campaign" "$frozen_plan" "$population"
```

The run first opens the frozen Manager with the original 46 signed setup and application receipts. It then signs at most 32 transactions per same-signer window, reconciles the signed hashes to canonical receipts, and records a durable checkpoint before proceeding. At the fund checkpoint every enrolled Job must be read at the same block hash with its distinct ID, unchanged specification, employer, payout and unassigned status. The runner checks the asset balances and all five liabilities against an independently computed terminal expectation. The final immutable anchor is the last enrolled receipt's block. Geth's dev sealing can advance logical timestamps, while physical deadline and independently operated finality qualification are separate.

If a run stops, retain its private in-flight journal and closed local store. A failure pauses future signing. For a previously approved recovery, use the archived history and explicit amendment; require one matching chain, Manager, token, committed height, role identity, and actual and pending nonces. The amendment on the 1,000-Job run is specifically limited to a single finite ERC-20 allowance increment and retries of four demonstrated zero-effect reverts. The direct Geth path-mode restart refused the opening state's historical reads. Restoring the same signed chain into a hash-state archive supplied those reads, kept the original history, and supported the bounded same-Manager recovery.

The launcher exports actual canonical blocks and imports those blocks into a separate, empty keyless Geth archive. It checks the 46 opening receipts and all enrolled workload and recovery receipts plus the full historical funded and terminal Job rows. Check individual token moves and bond accounting by passing independently retained identifiers to the oracle.

```bash
node qualification/agijobmanager_transcendence/geth-oracle.mjs \
    "$ethers_directory" "$campaign/evidence" "$trusted_plan_sha" \
    "$trusted_terminal_hash" "$trusted_archive_sha"
```

Only publish the evidence directory and explicitly selected public failure receipts or block archives. Exclude the durable signature-intent journal, fixture keys and mutable producer/reader stores. Developer wei fees, token micro-units, client execution times and recovery measurements have separate units. Distributed operation, public Ethereum consensus finality, network service parity, energy, human costs, external capital costs and sustained duration remain open.

## Français

L’adaptateur exécute le contrat AGIJobManager v1.20.2 d’origine sur un réseau privé sans valeur. Il vérifie chaque reçu de transaction, rassemble tous les Jobs financés au même bloc, puis vérifie les règlements, les annulations, les cautions, la propriété et les cinq soldes de passif. L’archive publique permet une restauration Geth sans clés ni base de données préexistante.

L’expérience de 1 000 Jobs a révélé l’épuisement de l’autorisation ERC-20 de l’agent malgré son solde disponible. Un avenant distinct a autorisé la hausse minimale nécessaire pour les cautions restantes. Le même gestionnaire a réglé 750 Jobs et en a annulé 250 après reprise. L’archive conserve les quatre refus, le changement d’autorisation et tous les reçus terminaux. La garde indépendante, la finalité publique, la comparaison opérationnelle à service égal et le coût intégral restent à qualifier.

## Funded-only Ω-10K

Supply the prospectively frozen `FUND_ONLY` descriptor and a new campaign directory to the same launcher. The exact opening has 399,999,999 micro-units of employer funds and 399,999,998 micro-units of remaining employer allowance. The earlier one-unit cancellation refund returned cash after consuming one unit of approval.

The 10,000 existing payout terms require 1,000,039,994 micro-units in escrow. The application fixture adds precisely 600,039,995 micro-units to the employer through the unchanged mock token and signs an employer allowance increase of precisely 600,039,996. No extra authorization is given to the agent, reviewers or fee recipients. The resulting mock supply is 1,440,039,995. The adapter checks both role nonces at the actual frozen opening, persists a capitalization binding before signing, and checks the two actual outcomes independently in the fresh archive.

The fund-only result keeps `lifecycle_terminal` and `disposition` null. All 10,000 Jobs are outstanding and unassigned at the final archive anchor. Use `PASS_FRESH_GETH_FUNDED_ONLY_REPLAY` as proof of local funding capacity. The settlement, sustained-operation, distributed and superiority gates retain their separate decisions.

**Français.** Le volet de 10 000 Jobs conserve chaque obligation financée et non assignée. Il ajoute exactement 600 039 995 micro-unités sans valeur au compte employeur et augmente son autorisation de 600 039 996 micro-unités. La restauration vérifie cette capitalisation et chacun des 10 000 contrats de travail au même bloc. Le règlement du palier de 10 000 Jobs reste à exécuter.

## Resource-guarded checkpoints

The `FUNDED_NDJSON_V1` layout writes one Job observation per line. The compact checkpoint commits to the number of rows, bytes and SHA-256 at one application block. The fresh reader compares each row against a canonical call from the restored archive. An interrupted write cannot serve as a completed checkpoint. Use `freeze 100000 funded-only.json --funded-only --resources resource-envelope.json` to bind the measured Linux resource envelope before launching this arm.

A frozen resource envelope protects the 3 GiB reserved for the concurrent native experiment and checks the actual campaign filesystem, inode count, host available memory, driver RSS and wall-clock budget before signing windows. It also samples earlier retained checkpoints during cold replay. The Geth launcher uses the measured 128 MiB Pebble profile and a 4,096 MB low-disk shutdown threshold. Resource observations are recorded per window, with the last reconciled height in every refusal. A reserve check observes shared resource headroom and preserves the ability to resume at an intact boundary. It does not impose a hard quota on unrelated processes.

**Français.** Les vérifications de ressources précèdent les fenêtres de signature. Le pilote protège l’espace réservé à l’expérience native et conserve le dernier bloc rapproché en cas de refus. Les Jobs sont vérifiés un à un dans une archive fraîche, avec une empreinte de l’ensemble des lignes.

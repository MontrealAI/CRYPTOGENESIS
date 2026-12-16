# Historical TEST continuity · Continuité historique TEST

This signer-free check uses the native ledger and witness code from the downloaded station1 package against **two independent archived histories**. It never starts a chain, serves an endpoint, contacts the portal or loads a wallet. Never combine the two roots.

Cette vérification sans clé de signature utilise le registre natif de station1 et deux historiques TEST distincts. Elle confirme les reçus passés et la conservation des droits inscrits sur chaque historique. Elle ne prouve ni la disponibilité du réseau ni un solde actuel.

## Reproduce / Reproduire

Use a trusted local copy of the [station1 build](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7780368885) and its documented runtime, including Python 3.12.16 and Wasmtime 51.0.0. Set ZIP to the downloaded station1 file and REPO to a checkout of [the public synthetic #204 revision](https://github.com/MontrealAI/CRYPTOGENESIS/commit/50544035a96c7fbf922aba4c979c1c7555290e68). Run from this directory. The two archive hashes are pinned in the script. Independent review of the package and trust anchors remains necessary.

Utiliser la version station1 et son environnement documenté. ZIP désigne le fichier station1 téléchargé. REPO désigne la racine du dépôt à la révision synthétique #204 indiquée ci-dessus. Exécuter depuis ce dossier.

~~~sh
set -eu
umask 077
work=$(mktemp -d)
printf '%s  %s\n' eec6027551ea68394626b349924be85366d86da32ec4ac0743255648a440163d "$ZIP" | sha256sum -c -
python -I -B -m zipfile -e "$ZIP" "$work/node"
base="$REPO/research/genesis_test/join/native/multiuser"
python -I -B continuity.py "$work/node" "$base/inherit/evidence/registry19.tar.xz" \
 "$base/live/continuous/mesh/legacy/evidence/history.json.xz" > "$work/observed.json"
cmp result.json "$work/observed.json"
sha256sum "$work/observed.json"
~~~

Expected SHA-256 / Empreinte attendue · f80b1fa19d05fcb11fff84f73ec60eb5b37aac8188c6cec3712669cc8fddad11

## What was checked / Portée

- Native replay authenticates each historical checkpoint at issuance, checks active-roster certification, re-executes the block and compares the complete settlement. A second transition pass checks ownership policies, account nonces, transfers, fees, cumulative conservation including locked funds, and the exact state of the outstanding Job during both changes. Every event has a receipt CID and history prefix CID. These computed CIDs make no claim of external pinning.
- Registry19 · Compute admission at h6. Forty TEST stayed in escrow through the h9 validator replacement and h10 Commerce admission. Exact submitted Job digest on both changes was 7613fcb930e69e1fc80b198dd5594a2584044e3967d0c0fbd3900ea1c685bbfe. One settlement at h13. Second replacement at h14, incoming seat e from the first replacement counted at h15. Storage grew from 80 to 81 pages at h18. A payment settled at h19. A deliberately restricted reader policy refuses the h18 capability before applying it. This policy check has no bearing on an untested client binary.
- Synthetic LEGACY · The archive check locates the unique sponsor grant by public holder-policy digest without supplying the original transaction ID. Duplicate and cross-chain lookup lists are refused. Balances at h2, h3 and h4 were 100, 107 and 93 TEST with final nonce 1. No live wallet possession, fresh witness, entitlement decision, portal shutdown chronology, network retrieval or physical device handoff is inferred.
- Les 19 blocs du premier historique préservent les droits des titulaires et les 40 TEST bloqués pendant deux changements. Le second historique établit un crédit synthétique unique et le paiement ultérieur. Aucune autorisation de mise en service, aucune distribution réelle.

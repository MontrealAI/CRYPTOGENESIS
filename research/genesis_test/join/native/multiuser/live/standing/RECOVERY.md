# SOVEREIGN Ω ∞ · Verify without the host / Vérifier sans l’hôte

[Standing TEST viewer](https://sovereign-live.montrealai.chatgpt.site/) · [Français](https://sovereign-live.montrealai.chatgpt.site/?fr) · [Original archive](https://sovereign-receipts.montrealai.chatgpt.site/)

**Finality paused.** The standing preview certified Compute activation at block 1. Its temporary browser seats stopped reporting. The last count of four is stale. No second block, guest balance, continuing quorum or watched sequence is asserted on this history. The separate preflight includes a payment at 3 and a settlement at 11. No preflight block belongs to the standing history.

**Finalité suspendue.** Le bloc 1 confirme l’activation de Compute. Les quatre validateurs du dernier rapport ne répondent plus. Ouvrez un reçu, choisissez **Enregistrer la preuve**, puis **Vérifier** et sélectionnez ce fichier JSON. Aucune clé de portefeuille n’est requise. Les 12 blocs de l’essai sont distincts. Les preuves permettent de relire l’historique, sans donner le droit de signer. Conservez tout paiement en attente sans le renvoyer.

## What survives

The standing room digest is `ff44b144ffc08830ee2af9045e92a482ffb8dbf8b5d3d9425a4166228bb4cf05`. The [cold read](evidence/standing-cold.json) records the chain, first block, CID and settlement. The [compressed public proof](evidence/standing-proof.json.xz) has SHA-256 `204ac59bd13202b29ec23e41c3114f5962fb9f90b75cb82e8e3640f1a3edad37`. The proof contains the published configuration and raw CID objects only. It contains no signing authority.

The separate preflight digest is `db4fcb53fe36cd79221b5faa89d4abd5dda6c04b12fdc6c054a887a37aed67ae`. Its [public session bytes](evidence/preflight-session.json) and [trial](../evidence/pilot.tar.xz) reconstruct every historical prefix. Preserve those files byte for byte. The previous archive and historical links remain independent.

## Rebuild the read-only viewer

This directory pins the deployed viewer and its two wallet input files independently of the sibling reader candidate. Use a trusted checkout of this PR and the [build prerequisites](../README.md). Work from this directory. Tests used Python 3.12.16 and Node 24.24.0. Use the same native profile and dependencies as the parent rehearsal. Save the built client and dependencies independently before losing access to build infrastructure. The blank destination is deliberate. No command below contacts a signer, starts a validator or opens a port.

```sh
export PYTHONPATH="$PWD/../../../../../../..:$PWD/../../../web:$PWD/../.."
D=$(mktemp -d)
umask 077
xz -dc evidence/standing-proof.json.xz > "$D/standing.json"
python portable.py "$D/standing.json"
node --test room.test.mjs relay.test.mjs
python -m unittest test_portable
python assemble.py "$D/private-kit"
python mirror.py "$D/private-kit" "$D/read-only" > "$D/verified.json"
python compare_reader.py "$D/read-only" > "$D/comparison.json"
cmp "$D/comparison.json" evidence/reader-comparison.json
```

If an exact built client is already retained, supply it to mirror.py in place of the private kit. Never publish the kit. Keep only the read-only output on the substitute static origin. The builder checks its public assets against [the manifest](evidence/reader-v4.json), replays both histories, recreates 54 raw objects including intermediate manifests and sets availability to closed. Use the root of a static HTTPS origin that preserves extensionless paths, serves Wasm as application/wasm and returns the named CID for a raw-format query. Do not redirect missing proof paths to HTML. Keep the fragment when opening an old receipt on the substitute origin. Original-domain continuity also requires DNS or hosting control. No independent hosting handoff has been observed.

Run `python portable.py FILE.json` for native verification of a downloaded public proof. Run `node verify-offline.cjs "$D/read-only" FILE.json` to replay the same file through the pinned viewer and WebAssembly worker with Node file adapters. Neither accepts wallet backups. Both pin the first manifest and replay at the certified issuance times. A correct receipt cannot prove the latest available balance or that validators are online. Use trusted code and an independently obtained digest. Local storage only helps detect a shorter or divergent standing feed on a returning browser.

## Operating decision

- The original TEST operator owns the incident record in [#184](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184). Confirm any surviving original signers and their exclusive, continuous journals privately. Never post recovery material. This preview persisted no resumable signer keys. If three authorized seats did not survive, history remains read-only. A new deployment of the viewer cannot authorize a replacement.
- Keep proposals, pending IDs and signed receipts distinct. Do not resend pending transfers, synthesize a lease, switch the standing pointer or create another genesis as recovery. Preserve even the incomplete histories in [ROOM.md](../ROOM.md).
- Permanent operation still needs named hosts, independent exclusive signer custodians, off-host IPFS retainers and an incident lead with accepted C$0 commitments. Demonstrate cold same-chain continuation, stale-seat refusal, a physical cellular restore, and independent change and settlement before relying on balances. No production or financial actions.

## Deployment and adverse results · 2026-12-16 UTC

| Viewer | Site source | Observations |
|---|---|---|
| [v3](evidence/reader-v3.json) | `4ee23311d32487d775c6e295608de0ccf8ab0ac2` | English pause and French pause, h1 download and local import passed. Separate h11 verified and downloaded. Cloud Chrome renderer failed during file selection and on later navigation. |
| [v4](evidence/reader-v4.json) | `57cf6aa8cb9de8785a1b57914ad63d7ffb8d2027` | Only watch.js changed. Release the verifier on pause or page exit. French h1 and separate h11 verified. Browser lost the tab before a new download and a restored renderer crashed. Long-file browser round trip remains open. |

Readback matched all 27 non-HTML client files on v4. Both HTML responses included a hosting challenge script and matched after removing the insertion. One early v3 stream.js read differed during deployment and matched on recheck. No serving-edge byte identity claim for HTML. The hosting provider and browser failure cause have not been independently isolated.

[Four comparisons](evidence/reader-comparison.json) matched native and reader height, transaction, block, signer list and settlement. The first mirror attempt expected twelve scripted events. The corrected builder uses all twelve certified entries including the bootstrap. The initial Node adapter emitted file descriptor warnings. Explicit worker output handlers removed them on rerun. Rebuilding the public directory from the isolated sources reproduced all files. These are local read-only recovery tests. Neither off-host IPFS availability, independent custody, nor a new certificate after recovery follows from them.

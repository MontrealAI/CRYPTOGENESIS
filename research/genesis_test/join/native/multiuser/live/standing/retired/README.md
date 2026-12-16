# Block 1 · Read-only / Lecture seule

The original preview ended. Its operator session launched WebKit 26.5 with separate non-persistent browser contexts. On 2026-12-16 UTC the operator environment had no running controller or WebKit signers. The controller log ends after the first certificate and readiness message. The original signing records cannot be validated in running contexts. The in-memory signing keys and journal bindings are non-resumable. We cannot establish the cause of exit from these observations. No private input or key reconstruction was attempted.

**Final decision for this identity** — retain as read-only. Nothing in the raw proof authorizes a new signature. The last reported time of 00:10:52.634 UTC remains historical. No additional transactions or balance transfers. No new genesis was created.

**Cette chaîne TEST est fermée.** Son bloc initial et ses reçus restent vérifiables. Aucun portefeuille ni solde ne passe automatiquement sur une autre chaîne. Tout prochain réseau TEST aura sa propre identité et exigera un choix explicite.

## Evidence

- Public Site source `8d6a7cda8444a295538285ccd38ef99d3909d6db`. [Application hashes](build.json) exclude the hosting descriptor. Full hosting manifest SHA-256 `2aa5b1106c844775cd67dddd1eba9ee28191a27ce49f5e63710dac190936f37a`.
- [Readback](hosted.json) confirms the original pointer, frozen status and HTTP 405 on an empty unsigned submission. No queue access. Hosting canonicalizes index.html and wallet.html via HTTP 307. The initial hash audit stopped there. After checking the canonical paths, all 25 non-HTML assets matched. Both HTML pages matched after removing a hosting challenge script.
- [Original](original.json) fetched five raw objects on each side of publication. Identical native replay. [Distinct historical preflight](preflight.json) fetched 38 objects and reproduced its existing twelve-block result. Both use the hosted HTTPS store. No independent IPFS availability claim.
- [Offline gap test](gap.json) ran on Node 24 with the deployed WebAssembly worker, a read-only file transport and the previously certified preflight. After block 9 it refused two reads, retained the verified prefix, accepted 10 and 11 exactly once from the next manifest, ignored a duplicate and refused rollback. This exercises the reader without any new block production. No live client, wallet, Job, validator restart or recovery is credited.

## Reproduce

From the parent directory, follow [the original reconstruction steps](../RECOVERY.md) to produce the exact private kit and read-only mirror. Run the following from that same directory.

```sh
python retired/build.py "$D/private-kit" "$D/retired" > "$D/hashes.json"
cmp "$D/hashes.json" retired/build.json
node --test retired/archive.test.mjs room.test.mjs
node retired/gap.cjs "$D/retired/client" "$D/read-only" > "$D/gap.json"
cmp "$D/gap.json" retired/gap.json
```

The former mailbox is absent from the deployment. Preserve the existing read-only object store, receipt paths and original identity. Never serve the private kit. Returning wallet bookmarks lead to a bilingual closure notice, without reading, migrating or clearing wallet storage.

## Separate commissioning

The [existing #184 process](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7751634198) remains the only intake. Site Coordination needs a named operator's continuing C$0 acceptance covering origin and relay service, exclusive validator and witness custody with restart records, separately administered proof retention and incident cover. Keep coordinates and signatures private. A timed trial cannot establish continuing responsibility.

Reserve a distinct identity and storage namespace for the new TEST chain. Preserve the original archive paths. Require explicit chain selection and bind all pending transactions, receipts and wallet records to their authenticated origin. Reject stale signers and unrecognized histories. Never reuse the disposable bootstrap, seed balances from this preview or move an existing wallet implicitly.

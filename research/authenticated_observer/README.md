# Recover a certified prefix · Reconstituer un historique certifié

This is a read-only integration of the [#439 research session](https://github.com/MontrealAI/CRYPTOGENESIS/tree/773610fd190765da81d03cad25b6ef96e398db68/research/r318_mixed_lab) with the repository’s authenticated peer transport. No consensus, key, release, admission or historical file is changed. It operates on the original v3 four-process research certificates. It cannot load TEST-Y H15 or LIGHT.

## What the reader verifies

The local caller supplies an independently pinned topology, unique origin and exact target. The client checks TLS 1.3, the issuing authority, the endpoint name and its leaf pin. The server checks an enrolled client certificate. This layer uses disposable P-256 transport certificates in the test. The original native ML-DSA and SLH-DSA policies still authorize every accepted timeout, phase and block. A TLS session does not certify a block.

An unavailable or unverified source cannot advance the ledger. The reader takes the next seal from a different pinned source, verifies it against the current parent and compares the committed native block with the staged result. Only return a result after the final origin, height, tip and state root agree. If the function raises, keep the partial directory for diagnosis. Never use it as a verified checkpoint. Use a new empty destination for cold reconstruction.

The packet receiver uses a content address per request to stay within the existing path grammar. It shares admitted bytes only within one peer and context. On a reported interruption it retries the exact packet only after the endpoint confirms the complete unchanged snapshot. Transport errors cannot trigger a retry. The reopened journal verifies its original timeout quorum with a fresh in-memory session. The second endpoint must not inherit unverified pending packets. Replacing a transport source is distinct from replacing a validator.

## Replay the retained observation

Use the original authenticated #439 v3 key-free history, the isolated runtime prepared following that study, Python 3.12, Node 24, OpenSSL 3.5 and its locked Wasmtime 51 input. Do not use a plain main ledger, a different instrument, user-site Python packages or synthetic replacement records. Verify the two inputs below against [the retained report](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-8256109432). The portable private kit includes the isolated interpreter inputs and their manifests.

* Native ledger SHA-256 after the original #439 preparation is `5dc04e368d1d13022c14bf10addf37ca78e68a2da2fdd2709f13c0bc8faad500`.
* The original controller summary SHA-256 is `dbe0e2389be3300bce78146b3b45a7d7daeff7d71b9e60847aa1f852833dae5d`. Obtain this separately from the candidate sources.

Set LAB to the exact #439 research module directory, RUNTIME to its prepared root including the native qualification modules, and HISTORY to the v3 directory. Use an isolated environment with only the locked dependencies. This loopback test never starts a signing process.

```sh
PYTHONNOUSERSITE=1 PYTHONPATH="$LAB:$RUNTIME" python3 -B research/authenticated_observer/check_sync.py "$HISTORY"
```

Observed locally on the supplied prefix. Two verifier interruptions, one failed index read, one cross-source cache hit, zero new votes. Heights 1 and 3 came from the first source. At height 2 the first source replayed an old seal. At height 4 it lacked data. Both recovered from the other source. After reopening, the wallet SDK identified the original 888-atom transfer and 9-atom fee. Reapplying the committed block did not change state. This does not prove public discovery, timing, independence, signer fencing or field readiness. The inherited v2 failed retry observation remains a failure.

## Vérification en français

Ce lecteur vérifie les certificats d’origine de l’essai local v3. Il utilise deux sources sur un même hôte. Le client et le serveur s’authentifient mutuellement. Les certificats temporaires de transport ne donnent aucun droit de vote. Chaque preuve native doit encore satisfaire aux deux familles de signatures. Vérifiez séparément les empreintes du répertoire de pairs et du point de contrôle. En cas d’échec, conservez le dossier incomplet sans le présenter comme vérifié.

La commande ci-dessus exige les modules exacts de la recherche nº 439, son environnement isolé et le dossier v3 sans clés de signature. Le registre ordinaire ne reconnaît pas cet essai. Après deux interruptions du vérificateur, le lecteur a retrouvé le même message au moyen d’un relevé complet et inchangé. Une lecture manquée ne déclenche aucune reprise. La deuxième source a fourni le bon certificat au bloc 2, puis le bloc 4 manquant. À la réouverture, le portefeuille a retrouvé un seul transfert de 888 atomes avec 9 atomes de frais. La relecture du même bloc n’a rien débité. Aucune mise en service, délégation ni substitution de validateur. L’échec d’observation de la version v2 demeure consigné.

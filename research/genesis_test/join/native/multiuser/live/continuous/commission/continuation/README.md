# Return on the same chain / Reprendre sur la même chaîne

[Participate / Participer](../PARTICIPATE-EN-FR.md) · [Original history](../integrated/START-HERE.md) · [Field procedure](../quorum/challenge/field_check/README.md)

**Closed, valueless TEST.** The [measured return](catch-up.json) uses the integrated 11-block history. A fresh observer process reopens its previously verified proof store before each subsequent notice. The test deliberately announces only heights 1, 4, 8 and 11 via local GossipSub. Two direct deliveries followed by two deliveries after peer and relay replacement made the reader execute 1, 3, 4 and 3 blocks respectively. This includes the D to E validator change. Each transition must pass native verification. The operator supplying a hint has no balance or finality authority.

The follower fetched 18 objects directly and 28 through the new circuit, 7,249,097 payload bytes. The three stale targets were rejected without changing the durable head. After the peer, observer and local mirror processes exited, a new Helia reader opened only the stopped store and proved the original payment at height 7 against the height-11 checkpoint. It reported no current balance and disabled writes. Reopening cost is outside the per-notice timer. These observations concern replay over loopback, not live block production or physical independence.

**Essai fermé.** Quatre annonces ont suffi pour vérifier les onze blocs de l’historique original. Le lecteur a rejeté trois retours en arrière. Après l’arrêt des processus, un lecteur Helia a vérifié le paiement du bloc 7. Il ne peut dépenser aucun solde. La perte physique d’un hôte reste à démontrer.

## Rebuild with public inputs

Use a fresh ordinary Debian 13 amd64 account with [the pinned reader runtime](../quorum/challenge/network/START-HERE.md). Place [mesh1](https://github.com/MontrealAI/CRYPTOGENESIS/releases/download/join1-tools-test-20261216.1/SOVEREIGN-NODE-TEST-mesh1.zip) and [u1](https://github.com/MontrealAI/CRYPTOGENESIS/releases/download/join1-node-offline-test-u1/SOVEREIGN-NODE-Offline-TEST-u1-UNSIGNED.zip) in INPUTS as mesh.zip and u1.zip. Authenticate the source separately. Use an empty private directory for SCRATCH. The script rebuilds from the released mesh and takes only the checked 8,531 dependency files from u1. It never imports the u1 history or the separate h516 archive.

~~~sh
set -eu
umask 077
bash rebuild.sh "$INPUTS" "$SCRATCH/build"
APP="$SCRATCH/build/reader/app"
python -I -B catch_up.py "$APP"
TEST_MIRROR2_APP="$APP" python -B -m unittest discover -s ../quorum/challenge/field_check
~~~

The rebuilt unsigned mirror2 ZIP was 87,999,392 bytes, SHA-256 `10b6cb0f5ea6da9858d3609f9959c2766398ee1cce10ced03e57f0f752074c1f`. All 8,576 entries checked. This exact author-side installation does not convey independent approval or a distribution signature.

## Three-seat recovery

The [separate control](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/49982100511/job/154065364477) ran 3 concurrent grants, 3 payments, 6 retries and a 29-object replay. It used an isolated 4 CPU, 8 GiB Debian container. The cgroup recorded a peak of 3,620,306,944 bytes, 259.021 CPU seconds and zero OOM events. The previous shared worker started with 2,646,496 KiB available. Its failed run remains distinct. Neither a host-wide OOM counter nor this comparison identifies an individual kernel victim.

The [combined workflow](../../../../../../../../../.github/workflows/returning-test.yml) reuses the headroom screen from #212 and runs the original integrated three-seat test in a disposable, network-isolated container. Read its actual job conclusion separately. It uses the original browser for payments. The QR build receives an independent UI test only. Two signer lifetimes do not prove an operating system reboot, overnight operation, independent operators or acceptance of a public route. No public listener, signing decision or opening.

# Two HTTPS gateways, one admission queue · Deux passerelles, une seule file

**Private, valueless TEST. Public opening on hold.** This experiment exercises the existing Debian runtime, the bilingual participant client and the [#205 reservation code](https://github.com/MontrealAI/CRYPTOGENESIS/pull/205) together. It gives two HTTPS processes one authority for admission. Only independent replay of the chain can establish settlement.

**Essai privé sans valeur monétaire. Ouverture publique en attente.** Deux passerelles HTTPS distinctes partagent une seule file d’admission. Le portefeuille vérifie les certificats et les reçus. Le service d’admission ne possède aucune autorité de validation. Sa panne suspend les nouvelles demandes.

## What changed

The original signed session names one historical origin. The unmodified wallet and viewer required that origin to equal the current browser origin, even after the signed directory authorized a replacement. A run with two new origins timed out before Join. After intake drained, all three validator journals closed cleanly at block 1. The measured successor resumed those same journals at block 1 with the identical room, network trust fingerprint and signed directory. No account had yet been created by a participant.

- The viewer and wallet check the original session against the pinned trust descriptor. The authenticated current directory must list the current HTTPS origin as both gateway and proof endpoint. The wallet checks again before reserving a turn. Only the active same-origin route receives the final submission. The network ID, validator code, settlement verifier and [one authoritative relay](https://github.com/MontrealAI/CRYPTOGENESIS/blob/d0e84abec452a58fcd9c9fb2bbc52447931df90b/research/genesis_test/join/native/multiuser/live/continuous/overlap/relay.py) remain unchanged.
- Each stateless front serves a pinned static client and relays a small set of room-specific operations to one TLS-authenticated loopback ingress. No front has its own queue or a second write destination. A busy response waits before signing. An uncertain submission must be reconciled by ID. No wallet addresses, session tokens or signer profiles appear in the evidence.
- The two localhost ports are separate origins. Each can read its own signed directory and access its own gateway. Origin isolation remains in place. No cross-origin write permission is supplied. Moving to another origin does not move browser storage. Public use would require an accepted stable URL and independently authenticated application and network configuration.
- The historical control opens fresh browser contexts on each origin and a third unlisted port, with only the first block’s public objects and no signer connected to the read-only test. A paused browser must never present a Join link. Unlisted origins cannot bootstrap. See [read-only controls](evidence/readonly.txt).

## Observed on 16 December 2026

[Build manifest](evidence/FRONTS.json) SHA-256 `7c11d67c09ebc2dcb4426d8d449686de4639af4e173b72ad0db54cd0b7cda3f1` matched two builds. The [trace](evidence/trace.txt), [wallet and ingress observations](evidence/observations.json) and [native audit](evidence/ledger.json) refer to one local chain. Three fresh Chromium contexts shared a browser process. Two used the first front in English and one used the second in French.

| Check | Observed |
|---|---|
| One Get TEST click per wallet | Three initial turn requests in the same measured millisecond. One signed request each. Three distinct grants of 100 TEST at blocks 2–4. |
| Three overlapping payments | Each wallet selected Send once. The three initial turn requests arrived within one measured millisecond. Payments of 6, 5 and 7 TEST at blocks 5–7. Three verified receipts and final balances of 85, 86 and 84 TEST in settlement order. |
| Contention | 41 busy responses before signing claims and 38 before signing payments. Automatic waiting. The third claim submission followed its first turn request by 28.752 s. No manual retry. |
| Duplicate control | After settlement, each of the six original envelopes was deliberately repeated once. All returned known IDs with no new block. |
| Independent native replay | Every certificate and settlement checked. Each wallet nonce advanced once. All 10,000 TEST accounted for, including 69 in fees. |
| Central admission stopped | Both still-running fronts refused fresh reservations with HTTP 503. Three signer journals then closed cleanly at block 7 with no pending intent. |
| [Fresh archive reads](evidence/recovery.txt) | After the original services stopped, a separate static copy served 29 public proof objects totaling 4,543,096 bytes at the second origin. Fresh French and English contexts checked the original grant at block 2 and the payment at block 7. Zero feed calls and zero submissions. The signed directory was still valid. |

**Résultat local uniquement.** Trois nouveaux portefeuilles ont reçu 100 TEST chacun en un geste. Trois paiements ont été vérifiés. La répétition des six demandes a laissé le registre intact. Après l’arrêt du service d’admission, les deux passerelles ont refusé d’ouvrir une nouvelle opération. Une copie statique a ensuite permis de vérifier les reçus des blocs 2 et 7.

## Reproduce in an isolated Debian 13 amd64 guest

Use the [original Debian release](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/join1-demo-test-v0.1.0-pre.1), the [pinned browser inputs](../../routes/community/README.md), [#205](https://github.com/MontrealAI/CRYPTOGENESIS/tree/d0e84abec452a58fcd9c9fb2bbc52447931df90b/research/genesis_test/join/native/multiuser/live/continuous/overlap) and the [integration1 builder](../stream/integration/README.md). Set absolute paths for ASSETS (the five release assets), APP (the verified browser directory) and OVERLAP (the #205 source directory). Work from this directory with a reserved, unprivileged guest. Requirements match integration1, including Python 3.12 with cryptography for the disposable route authority, the packaged Python 3.13 dependencies, Chromium 158.0.8127.0 and NSS tools. All listeners bind to IPv4 loopback. Use a private temporary directory with adequate disk and RAM for the disposable three-seat service and three browser contexts. A preflight memory check is specific to this test. It cannot size a production host.

~~~sh
set -eu
umask 077
export PYTHONDONTWRITEBYTECODE=1
T=$(mktemp -d)
python ../stream/integration/prepare.py "$ASSETS" "$APP" "$OVERLAP" "$T/integration1"
python prepare.py "$T/integration1.zip" "$T/fronts"
cmp "$T/fronts/FRONTS.json" evidence/FRONTS.json
tar -xzf "$ASSETS/Private-Linux-amd64.tar.gz" -C "$T"
unzip -q "$ASSETS/Website.zip" -d "$T/private/client"
PIN=7c11d67c09ebc2dcb4426d8d449686de4639af4e173b72ad0db54cd0b7cda3f1
bash "$T/fronts/runner.sh" "$T/private" "$PIN" > "$T/run.log" 2>&1
FIXTURE=$(awk '/^Private directory /{print $3}' "$T/run.log")
python -I -B export.py "$FIXTURE" "$T/run.log" "$T/public" "$T/observed"
cp "$T/fronts/FRONTS.json" "$T/observed"
PYTHONPATH="$T/private/lib" /usr/bin/python3 -B recover.py "$T/private" "$T/fronts" "$FIXTURE" "$T/public" "$T/observed"
for app in integration1 fronts
do
  PYTHONPATH="$T/private/lib" /usr/bin/python3 -B readonly.py "$T/private" "$T/$app" "$FIXTURE"
done
~~~

The harness always uses a new disposable TEST history by default. Its optional third argument is reserved for the original, clean one-block fixture before any participant request. Never use it on a copied, stale or uncertain signing directory. It is not an installation or production recovery procedure. Keep raw trial directories and logs private. If shutdown or verification fails, stop and retain them for diagnosis. The directory expires in one hour. Reproduce the browser controls before it expires. A new fixture changes all chain IDs, signatures, receipts, timings and route pins. The build manifest should remain identical.

Pour reproduire l’essai, vérifier les empreintes de la publication Debian et de la version intégrée. Exécuter les commandes dans un environnement isolé. Utiliser les chemins absolus. Ne jamais fournir une chaîne existante, un portefeuille réel, des clés ou une copie des journaux de signature. Les essais produisent de nouvelles identités synthétiques. Conserver les dossiers de travail et les journaux bruts en privé. En cas de divergence, interrompre les écritures et préserver l’état d’origine.

## Scope

These processes share one Linux machine, user account, time source and failure domain. One private admission process holds the queue in memory. A replacement must fence the old instance, drain or reconcile the mailbox and use the latest authorized state. Multiple such admission processes for this room would break serialization. The trial does not qualify ingress migration, uninterrupted proof access with that process off, sustained load, independent custody, physical device restoration, cellular access, remote transport, unattended restart or next-day operation. No production signing, release, DNS or public opening is authorized by this result.

Un seul hôte exécute les deux passerelles, le service d’admission et les trois signataires. La perte de cet hôte suspend le service. Aucune preuve de résilience physique, d’accès cellulaire ni de disponibilité le lendemain. Les engagements d’exploitation relèvent de [#184](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7780378300).

## One inbox per local signer service · Une seule boîte de dépôt

[The additional launcher](fence.py) uses the [existing exclusive directory lock](../../commission/admission.py) before running the unchanged #205 edge from the exact FRONTS installation. It checks the expected room and application files and refuses outstanding offers, responses and pending work on restart. If it refuses, preserve and reconcile the original mailbox and payment ID. Never clear a real mailbox to make this check pass.

[Four checks](evidence/fence.txt) used the original room identity from the h11 proof archive, a disposable closed projection, an inert item and a fresh loopback certificate. No validators ran. A competing allocator failed before opening its listener. After abrupt termination the replacement preserved and refused an unresolved item, then separately refused pending work with an empty inbox. The listener could reopen after reconciliation. Run from this directory after authenticating the private kit and rebuilding FRONTS. The check requires free loopback port 8765 and canonical absolute paths.

~~~sh
/usr/bin/python3 -I -B check_fence.py "$(realpath "$K")" "$(realpath "$T/fronts")"
~~~

For an isolated integration trial the intended invocation in place of the edge command is shown below. The launcher requires the native spool and does not accept the separate mailbox used to instrument the [delayed payment trial](gap/README.md) as evidence of exclusive native delivery. The launcher was checked separately after the payment trial. Active wallet claims have yet to be measured under this supervisor.

~~~sh
/usr/bin/python3 -I -B fence.py "$K" "$FRONTS" "$SPOOL" "$SETTINGS" "$EXPECTED_ROOM"
~~~

The lock coordinates cooperating processes on one stable local directory. The operator must keep the directory fixed, give only the selected guarded service delivery access, and remove all unguarded or alternate write paths before enabling intake. Copies on two hosts do not share a lock. Reservation state is volatile. A transfer may already be in the native ledger after interruption. Verify the original ID before offering any operation again.

Ce lanceur protège une boîte locale partagée par des processus coopérants. Une offre en attente interdit le redémarrage. Conserver les preuves et vérifier l’identifiant initial. Seul le service retenu doit pouvoir déposer des opérations. Deux hôtes avec des copies distinctes ne partagent pas ce verrou. Le contrôle de reprise est distinct de l’essai de paiements.

# Private TEST · Native archive synchronization

An operator can opt in to announcing the latest **locally verified** linked
native chunk on a separate first-CID-specific GossipSub topic. The original
reader topic remains independent. Neither message proves freshness or finality.
A node that has only historical data must continue to display it as historical.

## Host contract

Pass an optional native object in the approved prepareMesh policy. Omit it to
disable both publishing and following. The trusted host separately authorizes
the chain, public data store, allowed peers, duration and byte ceilings. Never
point this adapter at signing material or an unapproved private archive.

* first is the independent first-root CID from the authorized TEST pins.
* floor() returns the local NativeArchive.floor() or null for an empty archive.
* Provide read(key) only on a distributor. Return NativeArchive.read(key) as
  base64. Supply receive(link, pairs) only on an observer. Return the result
  of NativeArchive.receive after native validation and durable append. The
  Python adapter stays in the source checkout with the native dependencies.
* Serialize these calls on the archive's owner thread. Bind a single writer,
  check host authorization at the point of commit, enforce local storage limits
  and retain independently trusted recovery floors. Bound IPC time and size.
  The host must reconcile interrupted commits before another writer starts.
* charge(direction, peerID, bytes) must durably reserve 1 MiB on every fetch
  and serve before returning true. This is independent of the relay circuit
  ledger. Meter total wire traffic and enforce a hard external cutoff separately.
* The host may log redacted failures via onFailure(peerID, error). A bad peer
  loses its hint. Valid intermediate rows survive an interrupted batch.
  Requests are restricted to existing roster connections, with at most four
  heights per sync call and two simultaneous inbound responses.
* Stop using the existing mesh handle and independently withdraw access.
  No public route, automatic role activation or new validator is provided.

## Reproduce

In a disposable private Linux operator build with the pinned NODE dependencies,
run the following with a Python 3.12 environment containing the native archive
dependencies and the absolute path to this source directory.

```sh
./node check-mesh.mjs
./node check-heads.mjs "$PYTHON" "$PRODUCT/check-heads.py"
```

The test uses separate source, mirror and observer databases, the public h13
fixture and in-memory transport with Noise, Yamux, libp2p streams and signed
GossipSub. Heights 1, 5 and 13 simulate missed announcements. A false
receipt with a freshly recomputed CID must fail native validation. At h5 the
original peer stops, the mirror independently verifies the prefix and the
original database is deleted. A replacement peer supplies h6–13. After
removing the mirror database the observer reopens all 13 receipts. No private
proof input, external service, independent host or new settlement is involved.

## Français

Le rôle reste désactivé par défaut. Le premier CID doit provenir d’une source
indépendante. Seuls les blocs vérifiés par le moteur natif peuvent faire
progresser l’archive. Une annonce signée ne garantit ni la finalité ni la
fraîcheur. Réserver le budget avant chaque transfert. En cas d’arrêt, fermer
les accès et conserver le dernier état vérifié. Les essais ci-dessus utilisent
des données historiques et un transport en mémoire.

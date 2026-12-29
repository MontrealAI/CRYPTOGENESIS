# Private Constitutional TEST service

This Linux AMD64 experiment extends the [four-node exercise](../README.md).
A random `TEST-Y-` identifier, new participant, separate enrollment permissions
and a distinct build commitment prevent accidental reuse of its origin.
Only valueless TEST is admitted. R3.11 remains a proposed instrument. The
holder, validator and witness roles are disposable test roles under common
administration. No institutional action or operator consent is implied.

## Reproduce the disposable service test

Start from a clean checkout, with Bash, Git, Python 3.12.16 in a disposable
environment and Docker Engine with Compose v2. Run from the repository root.

```sh
kit=research/genesis_test/constitutional_experiment/serve
python3 -Im pip install --only-binary=:all: --no-deps --require-hashes -r research/genesis_test/constitutional_testnet/requirements-build.txt
bash "$kit/check.sh"
```

The build checks the #425 sources, packaging and original RC9 wheel. The
private Compose network has no published ports. Each validator uses separate
local signer, wrapping and exchange volumes. An offline wallet exports its
public policy to the installer. A separate TLS helper creates a short-lived
private test certificate and distributes only the public trust file to the
wallet. No signer belongs to the build context.

The test starts four validators, verifies both HTTPS language pages against
the Genesis digest from node 4 and disconnects node 3. A wallet on separate
volumes signs a 250-atom transfer. It closes the HTTPS connection before
reading the response. The other three validators and two witnesses finalize
H13. All validators are stopped, then restarted on the original stores. A new
wallet process retrieves and verifies the first receipt using only GETs. A
second payment of 700 atoms finalizes at H14. Two 9-atom fees leave 9,032 of
the original 10,000 atoms. Another client checks the same receipt. A networkless
reader independently replays the returned validator's public history.
The disposable test removes its own volumes and image on exit.

## Retain a distinct, short private exercise

Only on a separately authorized, isolated test host, after establishing the
protection window and coverage, use the following **instead of** the disposable
command to initialize a new project. This creates a new experimental Genesis,
performs the opening workload and leaves the private service at H12.
Never run this to restore history. Supply an absent absolute path outside the
checkout, on persistent private storage.

```sh
bash "$kit/check.sh" --new-private-test "$directory"
bash "$kit/control.sh" "$directory" status
bash "$kit/control.sh" "$directory" stop
bash "$kit/control.sh" "$directory" resume
```

Keep the directory and all 17 Docker volumes. The controller uses recorded
container IDs. Resume starts the same containers. Empty stores require a
one-use admission record consumed before enrollment. Interrupted enrollment,
missing stores or conflicting records require private recovery. Never
reinitialize them. A successful startup prints the public Genesis digest.
Compare it independently with the intended enrolled history before use.

The private reader provides `/en`, `/fr`, `/head.json`, `/genesis.json`,
`/block-N`, `/witness-N` and `/receipt/ID` at `https://node1:8443` inside
the project. The two HTML pages are read-only. Wallet operations use the
separate enrolled client, for example

```sh
bash "$kit/control.sh" "$directory" pay 250
bash "$kit/control.sh" "$directory" reconcile
```

Each payment must be an explicit dual-family owner signature to the fixed
builder account for one exact height, within the funded balance. Only one
payment is admitted per continuation block. The client seals an intent before
sending. A pending intent blocks the next payment. Reconciliation always
replays certificates, witness approvals and accounting. It never reposts.
If the submission never reached the server it can remain pending. Preserve
the journal for investigation. The wallet does not delegate its signing keys.

## Boundaries

The loopback variant in `local.py` requires the same staged Python modules and
compute dependencies. It retains all private TEST stores. Never publish them.
TLS trust lasts one day in the fixture. Expiry does not stop nodes or billing.
Stop the exercise within its authorized window. There is no hosted TLS,
automatic cloud shutdown or AWS installation here. Four services share one
Docker host, one administrative domain, fixed peer addresses and one coordinating
seat. Local locks do not fence copies on independent hosts. Loss of the coordinator
stalls progress until its original stores return. Replayed history proves a
certified prefix only. A trusted latest checkpoint is needed for host replacement.
No public browser enrollment, independently administered recovery, general smart
contract admission or unrestricted agent authority is claimed.

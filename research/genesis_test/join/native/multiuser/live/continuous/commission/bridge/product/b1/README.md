# B1 · Private TEST review only / Essai privé uniquement

HOLD. Unsigned Linux x86-64 candidate. Keep EC2 off pending authenticated
release, host limits and Founder cost confirmation. No AWS changes included.
Derived from the P1 runtime at #263 c20422ca19fe2e6aab63192127edc2ce9d9f792e.
No chain, payments or validators. Only one local IPFS status block is served.
A relay service starts, circuit traversal and total traffic limits remain unproven.
Use only on a dedicated signer-free machine. Never copy transport.pb.
After separate approval, verify outside the package using the independently
authorized TEST publisher identity and allowed_signers file on a trusted host.

    ssh-keygen -Y verify -f "$TRUSTED" -I "$PUBLISHER" -n sovereign-node-test-b1 -s "$SIG" < "$ARCHIVE"

Only after successful authentication, as a normal dedicated user, in a fresh directory

    umask 077
    tar -xzf "$ARCHIVE"
    cd B1
    sha256sum --quiet -c FILES.sha256 && ./nodectl init

Keep the printed peer ID. Initialize once only. For each private session set ID to
that exact saved public ID and END to the approved Unix expiry within 30 minutes.
No peer arguments means all remote peers denied. To approve a peer append its
public ID to start. Restart with the same ID and original deadline for roster
changes. On a second operator host append the first ID followed by @39102
as a single argument after mapping local 39102 to the first host's 39101
via a separately authorized pinned SSH forward. Use a separate port for
the second NODE listener. No public inbound NODE ports.

    ./nodectl start "$ID" 39101 39103 "$END"

From the Founder workstation with authenticated SSH alias sov-b1 and a
separately confirmed host key, during the approved window only

    ssh -NT -o StrictHostKeyChecking=yes -o ExitOnForwardFailure=yes -L 127.0.0.1:39103:127.0.0.1:39103 sov-b1

Visit http://127.0.0.1:39103/ locally. Expect chain null, peers 0 at first,
then peers 1 and seen increasing on both connected clients. Close SSH with
Ctrl-C. Emergency stop from B1 in a second terminal with ./nodectl stop.
Confirm processes exited. STOP persists. Quarantine the folder and retain
~/.sov-b1 privately. No automatic start or system install. Per-process circuit
credits reset on restart. No overall host bandwidth cap. No Internet trial yet.

FR · Laisser EC2 éteint. Archive non signée. Après authentification et autorisation,
utiliser un compte dédié sans clés de validation. Initialiser une seule fois.
Conserver l’identité et la date limite. Sans liste de pairs, aucune connexion
distante n’est admise. La page locale montre le réseau uniquement. Pour arrêter
et bloquer le redémarrage, lancer ./nodectl stop. Conserver l’état privé.

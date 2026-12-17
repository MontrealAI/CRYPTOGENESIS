# Browser validator relay replacement / Relève du relais des validateurs Web

**Disposable TEST, one host, loopback only. No installed deployment, public
ingress, independently operated relays, or production TLS trust claim.**

This additive `--wss-switch` mode is separate from #244's `--ws-first`.
It uses the same native browser WASM workers and ledger rules. At height 1,
browser round messages traverse the original TLS relay. At height 2, only
two browser pump loops start, below quorum. After an actual frame is forwarded,
the original relay closes its listener and sockets. The two running pumps report
the link loss, with no returned certificate. The same envelope is re-admitted
idempotently by all four native workers, and the controller opens fresh browser
sockets to a different TLS endpoint. The browser quorum certifies the pending
payment on the same chain. Heights 3–8 still use the driver for round traffic;
they qualify succession and NODE restart after the relay test, not WSS
propagation at those heights. The controller handles admission, selecting a
candidate seal, committing the verified block, and instructing browsers to
switch. The relays only forward frames. **No automatic route discovery,
reconnect policy or post-reboot browser signer recovery is claimed.**

Test TLS uses two generated loopback-only certificates and explicit, distinct
Chrome SPKI exceptions scoped to this disposable browser launch. It does not
disable global browser certificate checks. It is a test trust fixture, not a
release or field trust mechanism. An ordinary browser in the field needs
its own authenticated app/bootstrap, legitimate public TLS validation,
separately authenticated WSS origins and a client-controlled new socket.
Do not expose either test relay. Do not expect a WebSocket HTTP redirect
to serve as browser failover.

## Reproduce / Reproduire

Use the pinned browser core and package preparation in README.md, the working
Chromium executable and Python 3.12 with websockets 16 and Playwright, plus the
native OpenSSL 3.5 PQ provider. From the repository root:

```sh
p=research/node-app/browser-genesis/native-handoff
out=$(mktemp -d)
python3 -B "$p/native_handoff.py" --source "$PWD" --browser "$CHROMIUM" \
  --wss-switch --receipt "$out/relay-history.json"

# Use independently retained expected values for verification off the host.
sha=$(sha256sum "$out/relay-history.json" | cut -d' ' -f1)
chain=$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["history"]["chain"])' "$out/relay-history.json")
python3 -B "$p/check_native.py" "$out/relay-history.json" --source "$PWD" --sha256 "$sha" --chain "$chain"
```

The independent audit checks eight blocks, unique transaction IDs, the four
ordered replacements, the exclusive native restart, and Alice/Bob/fee balances
of 79/85/36 TEST with all 10,000 TEST conserved. In production, both the WSS
address and correct chain must be authenticated independently of this output.
The raw public archive excludes signing secrets. Do not retain disposable
private key files, port paths or browser workspace data.

**Français :** les navigateurs certifient le premier paiement avec le relais
d'origine. Au deuxième bloc, deux navigateurs perdent le relais avant le
quorum. Les quatre valident ensuite la même transaction, sans double débit,
par un nouveau relais TLS. Les blocs 3 à 8 utilisent le pilote de test pour le
transport des tours. Le contrôle natif indépendant vérifie l'intégralité de la
même chaîne. Aucun déploiement ni accès public n'est autorisé.

"""Serve the single-operator GENESIS dashboard and its local wallet."""

from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from . import client, codec, crypto, ledger, research, survival, testnet

WEB = Path(__file__).with_name("web")
FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/dashboard.css": ("dashboard.css", "text/css; charset=utf-8"),
    "/dashboard.js": ("dashboard.js", "text/javascript; charset=utf-8"),
}
MAX_REQUEST = 4096
WALLET_ACTIONS = {"wallet", "faucet", "transfer", "prepare-recovery", "recover"}


class PendingOperation(ValueError):
    """The testnet wallet already has a durable transaction in progress."""


class Operator:
    def __init__(self, network, evidence):
        self.network = network
        self.evidence = evidence
        self.wallet_path = network.path / "dashboard-wallet.json"

    def saved_wallet(self):
        wallet = {"id": None, "key_sets": [], "faucet_tx": None, "faucet_claimed": False, "pending": None}
        if self.wallet_path.exists():
            wallet.update(testnet.read(self.wallet_path))
        return wallet

    def wallet_status(self, state, wallet):
        identifier = wallet["id"]
        record = state["accounts"].get(identifier)
        if record is None:
            return None
        remaining = sorted(set(state["active"]) & record["recovery"].keys())
        return {
            "id": identifier, "balance": record["balance"], "recovery_ready": len(remaining) >= 2,
            "faucet_claimed": wallet["faucet_claimed"],
        }

    def live(self):
        nodes = []
        leader_state = None
        for name in self.network.peers:
            try:
                item = self.network.status(name)
                state = item["state"]
                nodes.append({
                    "id": name, "online": True, "height": item["height"], "head": item["head"],
                    "epoch": state["epoch"], "active": state["active"],
                    "accounts": {key: {"balance": val["balance"], "nonce": val["nonce"]}
                                 for key, val in state["accounts"].items()},
                    "health": "online",
                })
                if name == self.network.leader:
                    leader_state = state
            except (OSError, ValueError):
                nodes.append({"id": name, "online": False, "health": "offline"})
        wallet = self.saved_wallet()
        pending = wallet["pending"]
        return {
            "nodes": nodes, "network": testnet.read(self.network.path / "genesis.json")["network"],
            "leader": self.network.leader,
            "wallet": self.wallet_status(leader_state, wallet) if leader_state is not None else None,
            "pending_action": {"action": pending["intent"]["action"]} if pending else None,
        }

    def action(self, payload):
        if type(payload) is not dict or type(payload.get("action")) is not str:
            raise ValueError("invalid action")
        mode = payload["action"]
        if mode == "catastrophe":
            report = survival.run(self.evidence)
            return {
                "status": "ok" if report["verification"]["modeled_family_retirement"] else "failed",
                "message": "Isolated experiment completed.",
            }

        wallet = self.saved_wallet()
        pending = wallet["pending"]
        if mode == "retry-pending":
            if pending is None:
                raise ValueError("no operation is pending")
            return self.finish_pending(wallet)
        if mode not in WALLET_ACTIONS:
            raise ValueError("unknown action")
        intent = {"action": mode}
        if mode == "transfer":
            to, amount = payload.get("to"), payload.get("amount")
            if type(to) is not str or type(amount) is not int:
                raise ValueError("a transfer requires a recipient and an integer amount")
            intent.update({"to": to, "amount": amount})
        if pending is not None:
            if pending["intent"] != intent:
                raise PendingOperation("Retry the pending wallet operation before starting a new one.")
            return self.finish_pending(wallet)

        snapshot = self.network.status()
        state = snapshot["state"]
        identifier = wallet["id"]
        active = state["active"]
        if mode == "wallet":
            if identifier in state["accounts"]:
                return self.result(state, wallet, "Existing local wallet loaded.")
            if not wallet["key_sets"]:
                public, private = crypto.generate(tuple(active))
                wallet["key_sets"].append({"public": public, "private": private})
            original = wallet["key_sets"][0]
            public = {family: original["public"][family] for family in active}
            private = original["private"]
            identifier = ledger.account_id(public)
            wallet["id"] = identifier
            if identifier in state["accounts"]:
                testnet.write(self.wallet_path, wallet)
                return self.result(state, wallet, "Existing local wallet loaded.")
            body = client.action_body(state, "create", account=identifier, keys=public)
            tx = client.envelope(body, private, active)
        elif identifier not in state["accounts"]:
            raise ValueError("create a wallet before using this action")
        elif mode == "faucet" and wallet["faucet_claimed"]:
            return self.result(state, wallet, "Test assets already credited.")
        elif mode == "faucet" and wallet["faucet_tx"] is not None:
            # A wallet from an earlier version may have recorded a claim
            # before receiving its finalization receipt.
            tx = wallet["faucet_tx"]
            return self.submit_pending(wallet, intent, tx, 0)
        elif mode == "faucet":
            tx = client.transfer(state, self.network.keys("faucet"), "faucet", identifier, 100)
        else:
            record = state["accounts"][identifier]
            if mode == "transfer":
                private = self.keys_for(wallet, record["keys"], active)
                tx = client.transfer(state, private, identifier, intent["to"], intent["amount"])
            else:
                slot = "keys" if mode == "prepare-recovery" else "recovery"
                private = self.keys_for(wallet, record[slot], active)
                next_public, next_private = crypto.generate(tuple(active))
                wallet["key_sets"].append({"public": next_public, "private": next_private})
                kind = "set_recovery" if mode == "prepare-recovery" else "recover"
                body = client.action_body(state, kind, account=identifier, nonce=record["nonce"], keys=next_public)
                tx = client.envelope(body, private, active[:2], next_private, active)
        ledger.transition(state, tx)
        return self.submit_pending(wallet, intent, tx, snapshot["height"])

    def submit_pending(self, wallet, intent, transaction, start_height):
        # Keys and the exact envelope are committed together before broadcast.
        wallet["pending"] = {"intent": intent, "transaction": transaction, "start_height": start_height}
        testnet.write(self.wallet_path, wallet)
        return self.finish_pending(wallet)

    def finish_pending(self, wallet):
        pending = wallet["pending"]
        tx = pending["transaction"]
        mode = pending["intent"]["action"]
        try:
            receipt = self.network.submit(tx)
        except client.RPCError as exc:
            # An authenticated finalized state can supersede a transaction
            # before it ever locks. The leader returns existing receipts before
            # validating freshness, so an observed invalid response rules out
            # finalization of the exact envelope on that leader.
            if exc.status == 400 and self.is_superseded(pending):
                wallet["pending"] = None
                if mode == "faucet":
                    wallet["faucet_tx"] = None
                testnet.write(self.wallet_path, wallet)
                raise ValueError("The pending operation expired after the network advanced. Start it again.") from exc
            raise
        wallet["pending"] = None
        if mode == "faucet":
            wallet["faucet_claimed"] = True
            wallet["faucet_tx"] = None
        testnet.write(self.wallet_path, wallet)
        return self.result(receipt["state"], wallet, "Transaction finalized.", receipt["height"])

    def is_superseded(self, pending):
        snapshot = self.network.status()
        if snapshot["height"] <= pending["start_height"]:
            return False
        try:
            ledger.transition(snapshot["state"], pending["transaction"])
        except ledger.LedgerError:
            return True
        return False

    @staticmethod
    def keys_for(wallet, public, active):
        for entry in reversed(wallet["key_sets"]):
            if all(name in public and entry["public"].get(name) == public[name] for name in active):
                return entry["private"]
        raise ValueError("the required local credentials are unavailable")

    def result(self, state, wallet, message, height=None):
        return {"status": "ok", "message": message, "height": height, "wallet": self.wallet_status(state, wallet)}


def research_summary(path):
    entries = research.read_journal(path)["journal"]
    stages = {entry["stage"]: entry["result"] for entry in entries}
    proposal = stages.get("evolve")
    model = stages.get("verify")
    if proposal is not None:
        proposal = {**proposal, "sources": [
            {"title": source["title"], "url": source["url"]}
            for source in stages["anticipate"]["sources"] if source["id"] in proposal["source_ids"]
        ]}
    return {
        "stage": entries[-1]["stage"] if entries else None,
        "complete": len(entries) == len(research.STAGES),
        "proposal": proposal,
        "verification": {"checks": model["checks"], "quorum": model["quorum"]} if model is not None else None,
    }


def serve(network, port, evidence=Path(".genesis/survival.json"), research_path=Path(".genesis/research-state.json")):
    operator = Operator(network, evidence)

    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.connection.settimeout(3)

        def respond(self, status, body, content_type="application/json"):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy",
                             "default-src 'self'; object-src 'none'; frame-ancestors 'none'; form-action 'none'")
            self.end_headers()
            self.wfile.write(body)

        def json(self, status, body):
            self.respond(status, codec.canonical(body))

        def host_ok(self):
            return self.headers.get_all("Host") == [host]

        def do_GET(self):
            if not self.host_ok():
                return self.json(403, {"error": "invalid Host"})
            try:
                route = urlsplit(self.path).path
                asset = FILES.get(route)
                if asset is not None:
                    filename, content_type = asset
                    return self.respond(200, (WEB / filename).read_bytes(), content_type)
                if route == "/api/live":
                    return self.json(200, operator.live())
                if route == "/api/evidence" and evidence.is_file():
                    report = testnet.read(evidence)
                    for scenario in report["scenarios"]:
                        scenario.pop("public_evidence", None)
                    return self.json(200, report)
                if route == "/api/research" and research_path.is_file():
                    return self.json(200, research_summary(research_path))
                if route == "/api/blocks":
                    after = max(0, network.status()["height"] - 8)
                    blocks = client.request(network.peers[network.leader], f"/blocks?after={after}")
                    return self.json(200, {"blocks": blocks} if isinstance(blocks, list) else blocks)
                return self.json(404, {"error": "not found"})
            except (ValueError, OSError, KeyError, TypeError):
                return self.json(503, {"error": "local evidence or network unavailable"})

        def do_POST(self):
            if (not self.host_ok() or self.headers.get_all("Origin") != [origin]
                    or self.headers.get_all("Content-Type") != ["application/json"]):
                return self.json(403, {"error": "local same-origin JSON required"})
            if self.path != "/api/action":
                return self.json(404, {"error": "not found"})
            try:
                sizes = self.headers.get_all("Content-Length", [])
                if len(sizes) != 1 or "Transfer-Encoding" in self.headers:
                    raise ValueError("invalid request framing")
                length = sizes[0]
                if not length.isascii() or not length.isdecimal() or len(length) > len(str(MAX_REQUEST)):
                    raise ValueError("invalid request size")
                size = int(length)
                if not 1 <= size <= MAX_REQUEST:
                    raise ValueError("invalid request size")
                raw = self.rfile.read(size)
                if len(raw) != size:
                    raise ValueError("incomplete request body")
                return self.json(200, operator.action(codec.loads(raw)))
            except PendingOperation as exc:
                return self.json(409, {"error": str(exc), "error_fr": "Reprenez l’opération en attente avant d’en commencer une autre."})
            except client.RPCError as exc:
                return self.json(exc.status, {"error": str(exc)})
            except (ValueError, KeyError) as exc:
                return self.json(400, {"error": str(exc)})
            except (OSError, RuntimeError):
                return self.json(503, {"error": "local operation could not complete"})

        def log_message(self, *_):
            pass

    with HTTPServer(("127.0.0.1", port), Handler) as server:
        host = f"127.0.0.1:{server.server_port}"
        origin = f"http://{host}"
        print(f"GENESIS dashboard: {origin}", flush=True)
        server.serve_forever()

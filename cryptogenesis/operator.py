"""Opt-in, single-operator browser console for the valueless loopback network."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import secrets
import tempfile
from urllib.parse import urlsplit

from . import ledger, operations
from .codec import MAX_INT, canonical, loads
from .network import Coordinator, LocalNetwork
from .node import NodeError
from .wallet import load_wallet, new_keys, read_json, save_wallet, sign_message, write_json

WEB = Path(__file__).with_name("operator_web")
FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/dashboard.css": ("dashboard.css", "text/css; charset=utf-8"),
    "/evolution": ("evolution.html", "text/html; charset=utf-8"),
    "/evolution.css": ("evolution.css", "text/css; charset=utf-8"),
    "/evolution.js": ("evolution.js", "text/javascript; charset=utf-8"),
    "/dashboard.js": ("dashboard.js", "text/javascript; charset=utf-8"),
}
WALLET_ACTIONS = {"wallet", "faucet", "transfer", "prepare-recovery", "recover"}
MAX_REQUEST = 4096
FAUCET_AMOUNT = 100


class PendingOperation(ValueError):
    """A durable operation already exists and must be resumed first."""


def _hash(value):
    return sha256(canonical(value)).hexdigest()


class Operator:
    def __init__(self, directory, faucet=None, journal=None, regeneration_report=None):
        self.directory = Path(directory).resolve()
        self.path = self.directory / "operator"
        self.state_file = self.path / "state.json"
        self.study_file = self.path / "custody-study.json"
        self.demo_file = self.path / "survival.json"
        self.regeneration_report = regeneration_report
        self.faucet = faucet
        self.journal = Path(journal) if journal is not None else self.path / "research.jsonl"
        self.coordinator = Coordinator(self.directory)

    def wallet(self):
        if not self.state_file.exists():
            return {"account": None, "faucet_claimed": False, "pending": None}
        return read_json(self.state_file)

    def _summary(self, chain, wallet):
        account = wallet["account"]
        state = chain.state
        current = state["accounts"].get(account)
        if current is None:
            return None
        recovery = current.get("recovery")
        active_families = set(ALGORITHMS[name].family for name in recovery["keys"]) - set(state["retired_families"]) if recovery else set()
        return {"id": account, "balance": str(current["balance"]), "faucet_claimed": wallet["faucet_claimed"],
                "recovery_ready": bool(recovery and len(active_families) >= recovery["threshold"] and self._recovery_wallet(recovery).is_file())}

    def _receipt(self, chain, wallet, height=None):
        return {"status": "ok", "height": height, "wallet": self._summary(chain, wallet)}

    def live(self):
        chain, blocks = self.coordinator.snapshot()
        state = chain.state
        wallet = self.wallet()
        pending = wallet["pending"]
        accounts = {name: {"balance": str(item["balance"]), "nonce": str(item["nonce"])} for name, item in state["accounts"].items()}
        tips = {0: chain.chain_id, **{item["body"]["height"]: ledger.block_id(item["body"]) for item in blocks}}

        def peer(entry):
            name, endpoint = entry
            try:
                status = self.coordinator._status(name, endpoint)
                height = status["height"]
                if status["chain_id"] != chain.chain_id or status["tip"] != tips.get(height):
                    return {"id": name, "online": False, "health": "unverified"}
                data = {"id": name, "online": True, "height": height, "head": status["tip"], "health": "online"}
                if height == chain.height:
                    if not self.coordinator._matches(status, chain):
                        return {"id": name, "online": False, "health": "unverified"}
                    data.update(epoch=state["epoch"], accounts=accounts, active=list(chain.active_algorithms))
                return data
            except (ValueError, OSError, TypeError, KeyError):
                return {"id": name, "online": False, "health": "offline"}

        with ThreadPoolExecutor(max_workers=4) as pool:
            nodes = list(pool.map(peer, self.coordinator.endpoints().items()))
        return {"nodes": nodes, "network": chain.genesis["name"], "chain_id": chain.chain_id, "leader": None,
                "quorum": chain.quorum, "wallet": self._summary(chain, wallet),
                "faucet_available": self.faucet in accounts and state["accounts"][self.faucet]["balance"] >= FAUCET_AMOUNT,
                "pending_action": {"action": pending["intent"]["action"]} if pending else None}

    def blocks(self):
        _, blocks = self.coordinator.snapshot()
        return {"blocks": [{**block, "hash": ledger.block_id(block["body"])} for block in blocks[-8:]]}

    def action(self, payload):
        if type(payload) is not dict or type(payload.get("action")) is not str:
            raise ValueError("invalid action")
        mode = payload["action"]
        if mode == "catastrophe":
            from .operator_studies import survival_report
            with tempfile.TemporaryDirectory(prefix="cryptogenesis-scenarios-") as work:
                report = survival_report(Path(work))
            write_json(self.demo_file, report, replace=True)
            return {"status": "ok" if report["verification"]["modeled_family_retirement"] else "failed"}
        if mode == "research":
            from .operator_studies import custody_study
            report = custody_study(self.journal)
            write_json(self.study_file, report, replace=True)
            return {"status": "ok"}

        wallet = self.wallet()
        if mode == "retry-pending":
            if wallet["pending"] is None:
                raise ValueError("no operation is pending")
            return self._finish(wallet)
        if mode not in WALLET_ACTIONS:
            raise ValueError("unknown action")
        intent = {"action": mode}
        if mode == "transfer":
            to, amount = payload.get("to"), payload.get("amount")
            if type(amount) is str and amount.isascii() and amount.isdecimal() and len(amount) <= 19:
                amount = int(amount)
            if type(to) is not str or type(amount) is not int or not 1 <= amount <= MAX_INT:
                raise ValueError("a transfer requires a recipient and a positive integer amount")
            intent.update(to=to, amount=amount)
        if wallet["pending"] is not None:
            if wallet["pending"]["intent"] != intent:
                raise PendingOperation("Retry the pending operation before starting another.")
            return self._finish(wallet)

        chain, _ = self.coordinator.snapshot()
        actor = wallet["account"]
        state = chain.state
        record = state["accounts"].get(actor)
        if mode == "wallet":
            if record is not None:
                return self._receipt(chain, wallet)
            tx = self._register(chain, wallet)
        elif record is None:
            raise ValueError("create a wallet before using this action")
        elif mode == "faucet":
            if wallet["faucet_claimed"]:
                return self._receipt(chain, wallet)
            if self.faucet not in state["accounts"] or self.faucet == actor:
                raise ValueError("a distinct local faucet account must be configured by the operator")
            tx = self._transfer(chain, self.faucet, actor, FAUCET_AMOUNT)
        elif mode == "transfer":
            if intent["to"] == actor:
                raise ValueError("select a different recipient")
            tx = self._transfer(chain, actor, intent["to"], intent["amount"])
        else:
            tx = self._recovery(chain, actor, record, mode)
        chain.prepare_block([tx])
        pending_hash = _hash(tx)
        tx_path = self._pending_path(pending_hash)
        write_json(tx_path, tx, replace=True)
        wallet["pending"] = {"intent": intent, "transaction": pending_hash}
        write_json(self.state_file, wallet, replace=True)
        return self._finish(wallet)

    def _register(self, chain, wallet):
        active = chain.active_algorithms
        actor = wallet["account"]
        if actor is None:
            actor = f"wallet-{secrets.token_hex(16)}"
            keys = new_keys(chain.crypto, active)
            save_wallet(operations._wallet_path(self.directory, actor), keys)
            wallet["account"] = actor
        else:
            keys = load_wallet(operations._wallet_path(self.directory, actor), chain.crypto)
        keys = {name: key for name, key in keys.items() if name in active}
        policy = ledger.make_policy(keys.values())
        body = chain.transaction("register", actor, {"policy": policy})
        return ledger.envelope(body, sign_message(chain.crypto, keys, ledger.tx_message(body)))

    def _transfer(self, chain, sender, recipient, amount):
        policy = chain.state["accounts"][sender]["policy"]
        keys = operations._keys_for_policy(self.directory, sender, policy, chain.crypto)
        body = chain.transaction("transfer", sender, {"to": recipient, "amount": amount})
        return ledger.envelope(body, sign_message(chain.crypto, keys, ledger.tx_message(body),
                               retired=chain.state["retired_families"], policy=policy))

    def _recovery_wallet(self, policy):
        return self.path / "recovery" / (_hash(policy) + ".wallet.json")

    def _recovery(self, chain, actor, record, mode):
        active = chain.active_algorithms
        spending = record["policy"]
        if mode == "prepare-recovery":
            policy = spending
            signers = operations._keys_for_policy(self.directory, actor, policy, chain.crypto)
            replacement = new_keys(chain.crypto, active)
            proposed = ledger.make_policy(replacement.values(), version=spending["version"], threshold=spending["threshold"])
            save_wallet(self._recovery_wallet(proposed), replacement)
            kind = "set_recovery"
        else:
            policy = record.get("recovery")
            if policy is None:
                raise ValueError("prepare a recovery policy before restoring wallet access")
            signers = load_wallet(self._recovery_wallet(policy), chain.crypto)
            version = spending["version"] + 1
            destination = operations._wallet_path(self.directory, actor, version)
            if destination.exists():
                replacement = load_wallet(destination, chain.crypto)
                if set(replacement) != set(active):
                    raise ValueError("retained replacement wallet does not match active families")
            else:
                replacement = new_keys(chain.crypto, active)
                save_wallet(destination, replacement)
            proposed = ledger.make_policy(replacement.values(), version=version, threshold=spending["threshold"])
            kind = "recover"
        body = chain.transaction(kind, actor, {"policy": proposed})
        signatures = sign_message(chain.crypto, signers, ledger.tx_message(body),
                                  retired=chain.state["retired_families"], policy=policy)
        proof = sign_message(chain.crypto, replacement, ledger.proof_message(body))
        return ledger.envelope(body, signatures, proof)

    def _pending_path(self, transaction):
        if (type(transaction) is not str or len(transaction) != 64
                or any(char not in "0123456789abcdef" for char in transaction)):
            raise ValueError("invalid pending operation digest")
        return self.path / "pending" / (transaction + ".json")

    def _finish(self, wallet):
        pending = wallet["pending"]
        path = self._pending_path(pending["transaction"])
        tx = read_json(path)
        if _hash(tx) != pending["transaction"]:
            raise ValueError("retained pending operation does not match its digest")
        result = self.coordinator.resume(path)
        if not result["committed_nodes"]:
            raise NodeError("certificate retained; retry delivery when a validator is reachable")
        chain, _ = self.coordinator.snapshot()
        if pending["intent"]["action"] == "faucet":
            wallet["faucet_claimed"] = True
        wallet["pending"] = None
        write_json(self.state_file, wallet, replace=True)
        return self._receipt(chain, wallet, result["height"])

    def research(self):
        from .operator_studies import research_view
        study = read_json(self.study_file) if self.study_file.exists() else None
        return research_view(self.journal, study)


def server_for(operator, port, *, evolution=None):
    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.connection.settimeout(3)

        def respond(self, status, body, content_type="application/json; charset=utf-8"):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'self'; object-src 'none'; frame-ancestors 'none'; form-action 'none'")
            try:
                self.end_headers()
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                # A departing browser may cancel a status refresh after it has been computed.
                self.close_connection = True

        def json(self, status, value):
            self.respond(status, json.dumps(value, ensure_ascii=False, allow_nan=False).encode("utf-8"))

        def host(self):
            return f"127.0.0.1:{self.server.server_port}"

        def evolution_authorized(self):
            values = self.headers.get_all("Authorization", [])
            return (evolution is not None and len(values) == 1 and values[0].isascii()
                    and secrets.compare_digest(values[0], "Bearer " + evolution.token))

        def do_GET(self):
            if self.headers.get_all("Host") != [self.host()]:
                return self.json(403, {"error": "invalid local Host"})
            try:
                route = urlsplit(self.path).path
                asset = FILES.get(route)
                if asset is not None:
                    name, content_type = asset
                    return self.respond(200, (WEB / name).read_bytes(), content_type)
                if route == "/api/evolution":
                    if evolution is None:
                        return self.json(404, {"error": "observation source not configured"})
                    if not self.evolution_authorized():
                        return self.json(403, {"error": "use the private launch link"})
                    return self.json(200, evolution.view())
                if operator is None:
                    return self.json(404, {"error": "network controls not configured"})
                if route == "/api/live":
                    return self.json(200, operator.live())
                if route == "/api/evidence" and operator.demo_file.exists():
                    from .operator_studies import survival_view
                    return self.json(200, survival_view(read_json(operator.demo_file)))
                if (route == "/api/regeneration" and operator.regeneration_report is not None
                        and operator.regeneration_report.is_file()):
                    report = read_json(operator.regeneration_report)
                    if report.get("post_quantum_replacement_qualified") is not False:
                        raise ValueError("unexpected regeneration report")
                    return self.json(200, {"scenarios": [
                        {key: item[key] for key in ("sequence", "status", "height", "checks")}
                        for item in report["scenarios"]
                    ]})
                if route == "/api/blocks":
                    return self.json(200, operator.blocks())
                if route == "/api/research" and (operator.journal.exists() or operator.study_file.exists()):
                    return self.json(200, operator.research())
            except (ValueError, OSError, KeyError, TypeError):
                return self.json(503, {"error": "local evidence or network unavailable"})
            return self.json(404, {"error": "not found"})

        def do_POST(self):
            if (self.headers.get_all("Host") != [self.host()]
                    or self.headers.get_all("Origin") != [f"http://{self.host()}"]
                    or self.headers.get_all("Content-Type") != ["application/json"]):
                return self.json(403, {"error": "local same-origin JSON required"})
            if self.path == "/api/evolution":
                if not self.evolution_authorized():
                    return self.json(403, {"error": "private observation session required"})
            elif self.path != "/api/action" or operator is None:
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
                action = evolution.action if self.path == "/api/evolution" else operator.action
                return self.json(200, action(loads(raw)))
            except PendingOperation as error:
                return self.json(409, {"error": str(error), "error_fr": "Reprenez l’opération en attente avant d’en commencer une autre."})
            except NodeError:
                return self.json(503, {"error": "The network could not finish the operation. Recheck validator availability and retry any pending action."})
            except (ValueError, KeyError, TypeError) as error:
                return self.json(400, {"error": str(error)})
            except OSError:
                return self.json(503, {"error": "local operation could not complete"})

        def log_message(self, *_):
            pass

    return HTTPServer(("127.0.0.1", port), Handler)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, help="existing valueless operator network directory")
    parser.add_argument("--evolution-upstream-state", type=Path, help="directory of content-addressed public observations")
    parser.add_argument("--evolution-upstream-receipt", help="independently selected upstream SHA-256 receipt")
    parser.add_argument("--evolution-source", type=Path, help="Git checkout for the local command center")
    parser.add_argument("--evolution-state", type=Path, help="private local observation directory")
    parser.add_argument("--evolution-history", type=Path, help="native genesis and seals to replay")
    parser.add_argument("--evolution-pins", type=Path, help="independently supplied chain, height, tip and state root")
    parser.add_argument("--evolution-frontier", type=Path, help="directory containing the four frontier campaign records")
    parser.add_argument("--evolution-release-sha256", help="independently selected candidate release digest")
    parser.add_argument("--evolution-review-sha256", help="independently selected research review digest")
    parser.add_argument("--measure-revision", help="record an exact committed revision before observing HEAD")
    parser.add_argument("--start-network", action="store_true")
    parser.add_argument("--port", type=int, default=8788)
    parser.add_argument("--faucet-account", help="explicitly allow the named valueless local account to fund operator wallets")
    parser.add_argument("--journal", type=Path, help="local advisory research journal, default operator/research.jsonl")
    parser.add_argument("--regeneration-report", type=Path, help="local recorded valueless regeneration summary")
    args = parser.parse_args(argv)
    try:
        evolution = None
        if bool(args.evolution_source) != bool(args.evolution_state) or bool(args.evolution_history) != bool(args.evolution_pins):
            parser.error("use a source and private state directory, and pair history with independently supplied pins")
        if args.evolution_source:
            from functools import partial
            from .evolution_console import EvolutionConsole, certified_network, frontier_campaign

            reader = partial(certified_network, args.evolution_history, args.evolution_pins) if args.evolution_history else None
            campaign = None
            if any((args.evolution_frontier, args.evolution_release_sha256, args.evolution_review_sha256)):
                if not all((args.evolution_frontier, args.evolution_release_sha256, args.evolution_review_sha256)):
                    parser.error("supply the frontier campaign with both exact release and review digests")
                campaign = partial(frontier_campaign, args.evolution_frontier, args.evolution_release_sha256,
                                   args.evolution_review_sha256)
            upstream = None
            if args.evolution_upstream_state or args.evolution_upstream_receipt:
                if not (args.evolution_upstream_state and args.evolution_upstream_receipt):
                    parser.error("select both the upstream source store and its exact receipt")
                from qualification.upstream_discovery import console_record
                upstream = partial(console_record,args.evolution_upstream_state,args.evolution_upstream_receipt)
            evolution = EvolutionConsole(args.evolution_source, args.evolution_state, registry=reader, campaign=campaign, upstream=upstream)
            if args.measure_revision:
                evolution.capture(args.measure_revision)
            evolution.capture()
        elif any((args.evolution_upstream_state, args.evolution_upstream_receipt, args.measure_revision, args.evolution_history, args.evolution_frontier, args.evolution_release_sha256, args.evolution_review_sha256)):
            parser.error("research measurement requires a configured evolution source")
        if args.directory is None and (evolution is None or args.start_network or args.faucet_account):
            parser.error("supply a network directory or open the read-only command center")
        operator = Operator(args.directory, args.faucet_account, args.journal, args.regeneration_report) if args.directory else None
        network = LocalNetwork(args.directory) if args.start_network else nullcontext()
        with network, server_for(operator, args.port, evolution=evolution) as server:
            if operator:
                print(f"GENESIS local operator: http://127.0.0.1:{server.server_port}", flush=True)
            if evolution:
                print(f"http://127.0.0.1:{server.server_port}/evolution#{evolution.token}", flush=True)
            server.serve_forever()
    except KeyboardInterrupt:
        return 0
    except (ValueError, OSError) as error:
        parser.exit(1, f"CRYPTOGENESIS operator: {error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

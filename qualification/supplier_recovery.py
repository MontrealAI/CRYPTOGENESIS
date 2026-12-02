"""Qualify the native service order against a lost mTLS reply after a durable provider effect."""

from argparse import ArgumentParser
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
import sqlite3
import ssl
from subprocess import run
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.error import HTTPError

from cryptogenesis import ledger, wallet
from cryptogenesis.codec import canonical, digest, loads
from qualification.native_history import NativeHistory, seal_reader
from qualification.omega_commerce_gate import committee
from sovereign_compute import agent, native_sdk, omega_campaign, proof_bundle, service_order, supplier_cli
from sovereign_compute.batch_campaign import material
from sovereign_compute.economic_campaign import PLAN


OWNER, WORKER, REVIEWER = "sponsor-0", "worker-0", "reviewer-0"
SERVICE, JOB, PRICE = "reconcile", "supplier-recovery", 13


def source_payments(source):
    frozen = wallet.read_json(PLAN)["jobs"]
    chain = proof_bundle.load_history(source, frozen["pins"])
    rows = []
    for section, name in frozen["selection"]:
        job = chain.state["compute"][section][name]
        if (job["status"], job["escrow"], job["amount"]) != ("settled", 0, 15):
            raise ValueError("reference payment has not settled")
        rows.append({"id": name, "units": job["amount"]})
    return {"source_root": frozen["pins"]["root"], "entries": rows}


def tls_material(root):
    def openssl(*args):
        run(["openssl", *args], cwd=root, capture_output=True, check=True, timeout=15)

    openssl("req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:P-256", "-noenc",
            "-subj", "/CN=Disposable-qualification-CA", "-keyout", "ca.key", "-out", "ca.pem",
            "-days", "1", "-addext", "basicConstraints=critical,CA:TRUE")
    for ident in ("provider", "supplier", "owner"):
        openssl("req", "-new", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:P-256", "-noenc",
                "-subj", f"/CN={ident}", "-keyout", ident + ".key", "-out", ident + ".csr")
        ext = root / "leaf.ext"
        ext.write_text("basicConstraints=critical,CA:FALSE\nextendedKeyUsage=clientAuth,serverAuth\nsubjectAltName=IP:127.0.0.1\n")
        openssl("x509", "-req", "-in", ident + ".csr", "-CA", "ca.pem", "-CAkey", "ca.key",
                "-CAcreateserial", "-days", "1", "-extfile", "leaf.ext", "-out", ident + ".pem")


@contextmanager
def server(root, role, handler):
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(root / f"{role}.pem", root / f"{role}.key")
    ctx.load_verify_locations(root / "ca.pem")
    ctx.verify_mode = ssl.CERT_REQUIRED
    with HTTPServer(("127.0.0.1", 0), handler) as endpoint:
        endpoint.socket = ctx.wrap_socket(endpoint.socket, server_side=True)
        thread = Thread(target=endpoint.serve_forever)
        thread.start()
        try:
            yield f"https://127.0.0.1:{endpoint.server_port}"
        finally:
            endpoint.shutdown()
            thread.join()


def provider(database, log):
    class Provider(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_POST(self):
            count = int(self.headers.get("Content-Length", "0"))
            if self.path != "/reconcile" or not 0 < count <= service_order.LIMIT:
                return self.send_error(400)
            request = loads(self.rfile.read(count))
            identity = request["order"]
            commitment = digest("sovereign-supplier-provider-request-v1", request)
            if (request["schema"] != supplier_cli.SCHEMA or request["service"] != SERVICE
                    or self.headers.get("Idempotency-Key") != identity.split(":")[0]):
                return self.send_error(400)
            with sqlite3.connect(database) as db:
                db.execute("CREATE TABLE IF NOT EXISTS effects (id TEXT PRIMARY KEY, commitment TEXT, result BLOB)")
                db.execute("BEGIN IMMEDIATE")
                row = db.execute("SELECT commitment,result FROM effects WHERE id=?", (identity,)).fetchone()
                log.append(commitment)
                if row:
                    if row[0] != commitment:
                        return self.send_error(409)
                    result = loads(row[1])
                else:
                    entries = request["input"]["entries"]
                    result = {"count": len(entries), "total": sum(row["units"] for row in entries)}
                    db.execute("INSERT INTO effects VALUES(?,?,?)", (identity, commitment, canonical(result)))
            if row is None:
                # Durable effect succeeded, but the caller never receives that acknowledgement.
                self.close_connection = True
                return
            body = canonical({"schema": supplier_cli.SCHEMA, "order": identity, "request": commitment, "result": result})
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
    return Provider


def qualify(destination, source):
    inputs = source_payments(source)
    (destination / "seals").mkdir(parents=True)
    crypto, seats, keys, genesis = material()
    omega_campaign.policies(genesis)
    wallet.write_json(destination / "genesis.json", genesis)
    spec = digest("supplier-recovery-acceptance", ["count and total of exactly the frozen settled Jobs", inputs["source_root"]])

    def sign(who, data):
        return wallet.sign_message(crypto, keys[who], data)

    with TemporaryDirectory() as temporary, committee(crypto, seats, keys, genesis, True) as (chain, include):
        root = Path(temporary)
        tls_material(root)

        def commit(proposal):
            who = proposal["actor"]
            body = chain().transaction("compute", who, proposal["payload"], valid_for=1)
            packet = ledger.envelope(body, sign(who, ledger.tx_message(body)))
            seal = include(packet)
            wallet.write_json(destination / "seals" / f"{chain().height:08d}.json", seal)
            return packet

        def send(who, action, data):
            return commit(native_sdk.proposal(chain(), who, action, data))

        send(OWNER, "job_commission", {"job": JOB, "worker": WORKER, "reviewer": REVIEWER, "arbiter": "arbiter",
                                       "spec": spec, "amount": PRICE, "expires": 20})
        offer = {"schema": service_order.OFFER, "job": JOB, "chain": chain().chain_id, "buyer": OWNER,
                 "provider": WORKER, "service": SERVICE, "expires": 19, "spec": spec, "amount": PRICE,
                 "input_commitment": digest("sovereign-service-input-v1", inputs)}
        step = {"id": "purchase", "after": [], "kind": "service", "parameters": {"input": inputs, "quote": {
                "offer": offer, "signatures": sign(WORKER, service_order.message("offer-v1", offer))}}}
        statement = agent.prepare(chain(), {"owner": OWNER, "principal": WORKER, "expires": 17, "objective": spec,
                    "funds": PRICE, "fees": genesis["native_compute"]["base_fee"], "steps": [
                    step, {"id": "submit", "kind": "submit-delivery", "after": ["purchase"],
                           "parameters": {"service": "purchase"}}]})["statement"]
        auth = sign(OWNER, agent.message(statement))
        consent = sign(OWNER, service_order.message("consent-v1", service_order.consent(statement, step)))
        wallet.write_json(destination / "authorization.json", {"statement": statement, "signatures": auth, "consent": consent})
        ctx = ssl.create_default_context(cafile=root / "ca.pem")
        ctx.load_cert_chain(root / "owner.pem", root / "owner.key")
        log = []
        database = root / "provider.sqlite"
        with server(root, "provider", provider(database, log)) as backend:
            action = supplier_cli.adapters({SERVICE: {"url": backend + "/reconcile", "ca": root / "ca.pem",
                                            "certificate": root / "supplier.pem", "key": root / "supplier.key"}})
            handler = supplier_cli.handler(chain, WORKER, root / "supplier", action, lambda body: sign(WORKER, body))
            with server(root, "supplier", handler) as endpoint:
                transport = service_order.transport({WORKER: endpoint + "/orders"}, context=ctx)
                with agent.Journal(root / "owner", chain().chain_id) as journal:
                    mission = journal.enroll(chain(), statement, auth, service_approvals={"purchase": consent})
                    order = journal.next(chain(), mission)["order"]
                    try:
                        journal.advance(chain(), mission, supplier=transport)
                    except HTTPError as error:
                        if error.code != 409:
                            raise
                    else:
                        raise ValueError("the first delivery unexpectedly received an acknowledgement")
                with agent.Journal(root / "owner", chain().chain_id) as journal:
                    if journal.next(chain(), mission)["order"] != order:
                        raise ValueError("the interrupted agent prepared a different order")
                    result = journal.advance(chain(), mission, supplier=transport)
                    delivery = journal.delivery(chain(), mission, "purchase")
                    if result["status"] != "pending":
                        raise ValueError("the agent failed to prepare the worker handoff")
                    wallet.write_json(destination / "order.json", order)
                    wallet.write_json(destination / "delivery.json", delivery)
                    packet = commit(result["handoff"]["proposal"])
                    journal.confirm(chain(), mission, "submit", packet)
                    if journal.next(chain(), mission)["status"] != "complete":
                        raise ValueError("the recovered mission failed to confirm")
        with sqlite3.connect(database) as db:
            effects = db.execute("SELECT COUNT(*) FROM effects").fetchone()[0]
        if len(log) != 2 or log[0] != log[1] or effects != 1:
            raise ValueError("provider retry did not deduplicate the recovered order")
        if delivery["receipt"]["result"] != {"count": 4, "total": 60}:
            raise ValueError("receipt differs from the frozen signed source settlements")
        verdict = digest("supplier-recovery-review", [delivery["evidence"], inputs["source_root"], 4, 60])
        reviewed = {"job": JOB, "spec": spec, "evidence": delivery["evidence"], "verdict": verdict}
        send(REVIEWER, "job_review", {**reviewed, "approve": True})
        send(OWNER, "job_accept", reviewed)
        before = chain().state["accounts"][WORKER]["balance"]
        send(OWNER, "job_settle", {"job": JOB})
        if chain().state["accounts"][WORKER]["balance"] - before != PRICE:
            raise ValueError("settlement did not release the agreed amount")
        try:
            native_sdk.simulate(chain(), chain().transaction("compute", OWNER,
                                {"action": "job_settle", "input": {"job": JOB}}, valid_for=1))
        except ValueError:
            pass
        else:
            raise ValueError("duplicate settlement passed native validation")
        pins = {"chain_id": chain().chain_id, "height": chain().height, "tip": chain().tip, "root": chain().state_commitment()}
        wallet.write_json(destination / "pins.json", pins)
        wallet.write_json(destination / "transport.json", {"requests": log, "durable_effect_count": effects,
                          "scope": "local mTLS provider and supplier, lost reply, agent journal reopened, four local validators"})
    return replay(destination, source)


def replay(destination, source):
    inputs = source_payments(source)
    pins = wallet.read_json(destination / "pins.json")
    chain = proof_bundle.load_history(destination, pins)
    authorization = wallet.read_json(destination / "authorization.json")
    order = wallet.read_json(destination / "order.json")
    delivery = wallet.read_json(destination / "delivery.json")
    first = NativeHistory(chain.genesis, chain.chain_id, seal_reader(destination / "seals"))
    first_head, _ = first.advance(1, ledger.block_id(first.read_seal(1)["native_block"]["body"]))
    with TemporaryDirectory() as tmp, agent.Journal(Path(tmp) / "verify", chain.chain_id) as journal:
        mission = journal.enroll(first_head, authorization["statement"], authorization["signatures"],
                                 service_approvals={"purchase": authorization["consent"]})
        if journal.next(first_head, mission)["order"] != order:
            raise ValueError("order differs from verified procurement authority")
    offer, values = service_order.validate_order(first_head, order, WORKER)
    expected = service_order.verify_delivery(first_head, order["id"], offer, delivery["receipt"])
    job = chain.state["compute"]["jobs"][JOB]
    verdict = digest("supplier-recovery-review", [expected, inputs["source_root"], 4, 60])
    if (values != inputs or delivery["receipt"]["result"] != {"count": 4, "total": 60}
            or (delivery["job"], delivery["evidence"]) != (JOB, expected)
            or (job["sponsor"], job["worker"], job["reviewer"], job["spec"]) != (OWNER, WORKER, REVIEWER, offer["spec"])
            or (job["status"], job["evidence"], job["verdict"], job["amount"], job["escrow"]) !=
               ("settled", expected, verdict, PRICE, 0)):
        raise ValueError("signed procurement and final native settlement disagree")
    local_log = wallet.read_json(destination / "transport.json")
    provider_request = {"schema": supplier_cli.SCHEMA, "order": order["id"], "service": SERVICE, "input": inputs}
    commitment = digest("sovereign-supplier-provider-request-v1", provider_request)
    if local_log["requests"] != [commitment, commitment] or local_log["durable_effect_count"] != 1:
        raise ValueError("local transport record differs from the two exact attempts and single provider effect")
    return {"height": chain.height, "root": pins["root"], "job": JOB, "settled_test_units": PRICE,
            "escrow": 0, "source_jobs": 4, "source_test_units": 60, "real_base_units": 0}


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("qualify", "replay"))
    parser.add_argument("directory", type=Path)
    parser.add_argument("--jobs", required=True, type=Path, help="prior signed Jobs dossier pinned by Economic Genesis")
    args = parser.parse_args()
    print(canonical((qualify if args.action == "qualify" else replay)(args.directory, args.jobs)).decode())

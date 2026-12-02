"""Order third-party work against a funded native Job and verify its portable receipt."""

import sqlite3
from urllib.parse import urlsplit
from urllib.request import HTTPSHandler, HTTPRedirectHandler, ProxyHandler, Request, build_opener

from cryptogenesis.codec import canonical, digest, loads
from cryptogenesis.ledger import LedgerError, _identifier, _integer, _object
from cryptogenesis.wallet_storage import private_directory

from . import native

CONSENT = "sovereign.service-consent.v1"
OFFER = "sovereign.service-offer.v1"
ORDER = "sovereign.service-order.v1"
DELIVERY = "sovereign.service-delivery.v1"
LIMIT = 64 * 1024


def message(domain, body):
    return b"SOVEREIGN/external-service/" + domain.encode("ascii") + b"\x00" + canonical(body)


def _authorize(ledger, account, signatures, data):
    state = ledger.state
    policy = state["accounts"].get(account)
    if policy is None:
        raise LedgerError("service principal is absent from verified history")
    ledger._authorize(policy["policy"], signatures, data, state["retired_families"], exclude_retired=True)


def validate_offer(ledger, package, buyer):
    _object(package, {"offer", "signatures"}, "signed purchasing offer")
    offer = _object(package["offer"], {"schema", "chain", "buyer", "provider", "job", "service",
                                    "spec", "amount", "expires", "input_commitment"}, "purchasing offer")
    if (offer["schema"] != OFFER or offer["chain"] != ledger.chain_id or offer["buyer"] != buyer
            or offer["provider"] == buyer or ("financial_authority" in ledger.genesis
            and ledger.genesis.get("native_compute", {}).get("profile") != native.COMMERCE_PROFILE)):
        raise LedgerError("service offer differs from its enrolled application network or buyer")
    for field in ("buyer", "provider", "job", "service"):
        _identifier(offer[field], "service " + field)
    _integer(offer["expires"], 1, label="service offer expiry")
    _integer(offer["amount"], 1, label="exact native Job order amount")
    native.commitment(offer["spec"])
    native.commitment(offer["input_commitment"])
    _authorize(ledger, offer["provider"], package["signatures"], message("offer-v1", offer))
    return offer


def inspect_step(ledger, buyer, package):
    _object(package, {"quote", "input"}, "service plan step")
    offer = validate_offer(ledger, package["quote"], buyer)
    if digest("sovereign-service-input-v1", package["input"]) != offer["input_commitment"]:
        raise LedgerError("service input differs from the signed supplier offer")
    if len(canonical(package["input"])) > LIMIT // 4:
        raise LedgerError("service input exceeds the supported envelope")
    return offer


def consent(mandate, step):
    return {"schema": CONSENT, "chain": mandate["chain"],
            "workflow": digest("sovereign-agent-workflow-v1", mandate),
            "step": step["id"], "owner": mandate["owner"], "version": mandate["policy_version"],
            "expires": mandate["expires"],
            "terms": digest("sovereign-service-quoted-input-v1", step["parameters"])}


def authorize_consent(ledger, consent_body, signatures):
    owner = _identifier(consent_body["owner"], "service consent owner")
    if (ledger.state["accounts"].get(owner, {}).get("policy", {}).get("version") != consent_body["version"]
            or consent_body["chain"] != ledger.chain_id):
        raise LedgerError("service consent differs from the current owner policy")
    _authorize(ledger, owner, signatures, message("consent-v1", consent_body))


def order(ledger, mandate, signatures, step):
    parameters = step["parameters"]
    offer = inspect_step(ledger, mandate["owner"], parameters)
    value = {"schema": ORDER, "id": digest("sovereign-service-order-v1", [offer["chain"], offer["job"]]),
             "approval": consent(mandate, step), "owner_signatures": signatures, **parameters}
    validate_order(ledger, value, offer["provider"])
    return value


def validate_order(ledger, value, provider):
    _object(value, {"schema", "id", "approval", "owner_signatures", "quote", "input"}, "procurement order")
    approval = _object(value["approval"], {"schema", "chain", "workflow", "step", "owner", "version",
                                           "expires", "terms"}, "supplier-only consent")
    native.commitment(approval["workflow"])
    _identifier(approval["step"], "supplier step")
    _integer(approval["version"], 1, label="owner policy")
    _integer(approval["expires"], 1, label="supplier consent expiry")
    parameters = {key: value[key] for key in ("quote", "input")}
    offer = inspect_step(ledger, approval["owner"], parameters)
    if (value["schema"] != ORDER or approval["schema"] != CONSENT or offer["provider"] != provider
            or approval["terms"] != digest("sovereign-service-quoted-input-v1", parameters)
            or value["id"] != digest("sovereign-service-order-v1", [offer["chain"], offer["job"]])
            or len(canonical(value)) > LIMIT):
        raise LedgerError("order differs from its exact supplier consent")
    authorize_consent(ledger, approval, value["owner_signatures"])
    job = ledger.state["compute"]["jobs"].get(offer["job"])
    if (not job or job["status"] != "open" or job.get("milestone") or "meter" in job
            or job["sponsor"] != offer["buyer"] or job["worker"] != offer["provider"]
            or job["spec"] != offer["spec"] or (job["amount"], job["escrow"]) != (offer["amount"], offer["amount"])
            or ledger.height >= min(offer["expires"], job["expires"], approval["expires"])):
        raise LedgerError("service requires unexpired exact funded escrow at a certified head")
    return offer, value["input"]


def verify_delivery(ledger, order_id, offer, value):
    _object(value, {"statement", "signatures", "result"}, "service delivery")
    statement = _object(value["statement"], {"schema", "order", "offer", "chain", "provider", "artifact"}, "signed delivery")
    expected = {"schema": DELIVERY, "order": order_id, "offer": digest("sovereign-service-offer-v1", offer),
                "chain": ledger.chain_id, "provider": offer["provider"],
                "artifact": digest("sovereign-service-output-v1", value["result"])}
    if statement != expected or len(canonical(value)) > LIMIT:
        raise LedgerError("delivery has different evidence, order or provider")
    _authorize(ledger, offer["provider"], value["signatures"], message("delivery-v1", statement))
    return digest("sovereign-service-delivery-v1", value)


class Supplier:
    """Persist one response per funded Job. A recipe must be pure or externally idempotent."""

    def __init__(self, directory):
        root = private_directory(directory, "supplier storage must be private")
        path = root / "service.sqlite3"
        if path.is_symlink():
            raise LedgerError("supplier journal must be a regular local database")
        self.db = sqlite3.connect(path)
        with self.db:
            self.db.execute("PRAGMA synchronous=FULL")
            self.db.execute("CREATE TABLE IF NOT EXISTS orders (id TEXT PRIMARY KEY, offer TEXT, receipt BLOB)")

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.db.close()

    def fulfill(self, ledger, request, provider, operate, sign, *, ordered_effect=False):
        offer, inputs = validate_order(ledger, request, provider)
        identity = request["id"]
        offer_id = digest("sovereign-service-offer-v1", offer)
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            found = self.db.execute("SELECT offer,receipt FROM orders WHERE id=?", (identity,)).fetchone()
            if found:
                if found[0] != offer_id:
                    raise LedgerError("another offer already occupied this funded order")
                return loads(found[1])
            result = operate(identity, offer["service"], inputs) if ordered_effect else operate(offer["service"], inputs)
            statement = {"schema": DELIVERY, "order": identity, "offer": offer_id,
                         "chain": ledger.chain_id, "provider": provider, "artifact": digest("sovereign-service-output-v1", result)}
            receipt = {"statement": statement, "result": result, "signatures": sign(message("delivery-v1", statement))}
            verify_delivery(ledger, identity, offer, receipt)
            self.db.execute("INSERT INTO orders VALUES(?,?,?)", (identity, offer_id, canonical(receipt)))
        return receipt


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *_args, **_kwargs):
        raise LedgerError("supplier endpoint attempted to redirect a signed order")


def _endpoint(route):
    if type(route) is not str:
        raise LedgerError("supplier needs an exact HTTPS endpoint")
    url = urlsplit(route)
    if (url.scheme != "https" or not url.hostname or url.username is not None or url.password is not None
            or url.fragment or url.query or not url.path or any(ord(c) <= 32 for c in route)):
        raise LedgerError("supplier needs an exact HTTPS endpoint")
    return route


def https_post(route, document, identity, *, context=None):
    body = canonical(document)
    if len(body) > LIMIT:
        raise LedgerError("signed order exceeds the supplier envelope")
    client = build_opener(ProxyHandler({}), _NoRedirect(), HTTPSHandler(context=context))
    outgoing = Request(_endpoint(route), data=body, headers={"Content-Type": "application/json",
                      "Idempotency-Key": native.commitment(identity).split(":")[0]}, method="POST")
    with client.open(outgoing, timeout=12) as response:
        if response.headers.get_content_type() != "application/json":
            raise LedgerError("supplier response is outside the JSON response contract")
        contents = response.read(LIMIT + 1)
    if len(contents) > LIMIT:
        raise LedgerError("service response exceeds the supplier envelope")
    return loads(contents)


def transport(bindings, *, context=None):
    """Build a TLS-only transport from privately enrolled provider routes."""
    _object(bindings, label="operator supplier registry")
    for identity, route in bindings.items():
        _identifier(identity, "enrolled supplier")
        _endpoint(route)
    paths = dict(bindings)

    def send(provider, request):
        if provider not in paths:
            raise LedgerError("supplier has no operator-enrolled route")
        return https_post(paths[provider], request, request["id"], context=context)

    return send

"""Optional public handoff to a policy-authorized wallet enrollment broker."""

import re
import sqlite3
from time import time
from threading import BoundedSemaphore

from . import submission, wallet_enrollment
from .codec import loads
from .ledger import _object


OFFER_PATH = "/v1/enrollment/offer"
COMPLETE_PATH = "/v1/enrollment/complete"
OPEN_PATH = "/v1/enrollment/open-offer"
OPEN = "cryptogenesis.wallet.open-test-enrollment.v1"
PATHS = frozenset({OFFER_PATH, COMPLETE_PATH, OPEN_PATH})
OFFER = "cryptogenesis.wallet.enrollment-offer.v1"
RETRY = "cryptogenesis.wallet.enrollment-receipt.v1"


class EnrollmentGateway(submission.AdmissionServer):
    """Loopback relay for an enrolled sponsor under separately managed custody."""

    def __init__(self, port, view, broker, sync, *, open_offer_parallelism=None):
        # Temporary service resource isolation, not a participant or protocol cap.
        if open_offer_parallelism is None:
            open_offer_parallelism = max(1, submission.MAX_ACTIVE // 2)
        if type(open_offer_parallelism) is not int or not 1 <= open_offer_parallelism < submission.MAX_ACTIVE:
            raise ValueError("open offer workers must leave capacity for other gateway work")
        self.open_offer_slots = BoundedSemaphore(open_offer_parallelism)
        self.enrollment = broker
        super().__init__(port, view, broker.pool, sync, browser_access=True, admitted=broker.admitted)
        self.RequestHandlerClass = EnrollmentHandler


class EnrollmentHandler(submission.AdmissionHandler):
    def end_headers(self):
        if self.path in PATHS and self.command != "OPTIONS":
            self.send_header("Access-Control-Allow-Origin", "*")
        super().end_headers()

    def do_OPTIONS(self):
        if self.path not in PATHS:
            return super().do_OPTIONS()
        if (self.headers.get("Access-Control-Request-Method") != "POST"
                or self.headers.get("Access-Control-Request-Headers", "").lower() != "content-type"):
            return self._json(400, {"error": "unsupported enrollment preflight"})
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "POST")
        self.send_header("Access-Control-Allow-Headers", "content-type")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_POST(self):
        if self.path not in PATHS:
            return super().do_POST()
        sizes = self.headers.get_all("Content-Length", [])
        if (self.headers.get_all("Transfer-Encoding") or len(sizes) != 1
                or not re.fullmatch(r"[0-9]{1,6}", sizes[0]) or not 1 <= int(sizes[0]) <= submission.MAX_ENVELOPE
                or self.headers.get_all("Content-Type", []) != ["application/json"]):
            return self._json(400, {"error": "provide one bounded public enrollment packet"})
        try:
            size = int(sizes[0])
            data = self.rfile.read(size)
            if len(data) != size:
                raise ValueError("incomplete packet")
            expected = ({"card"} if self.path == OPEN_PATH else {"card", "grant"} if self.path == OFFER_PATH
                        else {"card", "grant", "request", "proofs"})
            packet = _object(loads(data), expected, "public enrollment packet")
        except (ValueError, OSError, TypeError, KeyError):
            return self._json(400, {"error": "invalid public enrollment packet"})
        # The same open authorization may be forwarded to the legacy offer
        # path; apply resource isolation there too, without altering old grants.
        grant = packet.get("grant")
        statement = grant.get("statement") if type(grant) is dict else None
        opened = self.path == OPEN_PATH or (self.path == OFFER_PATH and type(statement) is dict
                                           and statement.get("schema") == wallet_enrollment.OPEN_AUTHORITY)
        if opened:
            if not self.server.open_offer_slots.acquire(blocking=False):
                return self._json(429, {"error": "open TEST offer service busy; retry"})
            try:
                return self._enrollment_post(packet)
            finally:
                self.server.open_offer_slots.release()
        return self._enrollment_post(packet)

    def _enrollment_post(self, packet):
        try:
            ledger = self.server.view.current()
        except (ValueError, OSError, TypeError, KeyError, sqlite3.Error):
            return self._json(503, {"error": "witnessed enrollment history unavailable"})

        broker = self.server.enrollment
        card = packet["card"]
        try:
            opened = self.path == OPEN_PATH
            if opened and not broker.open_test_enabled:
                return self._json(404, {"error": "public TEST enrollment is not enabled"})
            grant = (broker.open_test_grant(ledger, card)
                     if opened else packet["grant"])
            def offer_response(value):
                return {"schema": OPEN, "grant": grant, "offer": value} if opened else value
            checkpoint = self.server.sync.get("/v1/sync/bundle") if self.server.admitted is not None else None
            if self.server.admitted is not None:
                submission._browser_head(ledger, checkpoint, self.server.admitted, int(time()))
            if self.path in (OFFER_PATH, OPEN_PATH):
                receipt = broker.resume(ledger, card, grant)
                if receipt is not None:
                    return self._json(200, offer_response({"schema": RETRY, "receipt": receipt}))
                request = broker.prepare(ledger, card, grant)["request"]
                if checkpoint is None:
                    checkpoint = self.server.sync.get("/v1/sync/bundle")
                if checkpoint is None:
                    return self._json(503, {"error": "witnessed enrollment checkpoint unavailable"})
                proof = submission.browser_checkpoint(
                    ledger, checkpoint, [request["transaction"]["actor"]], admitted=self.server.admitted,
                )
                return self._json(200, offer_response({"schema": OFFER, "request": request, "checkpoint": proof}))
            receipt = broker.enroll(ledger, card, grant, packet["request"], packet["proofs"])
        except submission.QueueFull:
            return self._json(429, {"error": "enrollment queue capacity reached"})
        except submission.ConflictingNonce:
            return self._json(409, {"error": "sponsor nonce already queued"})
        except (submission.StaleView, sqlite3.Error, OSError):
            return self._json(503, {"error": "qualified enrollment service temporarily unavailable"})
        except (ValueError, TypeError, KeyError):
            return self._json(400, {"error": "public enrollment refused by the witnessed sponsor policy"})
        self._json(202 if receipt["state"] == "queued" else 200, {"schema": RETRY, "receipt": receipt})

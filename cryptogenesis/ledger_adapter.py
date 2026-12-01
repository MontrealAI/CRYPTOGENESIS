"""Host-side APDU transport for the explicitly reviewed wallet signing transcripts."""

from base64 import b64encode
from hashlib import sha256

from .codec import canonical, loads
from .crypto import ALGORITHMS
from .ledger import PQ_ONLY_ALGORITHMS, _object
from .wallet_sdk import OPERATIONS


DEVICE_PROTOCOL = "cryptogenesis.wallet.ledger-transcript.v1"
CHUNK = 220
MAX_REQUEST = 128 * 1024
INFO, BEGIN, WRITE, APPROVE, READ = range(0x10, 0x15)


class LedgerTranscriptAdapter:
    """The USB transport supplies an APDU exchange bound to the selected device."""

    def __init__(self, exchange):
        self.exchange = exchange
        capabilities = loads(self._command(INFO))
        _object(capabilities, {"schema", "suites", "device_review"}, "Ledger application capabilities")
        suites = capabilities["suites"]
        if (capabilities["schema"] != DEVICE_PROTOCOL or capabilities["device_review"] is not True
                or type(suites) is not list or not suites or any(type(suite) is not str for suite in suites)
                or len(suites) != len(set(suites))
                or not set(suites) <= set(PQ_ONLY_ALGORITHMS)):
            raise ValueError("the selected device does not provide the expected reviewed PQ signing interface")
        self.suites = frozenset(suites)

    def _command(self, operation, *, position=0, data=b""):
        if not 0 <= position <= 65535 or len(data) > CHUNK:
            raise ValueError("wallet device APDU exceeds its bounds")
        raw = self.exchange(bytes((0xE0, operation, position >> 8, position & 255, len(data))) + data)
        if type(raw) is not bytes or not 2 <= len(raw) <= CHUNK + 2 or raw[-2:] != b"\x90\x00":
            raise ValueError("wallet device refused the operation or returned an invalid APDU")
        return raw[:-2]

    def __call__(self, review, transcript):
        _object(transcript, {"schema", "stage", "algorithm", "public_key", "request_id", "message_base64"},
                "wallet device transcript")
        stage, algorithm = transcript["stage"], transcript["algorithm"]
        if (transcript["schema"] != "cryptogenesis.external-signing-transcript.v1"
                or stage not in ("signature", "receipt") or type(algorithm) is not str or algorithm not in self.suites
                or review["request_id"] != transcript["request_id"]
                or review["transaction"]["kind"] not in OPERATIONS):
            raise ValueError("device request differs from the approved wallet operation")
        raw = canonical({"schema": DEVICE_PROTOCOL, "anchor": review["anchor"], "transaction": review["transaction"],
                         "transcript": transcript})
        if len(raw) > MAX_REQUEST:
            raise ValueError("reviewed device request exceeds its APDU transfer budget")
        receipt = stage == "receipt"
        if self._command(BEGIN, position=int(receipt), data=len(raw).to_bytes(4, "big") + sha256(raw).digest()):
            raise ValueError("unexpected wallet device start response")
        for offset in range(0, len(raw), CHUNK):
            if self._command(WRITE, position=offset // CHUNK, data=raw[offset:offset + CHUNK]):
                raise ValueError("unexpected wallet device write response")
        size = self._command(APPROVE, position=int(receipt))
        expected = ALGORITHMS[algorithm].signature_bytes
        if len(size) != 4 or int.from_bytes(size, "big") != expected:
            raise ValueError("device signature length differs from its enrolled algorithm")
        response = bytearray()
        for offset in range(0, expected, CHUNK):
            part = self._command(READ, position=offset // CHUNK)
            if len(part) != min(CHUNK, expected - offset):
                raise ValueError("wallet device signature chunk has the wrong length")
            response.extend(part)
        return b64encode(response).decode("ascii")

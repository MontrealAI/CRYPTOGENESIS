"""Host-side APDU transport for the explicitly reviewed wallet signing transcripts."""

from base64 import b64encode
from contextlib import contextmanager
from hashlib import sha256
from secrets import randbelow
from struct import pack, unpack
from threading import Lock
from time import monotonic

from .codec import canonical, loads
from .crypto import ALGORITHMS
from .ledger import PQ_ONLY_ALGORITHMS, _object
from .wallet_sdk import OPERATIONS


DEVICE_PROTOCOL = "cryptogenesis.wallet.ledger-transcript.v1"
CHUNK = 220
MAX_REQUEST = 128 * 1024
INFO, BEGIN, WRITE, APPROVE, READ = range(0x10, 0x15)
REPORT_SIZE = 64
HID_TAG = 0x05
LEDGER_VENDOR = 0x2C97


@contextmanager
def open_ledger(path):
    """Open only an operator-selected Ledger HID interface."""
    try:
        import hid
    except ImportError as error:
        raise ValueError("install the optional Ledger HID support on this wallet host") from error
    selected = path.encode("utf-8")
    if not any(item["path"] == selected for item in hid.enumerate(LEDGER_VENDOR)):
        raise ValueError("the configured Ledger interface is not present")
    handle = hid.device()
    handle.open_path(selected)
    try:
        def write(report):
            if handle.write(b"\0" + report) != REPORT_SIZE + 1:
                raise OSError("the Ledger HID frame was not written in full")

        yield LedgerTranscriptAdapter(LedgerHID(write, lambda timeout: bytes(handle.read(REPORT_SIZE, timeout))))
    finally:
        handle.close()


class LedgerHID:
    """Frame APDUs on one explicitly opened HID device. The OS provider owns the handle."""

    def __init__(self, write_report, read_report):
        self.write_report, self.read_report = write_report, read_report
        self.channel = 1 + randbelow(65535)
        self.lock = Lock()
        self.failed = False

    def __call__(self, apdu):
        if type(apdu) is not bytes or not 5 <= len(apdu) <= CHUNK + 5:
            raise ValueError("wallet APDU exceeds the HID exchange length")
        with self.lock:
            if self.failed:
                raise ValueError("reopen the device after an interrupted HID exchange")
            try:
                return self._exchange(apdu)
            except (OSError, ValueError):
                self.failed = True
                raise

    def _exchange(self, apdu):
        data = pack(">H", len(apdu)) + apdu
        width = REPORT_SIZE - 5
        for sequence, offset in enumerate(range(0, len(data), width)):
            payload = data[offset:offset + width].ljust(width, b"\0")
            self.write_report(pack(">HBH", self.channel, HID_TAG, sequence) + payload)
        deadline = monotonic() + (90 if apdu[1] == APPROVE else 5)
        output = bytearray()
        length = None
        sequence = 0
        while length is None or len(output) < length:
            remaining = int(1000 * (deadline - monotonic()))
            if remaining <= 0:
                raise TimeoutError("wallet device did not complete its HID exchange")
            packet = self.read_report(remaining)
            if type(packet) is not bytes or len(packet) != REPORT_SIZE:
                raise ValueError("wallet device returned an invalid HID report size")
            if unpack(">HBH", packet[:5]) != (self.channel, HID_TAG, sequence):
                raise ValueError("wallet device returned a different HID channel, tag or sequence")
            offset = 5
            if sequence == 0:
                length = int.from_bytes(packet[5:7], "big")
                if not 2 <= length <= CHUNK + 2:
                    raise ValueError("wallet device declared an invalid HID response length")
                offset = 7
            output.extend(packet[offset:offset + length - len(output)])
            sequence += 1
        return bytes(output)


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

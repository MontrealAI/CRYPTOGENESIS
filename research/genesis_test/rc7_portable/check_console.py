"""Exercise the installed console command outside the checkout with a native TEST follower."""
from contextlib import ExitStack, contextmanager
from http.client import HTTPConnection
from pathlib import Path
from selectors import DefaultSelector, EVENT_READ
import os
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

from cryptogenesis import wallet
from cryptogenesis.codec import canonical, loads
from cryptogenesis.submission import transaction_id
from cryptogenesis.wallet_app import CSP
from cryptogenesis.wallet_local import LocalWalletState
from cryptogenesis.wallet_network import profile_pin
from qualification import wallet_journey as journey
from sovereign_rc7_recovery_test.entry import HERE


@contextmanager
def running(program, store):
    command = [program, "--data-dir", str(store)]
    if program.name == "sovereign-wallet":
        command.append("--valueless-loopback-gateway")
    with subprocess.Popen(command, stdout=subprocess.PIPE, text=True) as proc:
        try:
            with DefaultSelector() as poll:
                poll.register(proc.stdout, EVENT_READ)
                assert poll.select(timeout=40), "local startup timed out"
            url = proc.stdout.readline().strip()
            assert url.startswith("http://127.0.0.1:") and "/#" in url, "wallet did not start"
            duplicate = subprocess.run(command, timeout=35, capture_output=True, text=True)
            assert duplicate.returncode == 2 and "already open" in duplicate.stderr
            assert not duplicate.stdout
            yield url
        finally:
            if proc.poll() is None:
                proc.kill()
            proc.wait(timeout=20)


def request(url, route, data=None, expected=200):
    origin, token = url.split("/#")
    http = HTTPConnection(origin.split("//")[1], timeout=40)
    try:
        headers = {"Origin": origin, "Content-Type": "application/json", "Authorization": "Bearer " + token}
        if data is None:
            http.request("GET", route, headers=headers)
        else:
            http.request("POST", "/api/" + route, canonical(data), headers=headers)
        reply = http.getresponse()
        raw = reply.read()
        assert reply.status == expected, (route, reply.status, expected)
        assert reply.getheader("Content-Security-Policy") == CSP
        assert reply.getheader("Cache-Control") == "no-store"
        return raw if data is None else loads(raw)
    finally:
        http.close()


@contextmanager
def monitored():
    # Count actual admissions, including accidental duplicate POSTs that
    # would otherwise disappear in the fixture's idempotent transaction pool.
    events = []
    handler = journey.InterruptedHandler
    post, get = handler.do_POST, handler.do_GET

    def observe_post(self):
        events.append(("POST", self.path))
        return post(self)

    def observe_get(self):
        if self.path.startswith("/v1/transactions/"):
            events.append(("GET", self.path))
        return get(self)

    with patch.object(handler, "do_POST", observe_post), patch.object(handler, "do_GET", observe_get):
        yield events


def connect(url, net):
    data = dict(profile=net.profile, pin=profile_pin(net.profile), origin=net.origin)
    request(url, "connect", dict(data, origin="https://test.invalid"), 400)
    request(url, "connect", dict(data, pin="0" * 193), 400)
    assert not request(url, "overview", {"account": ""})["network"]["configured"]
    request(url, "connect", data)
    request(url, "sync", {})
    assert request(url, "overview", {"account": "sponsor"})["height"] == "1"


def trial(root, stack, program):
    assert Path(sys.prefix).resolve() in HERE.parents and HERE != Path.cwd()
    store = root / "recovery"
    unaffiliated = root / "unrelated"
    unaffiliated.mkdir(mode=0o700)
    (unaffiliated / "retained").write_bytes(b"keep")
    result = subprocess.run([program, "--data-dir", str(unaffiliated)], capture_output=True, timeout=25)
    assert result.returncode == 2 and not result.stdout
    assert list(unaffiliated.iterdir()) == [unaffiliated / "retained"]
    net = journey.JourneyNetwork(root, stack, in_process=True)
    events = stack.enter_context(monitored())
    chain = net.initial.chain_id
    item = net.payment("sponsor", "recipient", 7)
    contender = net.payment("sponsor", "recipient", 8)
    identity = transaction_id(item)
    lookup = {"id": identity, "chain_id": chain}
    payload = {"envelope": canonical(item).decode()}
    named = {"id": identity}
    net.deliver.clear()
    net.interrupt.set()
    with running(program, store) as url:
        for path, name in (("/", "index.html"), ("/wallet.js", "wallet.js")):
            assert request(url, path) == (HERE / name).read_bytes()
        connect(url, net)
        reply = request(url, "submit", payload)
        assert reply == dict(id=identity, delivery="unknown")
        assert net.pool.receipt(identity)["state"] == "queued"
    print("PASS installed TEST command, duplicate launch refused, dropped reply, forced process exit")
    folder = LocalWalletState(store / "portable-vault/local-state")._network(chain) / "pending"
    original = folder / (identity + ".json")
    assert original.read_bytes() == canonical(item) + b"\n"
    with running(program, store) as url:
        assert request(url, "overview", {"account": ""})["pending"] == [identity]
        for route, body in (("submit", payload), ("submit", {"envelope": canonical(contender).decode()}),
                            ("forget", lookup), ("retry", named)):
            request(url, route, body, 400)
        assert request(url, "verify", lookup) == dict(certificate=None, gateway_report=None, removable=False)
        assert events == [("POST", "/v1/transactions")]
        net.deliver.set()
        certificate = net.wait_receipt(identity)
        # The gateway's receipt cannot silently replace missing local history.
        assert request(url, "verify", lookup)["certificate"] is None
        request(url, "sync", {})
        reply = request(url, "verify", lookup)
        assert reply["certificate"]["block_id"] == certificate["included_block"] == net.ledger.tip
        assert reply["removable"]
        assert request(url, "retry", named) == dict(id=identity, delivery="verified")
    # One staged transfer and a second name for the already retained payment.
    # Model both interruption layouts only while the wallet is fully stopped.
    next_item = net.payment("sponsor", "recipient", 11)
    staged = folder / ".cryptogenesis-11111111"
    wallet.write_json(staged, next_item)
    os.link(original, folder / ".cryptogenesis-22222222")

    def snapshot():
        return {f.name: (f.stat().st_ino, f.stat().st_nlink, f.stat().st_ctime_ns, f.read_bytes())
                for f in folder.iterdir()}

    evidence = snapshot()
    with running(program, store) as url:
        status = request(url, "overview", {"account": "sponsor"})
        held = sorted([identity, transaction_id(next_item)])
        assert status["height"] == "2" and status["pending"] == held
        assert status["outbox_review"] == dict(interrupted=held, incomplete=False)
        assert not request(url, "verify", lookup)["removable"]
        request(url, "forget", lookup, 400)
        rival = net.payment("sponsor", "recipient", 12)
        request(url, "submit", {"envelope": canonical(rival).decode()}, 400)
    assert snapshot() == evidence and events == [("POST", "/v1/transactions")]
    assert net.ledger.height == 2 and not net.error
    print("PASS three process starts of the installed entry, one admission, zero gateway lookups")
    print("PASS certified receipt after sync, held both crash layouts, all three file names unchanged")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    with TemporaryDirectory() as space, ExitStack() as stack:
        trial(Path(space), stack, Path(sys.executable).parent / "sovereign-rc7-recovery")

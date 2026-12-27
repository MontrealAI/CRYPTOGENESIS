"""Crash a fresh keyless SQLite reader just before selected TEST commits."""
from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path
import signal
import sys
from tempfile import TemporaryDirectory


def need(ok, label):
    if not ok:
        raise ValueError(label)


def run(runtime, source, pin):
    need(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode, "use python3.12 -ISB")
    os.umask(0o077)
    os.environ["CRYPTOGENESIS_BUNDLED_LIBCRYPTO"] = "/usr/lib/x86_64-linux-gnu/libcrypto.so.3"
    sys.path.insert(0, str(runtime.resolve(strict=True)))
    from cryptogenesis import codec, wallet_sdk
    from qualification.unified_network import StandardCrypto, verify_certified
    from qualification.unified_rules import StandardNativeLedger, StandardNativeStore
    raw = (source/"pins.json").read_bytes()
    need(sha256(raw).hexdigest() == pin, "settled pins")
    pins = codec.loads(raw)
    data = (source/"seals.jsonl").read_bytes()
    need(sha256(data).hexdigest() == pins["sha256"] and pins["height"] == 22, "settled source")
    header, *seals, footer = [codec.loads(line) for line in data.splitlines()]
    genesis = header["genesis"]
    need(genesis["native_asset"] == {"symbol": "TEST", "decimals": 9}
         and genesis.get("constitutional_test", {}).get("scope") == "isolated-valueless-test"
         and len(seals) == footer["height"] == pins["height"] and footer["tip"] == pins["tip"],
         "wrong exercise")

    class Reader(StandardCrypto):
        def sign(self, *_):
            raise ValueError("reader cannot sign")
        generate = sign

    chain = StandardNativeLedger(genesis, Reader())
    need(chain.chain_id == pins["chain"], "chain")
    interrupted, blocks = [], []
    with TemporaryDirectory() as tmp:
        path = Path(tmp)/"reader"

        def open_store():
            return closing(StandardNativeStore(path, genesis, crypto=Reader()))

        for h, seal in enumerate(seals, 1):
            block = seal["native_block"]
            advanced = verify_certified(chain, seal)
            if h in (9, 14, 16, 17, 21):
                if h in (9, 14, 16):
                    body = block["body"]["transactions"][0]["body"]
                    need(body["kind"] == "admit_capability" and body["payload"]["component"] ==
                         {9:"cryptography", 14:"consensus", 16:"storage"}[h]
                         and chain.state["accounts"] == advanced.state["accounts"], "admission")
                # No database, worker or network connection is inherited by the child.
                read_fd, write_fd = os.pipe()
                child = os.fork()
                if child == 0:
                    os.close(read_fd)
                    try:
                        with open_store() as store:
                            def fault(statement):
                                if statement == "COMMIT":
                                    os.write(write_fd, b"C")
                                    os.kill(os.getpid(), signal.SIGKILL)
                            store.db.set_trace_callback(fault)
                            store.commit(block)
                    finally:
                        os._exit(3)
                os.close(write_fd)
                _, status = os.waitpid(child, 0)
                with os.fdopen(read_fd, "rb") as marker:
                    need(marker.read() == b"C" and os.waitstatus_to_exitcode(status) == -signal.SIGKILL,
                         "missed commit interruption")
                with open_store() as recovered:
                    need(recovered.ledger.height == h-1 and recovered.ledger.tip == chain.tip
                         and recovered.ledger.state_commitment() == chain.state_commitment()
                         and recovered.db.execute("PRAGMA integrity_check").fetchall() == [("ok",)],
                         "partial transition survived")
                interrupted.append(h)
            with open_store() as store:
                store.commit(block)
                need(store.ledger.tip == advanced.tip and store.ledger.state_commitment() == advanced.state_commitment()
                     and store.commit(block)["already_committed"] and store.validator is None,
                     "non-idempotent replay")
                if h in interrupted:
                    try:
                        store.commit(dict(block, certificate={}))
                    except ValueError:
                        pass
                    else:
                        raise ValueError("conflicting duplicate")
            chain = advanced
            blocks.append(block)
        with open_store() as store:
            need(store.ledger.tip == pins["tip"] and store.ledger.state_commitment() == pins["state"]
                 and wallet_sdk.certify(blocks, pins["receipt"])["height"] == 1
                 and sum(a["balance"] for a in chain.state["accounts"].values()) == 10**18,
                 "terminal replay")
    return dict(scope="disposable TEST keyless SQLite commit", interrupted=interrupted,
                original_receipt=pins["receipt"], height=chain.height, terminal_state=pins["state"],
                duplicate_commits=22, conflicting_commits_refused=len(interrupted), result="PASS")


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]), sort_keys=True))

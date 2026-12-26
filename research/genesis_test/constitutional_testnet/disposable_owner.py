"""Short-lived, single-purpose helper for one synthetic owner on one host.

No filesystem inputs for keys, no service, no caller-defined spending request.
The parent supervises both processes. A local lock does not prove independent
administration, exclusive custody on different machines or operational fencing.
"""
import fcntl
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


def main():
    source, lock_path, mode = sys.argv[1:]
    with Path(lock_path).open("r+b") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return 73
        if mode == "contender":
            return 1
        if mode not in ("create", "restore"):
            raise ValueError("unexpected fixture mode")
        sys.path.insert(0, str(Path(source).resolve(strict=True)))
        from cryptogenesis import codec, constitutional_test, ledger, wallet_sdk
        from qualification.unified_rules import StandardNativeLedger
        from qualification.unified_network import StandardCrypto
        request = codec.loads(sys.stdin.buffer.read(codec.MAX_BYTES + 1))
        phrase = request["phrase"]
        with TemporaryDirectory() as root:
            crypto = StandardCrypto()
            vault = wallet_sdk.Vault(Path(root) / "temporary", crypto)
            if mode == "create":
                public = vault.create("owner", phrase)
                result = {"policy": ledger.make_policy(public["keys"]), "backup": vault.extract("owner")}
            else:
                genesis = request["genesis"]
                constitutional_test.check(genesis)
                chain = StandardNativeLedger(genesis, crypto)
                if chain.chain_id != request["chain"]:
                    raise ValueError("wrong disposable chain")
                other = subprocess.run([sys.executable, "-I", "-B", __file__, source,
                                        lock_path, "contender"], timeout=10, stdin=subprocess.DEVNULL)
                if other.returncode != 73:
                    raise RuntimeError("duplicate wallet process not excluded")
                vault.restore("owner", request["backup"], phrase)
                if vault.policy("owner") != genesis["accounts"]["founder"]["policy"]:
                    raise ValueError("wrong restored owner")
                plan = wallet_sdk.prepare(chain, "transfer", "founder", {"to": "ecosystem", "amount": 1})
                if (plan["review"]["request_id"] != request["approved"]
                        or plan["request"]["transaction"]["payload"]["fee"] != 9):
                    raise ValueError("unexpected disposable payment")
                result = vault.prove("owner", phrase, chain, plan["request"], request["approved"], "authorize")
        sys.stdout.buffer.write(codec.canonical(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())

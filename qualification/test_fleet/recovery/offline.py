"""Offline container entry point. Only disposable public transcripts leave the worker."""
from pathlib import Path
from shutil import rmtree
import sys
import tempfile
import unittest

from . import custody as c
from .__main__ import child


def capture():
    key = c.AESGCM.generate_key(bit_length=256)
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory).resolve()
        scope = c.provision(root, key)["scope"]
        c.reserve_once(root, key, "source")
        child(root, key, "source")
        before = c.observe(root, key, "source")
        rmtree(root/"source")
        c.require(c.recover(root, key, "replacement-1") == 2)
        c.require(c.observe(root, key, "replacement-1") == before)
        child(root, key, "replacement-1")
        after = c.observe(root, key, "replacement-1")
        with c.fence(root/"guard") as check:
            anchor, state, _ = c.load(root, key, "backup", check)
        c.require(anchor["active"] == "replacement-1" and state["checkpoint"] == after["checkpoint"])
        return dict(scope=scope, policy=state["policy"], workers=[before, after])


def validate(proof):
    """Authenticate both checkpoints at issuance, never as current freshness."""
    c.require(set(proof) == {"scope", "policy", "workers"})
    scope, policy, rows = proof["scope"], proof["policy"], proof["workers"]
    c.require(set(scope) == {"domain", "run", "policy", "stop", "chain"})
    c.require(scope["domain"] == c.DOMAIN and scope["chain"] == c.codec.digest(c.DOMAIN, scope["run"]))
    c.require(scope["policy"] == c.history.policy_digest(policy) and len(rows) == 2)
    c.require(set(policy["witnesses"]) == set(c.WITNESSES) and policy["witness_threshold"] == 2)
    c.history.require_dual_family_witnesses(policy)
    previous = None
    backend = c.crypto.OpenSSLCrypto()
    for generation, row in enumerate(rows, 2):
        cp = row["checkpoint"]
        expected = dict(chain=scope["chain"], generation=generation, policy=scope["policy"],
                        checkpoint=cp, journal={"2": c.REQUEST})
        c.require(c.codec.canonical(row) == c.codec.canonical(expected))
        issued = cp["statement"]["issued_at"]
        if previous:
            c.require(previous["issued_at"] + c.RENEW_AFTER <= issued <
                      rows[0]["checkpoint"]["statement"]["valid_until"])
        previous = c.authenticate(scope, dict(policy=policy, checkpoint=cp), issued, backend, previous)
    return c.fingerprint(proof)


def qualify():
    from . import test_recovery
    import test_owner_anchor
    suite = unittest.TestSuite()
    for module, count in ((test_recovery, 7), (test_owner_anchor, 3)):
        cases = unittest.defaultTestLoader.loadTestsFromModule(module)
        c.require(cases.countTestCases() == count)
        suite.addTests(cases)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    c.require(result.wasSuccessful() and not result.skipped and result.testsRun == 10)


def main(args):
    c.require(args in (["launch"], ["status"], ["recover"]))
    action = args[0]
    prior = None
    if action != "launch":
        prior = c.codec.loads(sys.stdin.buffer.read(c.codec.MAX_BYTES + 1))
        previous = validate(prior)
        if action == "status":
            print(previous)
            return
    qualify()
    proof = capture()
    validate(proof)
    if prior:
        c.require(prior["scope"]["chain"] != proof["scope"]["chain"] and prior["policy"] != proof["policy"])
    print(c.codec.canonical(proof).decode("ascii"))


if __name__ == "__main__":
    main(sys.argv[1:])

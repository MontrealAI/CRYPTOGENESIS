from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from cryptogenesis import archive, codec, crypto, git_approval, ledger


class GitApprovalTest(unittest.TestCase):
    def test_signed_release_with_retirement(self):
        evidence = git_approval.exercise()
        self.assertTrue(evidence["passed"], evidence["checks"])
        self.assertNotEqual(evidence["commit"], evidence["alternate_commit"])
        self.assertEqual(evidence["final_epoch"], 1)
        self.assertEqual(len(evidence["checks"]), 7)

    def test_offline_cli_requires_exact_external_anchors(self):
        backend = crypto.OpenSSLCrypto()
        algorithms = crypto.DEFAULT_ALGORITHMS[:2]
        keys = {
            name: {algorithm: backend.generate(algorithm) for algorithm in algorithms}
            for name in ("approver", "v1", "v2", "v3", "v4")
        }
        genesis = ledger.make_genesis(
            {"approver": {"balance": 0, "policy": ledger.make_policy(keys["approver"].values())}},
            {name: ledger.make_policy(keys[name].values()) for name in ("v1", "v2", "v3", "v4")},
        )
        chain = ledger.Ledger(genesis, backend)
        with TemporaryDirectory(prefix="cryptogenesis-test-gate-") as temporary:
            directory = Path(temporary)
            repo = directory / "repo"
            repo.mkdir()
            commit, _ = git_approval._fixture_repository(repo)
            approval = git_approval.approval_body(repo, "project", "v1", commit, chain, "approver")
            attachment = directory / "approval.json"
            attachment.write_bytes(codec.canonical({
                "body": approval,
                "signatures": {
                    name: backend.sign(keys["approver"][name], git_approval.approval_message(approval))
                    for name in algorithms
                },
            }))
            history = directory / "ledger.jsonl"
            archive.write_archive(history, genesis, [])
            args = ["verify", "--repo", str(repo), "--project", "project", "--release", "v1",
                    "--commit", commit, "--approver", "approver", "--approval", str(attachment),
                    "--archive", str(history), "--expected-chain-id", chain.chain_id, "--expected-tip"]
            stdout = StringIO()
            with redirect_stdout(stdout):
                self.assertEqual(git_approval.main([*args, chain.tip]), 0)
            self.assertTrue(codec.loads(stdout.getvalue())["passed"])
            with redirect_stderr(StringIO()), self.assertRaises(SystemExit) as rejected:
                git_approval.main([*args, "unexpected head"])
            self.assertEqual(rejected.exception.code, 2)


if __name__ == "__main__":
    unittest.main()

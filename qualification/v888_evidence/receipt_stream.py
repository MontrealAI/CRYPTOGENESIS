"""Durable receipt commitments for offline TEST transfer fixtures only.

Run in a fresh process with the exact #357 reader on PYTHONPATH. Never use
the derived index as a checkpoint. Every invocation replays from genesis.
"""
from contextlib import contextmanager
from hashlib import file_digest, sha256
import json
import os
from pathlib import Path
import sys
import tempfile
import time


def check(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


@contextmanager
def publish(path):
    """Private staging, then durable no-clobber publication on local Linux."""
    path = Path(path)
    if path.exists() or path.is_symlink():
        raise FileExistsError(path)
    directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".partial-", delete=False) as f:
            stage = Path(f.name)
            try:
                yield f
                f.flush()
                os.fsync(f.fileno())
                os.link(stage, path)
            finally:
                stage.unlink()
                os.fsync(directory)
    finally:
        os.close(directory)


class Receipts:
    """One transfer per block. Reconcile by actor, nonce, fee and beneficiary."""
    def __init__(self, output, deferred=None, prefix=None):
        self.out = output
        self.deferred = deferred
        self.prefix = prefix
        self.height = self.fees = self.transferred = self.settled = 0
        self.rolling = sha256()
        self.first = None

    def start(self, genesis):
        self.balance = {k: a["balance"] for k, a in genesis["accounts"].items()}
        self.nonce = dict.fromkeys(self.balance, 0)
        self.supply = sum(self.balance.values())
        self.policy = genesis.get("native_fees")
        check("validator_economics" not in genesis and "financial_authority" not in genesis
              and genesis.get("native_asset", {}).get("symbol", "TEST") == "TEST",
              "unsupported accounting model")

    def record(self, height, tip, state_root, tx, txhash):
        check(height == self.height+1 and tx["kind"] == "transfer", "transfer sequence")
        src, payload = tx["actor"], tx["payload"]
        check(tx["nonce"] == self.nonce[src] and "fee_sponsor" not in payload, "nonce or fee payer")
        fee = self.policy["transfer"] if self.policy else 0
        check(payload.get("fee", 0) == fee, "fee mismatch")
        self.nonce[src] += 1
        self.balance[src] -= payload["amount"] + fee
        self.balance[payload["to"]] += payload["amount"]
        if self.policy:
            self.balance[self.policy["collector"]] += fee
        self.fees += fee
        self.transferred += payload["amount"]
        self.height = height
        if txhash == self.deferred:
            check(not self.settled, "duplicate deferred payment")
            self.settled = height
        row = json.dumps([height, tip, state_root, txhash], separators=(",", ":")).encode() + b"\n"
        self.rolling.update(row)
        self.out.write(row)
        if height == 1:
            self.first = txhash
        if self.prefix and height == self.prefix[0]:
            check(self.rolling.hexdigest() == self.prefix[1], "earlier receipt prefix changed")

    def reconcile(self, accounts):
        check({k: a["balance"] for k, a in accounts.items()} == self.balance
              and {k: a["nonce"] for k, a in accounts.items()} == self.nonce
              and sum(self.balance.values()) == self.supply, "balance or nonce mismatch")

    def observe(self, chain, block):
        from cryptogenesis import codec
        if block is None:
            self.start(chain.genesis)
        else:
            check(chain.validator_count == 4 and chain.quorum == 3, "unexpected validator configuration")
            tx, = block["body"]["transactions"]
            self.record(chain.height, chain.tip, block["body"]["state_root"], tx["body"],
                        sha256(codec.canonical(tx)).hexdigest())
        self.reconcile(chain._state["accounts"])


def audit(folder, pin, destination, prefix=None):
    import resource
    from cryptogenesis import archive, history_renewal
    t = time.monotonic()
    source, retained = folder / "history.jsonl", folder / "retained"
    trust = retained / "trust.json"
    check((archive.SNAPSHOT_SHA256, archive.SNAPSHOT_BYTES, archive.SNAPSHOT_HEIGHT)
          == (pin["sha256"], pin["size"], pin["height"]), "reader differs from approved snapshot")
    check(digest(trust) == pin["trust"], "trust pin mismatch")
    if prefix is not None:
        check(0 < prefix[0] <= pin["height"], "earlier history is not covered")
    # Keep #357's native audit independent of the accounting observer.
    result = history_renewal.audit(retained, source, pin["origin"])
    anchor = result["anchor"]
    check(result["verified"] is True and anchor["chain_id"] == pin["chain"]
          and anchor["block_id"] == pin["tip"] and anchor["height"] == pin["height"],
          "anchor mismatch")
    witness_seconds = time.monotonic()-t
    with publish(destination) as f:
        index = Receipts(f, pin.get("deferred"), prefix)
        final = archive.verify_archive(source, expected_chain_id=pin["chain"],
                                       expected_tip=pin["tip"], observe_state=index.observe)
        check(index.height == final.height == pin["height"]
              and final.state_commitment() == anchor["state_root"]
              and digest(trust) == pin["trust"], "inconsistent replay")
    return dict(scope="offline transfer receipts", authorization="NONE", live_qualification="HOLD",
                receipts=index.height, total_atoms=index.supply, balances=index.balance,
                fees=index.fees, transfer_volume=index.transferred, first_envelope=index.first,
                matched_deferred_at=index.settled or None, prefix_verified=prefix,
                index_sha256=index.rolling.hexdigest(), reader_sha256=digest(Path(archive.__file__)),
                snapshot=pin, retained_records=result["retained_records"],
                policy_version=anchor["policy_version"], state_root=anchor["state_root"],
                audit_seconds=witness_seconds, total_seconds=time.monotonic()-t,
                cpu_seconds=time.process_time(), peak_rss_kib=resource.getrusage(0).ru_maxrss)


if __name__ == "__main__":
    if len(sys.argv) not in (5, 7):
        sys.exit("usage: receipt_stream.py DIR MANIFEST MANIFEST_SHA256 NEW_INDEX [PRIOR_HEIGHT PRIOR_INDEX_SHA256]")
    from cryptogenesis import codec
    manifest = Path(sys.argv[2]).read_bytes()
    check(sha256(manifest).hexdigest() == sys.argv[3], "manifest pin mismatch")
    previous = (int(sys.argv[5]), sys.argv[6]) if len(sys.argv) == 7 else None
    print(json.dumps(audit(Path(sys.argv[1]), codec.loads(manifest), Path(sys.argv[4]), previous),
                     sort_keys=True, indent=2))

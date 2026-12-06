"""Replay a pinned native TEST history without generating or using signing keys."""

from contextlib import closing
import os
from pathlib import Path
from sqlite3 import DatabaseError
from tempfile import TemporaryDirectory

from cryptogenesis.custody import _commitment
from cryptogenesis.node import Store
from cryptogenesis.wallet import WalletError
from cryptogenesis.wallet_storage import sync_directory
from sovereign_compute import native_jobs, ordinary_job_archive

from ..native_history import NativeHistory, restore, seal_reader
from ..tokenogenesis.native_demo import KeylessCrypto
from ..tokenogenesis.productive_native import config
from .engine import ContractError, amount, fields, mission_id, read_document, receipt


MAX_HEIGHT = 64
METHOD = "native-test-keyless-replay-v1"
CHECKPOINT_FIELDS = {"kind", "chain_id", "height", "tip", "state_root"}


def _policy(mission):
    identity = mission_id(mission)
    claim = mission["claim"]
    kind = claim["kind"]
    if kind not in ("native-checkpoint", "native-job-settlement"):
        raise ContractError("use a native checkpoint or terminal Job contract")
    fields(claim, CHECKPOINT_FIELDS if kind == "native-checkpoint" else CHECKPOINT_FIELDS | {"job"})
    if type(claim["height"]) is not int or not 1 <= claim["height"] <= MAX_HEIGHT:
        raise ContractError("native replay height must be between 1 and 64")
    for key in ("chain_id", "tip", "state_root"):
        _commitment(claim[key], key)
    if "job" in claim:
        job = claim["job"]
        fields(job, {"id", "spec", "evidence", "amount", "status"})
        if (type(job["id"]) is not str or not native_jobs.BOUND_ID.fullmatch(job["id"])
                or job["status"] not in ("settled", "refunded") or amount(job["amount"]) <= 0):
            raise ContractError("use an expected terminal funded Job")
        for key in ("spec", "evidence"):
            _commitment(job[key], key)
    return claim, identity


def _observe(chain, claim):
    observed = {"chain_id": chain.chain_id, "height": chain.height, "tip": chain.tip,
                "state_root": chain.state_commitment()}
    if any(claim[key] != value for key, value in observed.items()):
        return "CHECKPOINT_MISMATCH", observed
    if "job" in claim:
        job = claim["job"]
        record = ordinary_job_archive.lookup(chain.state["compute"], job["id"])
        if record is None:
            return "JOB_MISSING", observed
        observed["job"] = {"id": job["id"], "spec": record["spec"], "evidence": record["evidence"],
                           "status": record["status"], "amount": str(record["amount"])}
        if observed["job"] != job or record["escrow"] != 0:
            return "JOB_MISMATCH", observed
    return None, observed


def _cold_restore(history, claim, destination):
    destination = Path(destination)
    backend = history.ledger.crypto
    genesis = history.ledger.genesis
    with TemporaryDirectory(prefix="validation-observer-", dir=destination.parent) as work:
        store = Path(work) / "observer"
        restore(history, claim["height"], claim["tip"], store)
        with closing(Store(store, genesis, crypto=backend)) as observer:
            if observer._pinned_validator is not None:
                raise ValueError("a restored observer cannot hold signing authority")
            reason, observed = _observe(observer.ledger, claim)
        if reason is None:
            # Reserve a new output directory only after every independent pin agrees.
            destination.mkdir(mode=0o700)
            try:
                os.rename(store, destination / "observer")
            except OSError:
                destination.rmdir()
                raise
            sync_directory(destination)
            sync_directory(destination.parent)
            observed["keyless_store_restored"] = True
        return reason, observed


def evaluate_native(mission, archive, destination=None):
    claim, identity = _policy(mission)
    archive = Path(archive)
    try:
        genesis = read_document(archive / "genesis.json")
        if (type(genesis) is not dict or genesis.get("native_asset") != {"symbol": "TEST", "decimals": 0}
                or genesis.get("native_compute") != config() or "evolution_registry" in genesis
                or "financial_authority" in genesis):
            return receipt(identity, METHOD, "ABSTAIN", "UNSUPPORTED_NATIVE_PROFILE", None, None)
        with closing(NativeHistory(genesis, claim["chain_id"], seal_reader(archive / "seals"),
                                   retain_blocks=False, backend=KeylessCrypto())) as history:
            if destination is None:
                history.advance(claim["height"], claim["tip"])
                reason, observed = _observe(history.ledger, claim)
            else:
                reason, observed = _cold_restore(history, claim, destination)
    except (OSError, DatabaseError):
        return receipt(identity, METHOD, "ABSTAIN", "NATIVE_EVIDENCE_UNAVAILABLE", None, None)
    except WalletError as error:
        if isinstance(error.__cause__, OSError):
            return receipt(identity, METHOD, "ABSTAIN", "NATIVE_EVIDENCE_UNAVAILABLE", None, None)
        return receipt(identity, METHOD, "FAIL", "NATIVE_REPLAY_REJECTED", None, None)
    except (ValueError, KeyError, TypeError):
        return receipt(identity, METHOD, "FAIL", "NATIVE_REPLAY_REJECTED", None, None)
    return receipt(identity, METHOD, "FAIL" if reason else "PASS", reason or "NATIVE_CHECKPOINT_VERIFIED",
                   observed, observed)

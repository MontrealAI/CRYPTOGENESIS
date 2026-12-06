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
MAX_BATCH = 64
METHOD = "native-test-keyless-replay-v1"
PIN_FIELDS = ("chain_id", "height", "tip", "state_root")
CHECKPOINT_FIELDS = {"kind", *PIN_FIELDS}


def _policy(mission, *, maximum_height=MAX_HEIGHT):
    identity = mission_id(mission)
    claim = mission["claim"]
    kind = claim["kind"]
    if kind not in ("native-checkpoint", "native-job-settlement"):
        raise ContractError("use a native checkpoint or terminal Job contract")
    fields(claim, CHECKPOINT_FIELDS if kind == "native-checkpoint" else CHECKPOINT_FIELDS | {"job"})
    if type(claim["height"]) is not int or not 1 <= claim["height"] <= maximum_height:
        raise ContractError(f"native replay height must be between 1 and {maximum_height}")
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


def _observe_job(checkpoint, compute, job):
    observed = checkpoint.copy()
    if job is None:
        return None, observed
    record = ordinary_job_archive.lookup(compute, job["id"])
    if record is None:
        return "JOB_MISSING", observed
    observed["job"] = {"id": job["id"], "spec": record["spec"], "evidence": record["evidence"],
                       "status": record["status"], "amount": str(record["amount"])}
    if observed["job"] != job or record["escrow"] != 0:
        return "JOB_MISMATCH", observed
    return None, observed


def _observations(chain, claims):
    """Project a single authenticated checkpoint for claims that share its pins."""
    checkpoint = {"chain_id": chain.chain_id, "height": chain.height, "tip": chain.tip,
                  "state_root": chain.state_commitment()}
    if any(claims[0][key] != value for key, value in checkpoint.items()):
        return [("CHECKPOINT_MISMATCH", checkpoint.copy()) for _ in claims]
    compute = chain.state["compute"] if any("job" in claim for claim in claims) else None
    return [_observe_job(checkpoint, compute, claim.get("job")) for claim in claims]


def _admitted_genesis(genesis):
    return (type(genesis) is dict and genesis.get("native_asset") == {"symbol": "TEST", "decimals": 0}
            and genesis.get("native_compute") == config() and "evolution_registry" not in genesis
            and "financial_authority" not in genesis)


def _observed_receipt(identity, reason, observed):
    return receipt(identity, METHOD, "FAIL" if reason else "PASS", reason or "NATIVE_CHECKPOINT_VERIFIED",
                   observed, observed)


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
            (reason, observed), = _observations(observer.ledger, [claim])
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
    return _evaluate_native([_policy(mission)], archive, destination)[0]


def evaluate_native_batch(missions, archive):
    """Reuse replay within one request while checking each Job on its own evidence."""
    if type(missions) is not list or not 1 <= len(missions) <= MAX_BATCH:
        raise ContractError("native batches require 1 to 64 contracts")
    prepared = [_policy(mission) for mission in missions]
    pins = {tuple(claim[key] for key in PIN_FIELDS) for claim, _ in prepared}
    if len(pins) != 1:
        raise ContractError("native batch contracts must share exact checkpoint pins")
    return _evaluate_native(prepared, archive)


def _evaluate_native(prepared, archive, destination=None):
    claims = [claim for claim, _ in prepared]
    first = claims[0]
    archive = Path(archive)

    def shared_disposition(status, reason):
        return [receipt(identity, METHOD, status, reason, None, None) for _, identity in prepared]

    try:
        genesis = read_document(archive / "genesis.json")
        if not _admitted_genesis(genesis):
            return shared_disposition("ABSTAIN", "UNSUPPORTED_NATIVE_PROFILE")
        with closing(NativeHistory(genesis, first["chain_id"], seal_reader(archive / "seals"),
                                   retain_blocks=False, backend=KeylessCrypto())) as history:
            if destination is None:
                history.advance(first["height"], first["tip"])
                observations = _observations(history.ledger, claims)
            else:
                observations = [_cold_restore(history, first, destination)]
    except (OSError, DatabaseError):
        return shared_disposition("ABSTAIN", "NATIVE_EVIDENCE_UNAVAILABLE")
    except WalletError as error:
        if isinstance(error.__cause__, OSError):
            return shared_disposition("ABSTAIN", "NATIVE_EVIDENCE_UNAVAILABLE")
        return shared_disposition("FAIL", "NATIVE_REPLAY_REJECTED")
    except (ValueError, KeyError, TypeError) as error:
        if isinstance(error.__cause__, ImportError):
            return shared_disposition("ABSTAIN", "NATIVE_RUNTIME_UNAVAILABLE")
        return shared_disposition("FAIL", "NATIVE_REPLAY_REJECTED")
    return [_observed_receipt(identity, reason, observed)
            for (_, identity), (reason, observed) in zip(prepared, observations, strict=True)]

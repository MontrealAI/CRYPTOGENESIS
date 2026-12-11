"""Restore witnessed native TEST state through the enrolled observer transport."""

from pathlib import Path
from types import SimpleNamespace
import os
import re

from . import history, ledger, wallet
from .codec import loads
from .research_storage import read_bounded, sha256
from .wallet_storage import AlreadyLocked, private_directory
from qualification.component_operator import (
    ReconstructionConflict, ReconstructionDestination, ReconstructionUnavailable, reconstruct, test_genesis,
)
from qualification.component_topology import read_component_topology


SCHEMA = "sovereign.guardian-recovery-test.v1"
FILES = ("genesis", "topology", "ca", "observer_certificate", "observer_tls_key", "witness_policy")
FIELDS = {"schema", "chain_id", "topology_sha256", "ca_sha256", *FILES}


class RecoveryBlocked(ValueError):
    def __init__(self, state, message):
        super().__init__(message)
        self.state = state


def _profile(path, expected_sha256):
    folder = path.resolve(strict=True).parent
    raw = read_bounded(path, 64 * 1024)
    if not re.fullmatch(r"[0-9a-f]{64}", expected_sha256) or sha256(raw) != expected_sha256:
        raise ValueError("the recovery profile differs from its independently retained SHA-256")
    profile = ledger._object(loads(raw), FIELDS, "Guardian TEST recovery profile")
    if profile["schema"] != SCHEMA or any(type(profile[field]) is not str or not profile[field] for field in FILES):
        raise ValueError("invalid TEST recovery profile")
    files = {field: folder / profile[field] for field in FILES}
    initial = test_genesis(wallet.read_json(files["genesis"]), profile["chain_id"])
    topology = read_component_topology(files["topology"], profile["topology_sha256"], initial.chain_id)
    return initial, topology, files, profile["ca_sha256"]


def recover(profile, profile_sha256, witness_pin, checkpoint, previous, output):
    """Keep the output unpublished until the current and retained witnessed state agree."""
    if not hasattr(os, "geteuid"):
        raise RecoveryBlocked("recovery_platform", "the observer TLS key requires Unix private storage")
    try:
        initial, topology, files, ca_pin = _profile(Path(profile), profile_sha256)
        if type(ca_pin) is not str or not re.fullmatch(r"[0-9a-f]{64}", ca_pin):
            raise ValueError("invalid recovery CA fingerprint")
    except (OSError, ValueError, TypeError) as error:
        raise RecoveryBlocked("recovery_profile_blocked", str(error)) from error
    try:
        output = Path(output)
        if not output.name or output.exists() or output.is_symlink():
            raise ValueError("the destination must have a new folder name")
        parent = private_directory(output.parent, "choose a private local recovery parent directory", create=False)
        output = parent.resolve(strict=True) / output.name
    except (OSError, ValueError) as error:
        raise RecoveryBlocked("recovery_destination_blocked", str(error)) from error
    args = SimpleNamespace(
        ca=files["ca"], ca_sha256=ca_pin, certificate=files["observer_certificate"],
        tls_key=files["observer_tls_key"], witness_policy=files["witness_policy"], witness_pin=witness_pin,
        checkpoint=Path(checkpoint), previous_checkpoint=Path(previous), output=output,
    )
    try:
        return reconstruct(args, initial, topology)
    except ReconstructionUnavailable as error:
        raise RecoveryBlocked("recovery_unavailable", str(error)) from error
    except (ReconstructionConflict, history.HistoryError) as error:
        raise RecoveryBlocked("recovery_witness_blocked", str(error)) from error
    except (ReconstructionDestination, AlreadyLocked) as error:
        raise RecoveryBlocked("recovery_destination_blocked", str(error)) from error
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise RecoveryBlocked("recovery_setup_blocked", str(error)) from error

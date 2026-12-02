"""Call a fixed, source-pinned slice of the public FRONTIER Ω implementation."""

from __future__ import annotations

import ast
import copy
from dataclasses import dataclass
import hashlib
import hmac
import json
import math
from pathlib import Path
import re
import time
from types import ModuleType

from .frontier_research import UPSTREAM_COMMIT, UPSTREAM_FILE, UPSTREAM_SHA256, read_bounded, sha256

BRIDGE = "products/alpha-genesis-harness/bridge/"
PINS = {
    UPSTREAM_FILE: UPSTREAM_SHA256,
    BRIDGE + "genesis_next.py": "3139533177999aca5d5f8eeb5ec4a515c10ff58ac6a7ea405b974457df871c1e",
    BRIDGE + "workflows.py": "8f252dba4c59fb5659f95832936ab3956115131a1d124d1563333f61ff300f82",
    BRIDGE + "workshop.py": "cf6f04a85301360e9aeab05d35d6d37a1b5794c2c16470c5fb4b1ba53cf269ae",
    BRIDGE + "adapters.py": "c285bacd829dd4aec3e45cee1c634d37da51ac80c22f768e2fea012ddf6e5ee3",
}
HARNESS_ROUTE = ("_text", "_number", "EvidenceIndex", "select_experiments")


@dataclass(frozen=True)
class Frontier:
    evidence_index: type
    successor_select: object
    graph: object
    retention: ModuleType

    def provenance(self):
        return {
            "revision": UPSTREAM_COMMIT, "sha256": dict(PINS),
            "harness": "bridge.genesis_next.EvidenceIndex",
            "successor": "bridge.genesis_next.select_experiments",
            "graph": "bridge.workshop._graph",
            "flywheel": "flywheel.retention.store/retrieve",
        }


def _declare(source, name, selected, namespace):
    """Declare exactly the inspected functions, classes and inert assignments."""
    tree = ast.parse(source, filename=name)
    found = {}
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            found[node.name] = node
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            found[node.targets[0].id] = node
    if not all(symbol in found for symbol in selected):
        raise ValueError("pinned FRONTIER definition missing")
    sliced = ast.Module(body=[found[symbol] for symbol in selected], type_ignores=[])
    exec(compile(sliced, name, "exec"), namespace)


def connect(root):
    """Validate all source bytes before loading any reviewed code."""
    root = Path(root)
    sources = {name: read_bounded(root / name, 1024 * 1024) for name in PINS}
    if any(sha256(raw) != PINS[name] for name, raw in sources.items()):
        raise ValueError("FRONTIER Ω source bytes differ from the approved revision")
    namespace = {"__name__": "pinned_frontier_harness", "copy": copy, "hashlib": hashlib,
                 "hmac": hmac, "json": json, "math": math, "time": time, "re": re}
    for filename, symbols in (
        ("adapters.py", ("BridgeError",)),
        ("workflows.py", ("encoded", "digest", "require")),
        (
            "genesis_next.py",
            ("SHA", "MAX_RECORDS", *HARNESS_ROUTE),
        ),
        ("workshop.py", ("_graph",)),
    ):
        path = BRIDGE + filename
        _declare(sources[path], path, symbols, namespace)
    retention = ModuleType("pinned_frontier_retention")
    exec(compile(sources[UPSTREAM_FILE], UPSTREAM_FILE, "exec"), retention.__dict__)
    return Frontier(namespace["EvidenceIndex"], namespace["select_experiments"],
                    namespace["_graph"], retention)

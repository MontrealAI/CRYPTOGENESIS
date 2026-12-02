"""Read committed source and locally retained research evidence for the operator console."""

import ast
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path
import re
import secrets
from subprocess import run

from .codec import canonical, digest, loads
from .research_storage import read_bounded
from .wallet import read_json, write_json
from .wallet_storage import private_directory, private_lock


# These are source entry points, grouped for inspection. Qualified status comes from separate evidence.
COMPONENTS = {
    "consensus": ("cryptogenesis/ledger.py", "qualification/unified_rules.py", "qualification/unified_network.py",
                  "cryptogenesis/evolution_transitions.py"),
    "cryptography": ("cryptogenesis/crypto.py", "qualification/provider_compatibility.py", "qualification/pq_regeneration.py"),
    "currency": ("cryptogenesis/economics.py", "cryptogenesis/genesis_ceremony.py", "cryptogenesis/submission.py"),
    "compute": ("sovereign_compute/native.py", "sovereign_compute/isolated_vm.py", "sovereign_compute/open_collections.py"),
    "assets": ("sovereign_compute/omega_assets.py", "sovereign_compute/omega_commerce.py", "sovereign_compute/native_jobs.py"),
    "authority": ("cryptogenesis/governance.py", "cryptogenesis/custody.py", "cryptogenesis/profile_progression.py",
                  "cryptogenesis/evolution_registry.py", "cryptogenesis/evolution_constitution.py"),
    "research": ("cryptogenesis/sovereign_research.py", "cryptogenesis/research_quarantine.py", "cryptogenesis/continuity_research.py"),
    "storage": ("cryptogenesis/state_pages.py", "qualification/checkpoint_sync.py", "qualification/versioned_seals.py"),
    "wasm": ("sovereign_compute/runtime.py", "sovereign_compute/wasm_tool.py", "sovereign_compute/wasm_memory.py"),
    "evm": ("sovereign_compute/evm.py", "sovereign_compute/evm_worker.py"),
    "recovery": ("cryptogenesis/history_renewal.py", "qualification/native_history.py", "cryptogenesis/wallet_update.py"),
}
EVIDENCE = {
    "construction": "evidence/evolution-source-worker.json",
    "frontier": "evidence/evolution-live-frontier.json",
    "comparison": "evidence/evolution-acquisition-trial-1.json",
}
OID = re.compile(r"[a-f0-9]{40}(?:[a-f0-9]{24})?\Z")


def _timestamp():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _hash(value):
    return sha256(canonical(value)).hexdigest()


def certified_network(directory, pins_path, *, previous=None):
    from sovereign_compute.proof_bundle import verified_history

    pins = read_json(pins_path)
    if type(pins) is not dict or set(pins) != {"chain_id", "height", "tip", "root"}:
        raise ValueError("supply an independently selected chain, height, tip and state root")
    verified = verified_history(Path(directory), pins)
    ledger = verified.ledger
    state = ledger.state
    registry = state.get("evolution_registry")
    active = None if registry is None else registry["active"]
    transitions = None if registry is None else registry["transitions"]
    if registry is not None and (type(active) is not dict or type(transitions) is not list):
        raise ValueError("unrecognized evolution registry state")
    gates = {}
    if registry is not None:
        policies = ledger.genesis["evolution_registry"]["reviewers"]
        governors = state.get("governors", state["validators"])
        for component, policy in policies.items():
            gates[component] = {"authority": "governor" if "governors" in state else "validator",
                                "quorum": (2 * len(governors)) // 3 + 1, "seats": len(governors),
                                "reviewer_threshold": policy["threshold"], "reviewer_suites": sorted(policy["keys"]),
                                "reviewer_policy": digest("evolution-reviewer-policy", policy)}
    restoration = {"genesis_verified": True, "round_seals": ledger.height, "state_root_verified": True}
    lineage = None
    if previous is not None and previous["chain_id"] == pins["chain_id"] and previous["height"] <= pins["height"]:
        lineage = verified.tip_at(previous["height"]) == previous["tip"]
    return {"extends_previous": lineage, "pins": pins, "protocol": ledger.genesis["protocol"],
            "profile": ledger.genesis.get("launch_profile"),
            "validators": ledger.validator_count, "quorum": ledger.quorum, "active_algorithms": list(ledger.active_algorithms),
            "compute": ledger.compute_config(), "registry_present": registry is not None,
            **({"archived_transitions": registry["archive"]["count"], "archived_lineage_root": registry["archive"]["root"]} if registry and "archive" in registry else {}),
            "active": active, "transitions": transitions, "constitution": ledger.genesis["evolution_registry"]["constitution"] if registry else None, "gates": gates,
            "recovery": restoration}


def frontier_campaign(directory, release_pin, review_pin):
    def load(name, pin):
        data = read_bounded(Path(directory) / ("evolution-frontier-" + name + ".json"), 2 * 1024 * 1024)
        if sha256(data).hexdigest() != pin:
            raise ValueError("frontier campaign file differs from its selected pin")
        return loads(data)

    release, review = load("release", release_pin), load("review", review_pin)
    if (release.get("schema") != "frontier.evolution-qualification.candidate.v1"
            or review.get("schema") != "frontier.scoped-verifier-review.v1"
            or review["timing_evidence_sha256"][0] != release["evidence_sha256"]):
        raise ValueError("frontier candidate differs from its reviewed measurement")
    reports = [load(name, pin) for name, pin in zip(("measurement", "replay"), review["timing_evidence_sha256"], strict=True)]
    candidate = release["candidate"]
    if (candidate["evidence"] != digest("evolution-evidence", {"campaign_report": release["evidence_sha256"],
                                                               "arm": "retained", "control": "direct"})
            or any(r["protocol"] != release["protocol_sha256"] for r in reports)):
        raise ValueError("frontier candidate or replay differs from the committed evidence scope")
    if (release["baseline"]["evidence"] != digest("evolution-evidence", {"campaign_report": release["evidence_sha256"],
                                                                       "arm": "whole_then_select"})
            or release["baseline"]["role"] != candidate["role"] or candidate["role"] != "verifier"):
        raise ValueError("frontier baseline and candidate must share the verifier review scope")
    cohorts = {}
    for name in ("training", "successor"):
        first, second = [r["cohorts"][name] for r in reports]
        if any(first[k] != second[k] for k in ("archive_sha256", "claims", "controls", "routes", "scheduler")):
            raise ValueError("frontier replay has different claims, controls, or decision routes")
        cohorts[name] = {"claims": len(first["claims"]), "archive": first["archive_sha256"], "trials": []}
        reuse = review["cohorts"][name]["ordinary_exact_reuse"]
        if [row["calls"] for row in reuse] != [len(first["claims"]), 0]:
            raise ValueError("conventional exact reuse differs from the declared cohort")
        cohorts[name]["ordinary_selector_calls"] = [row["calls"] for row in reuse]
        for index, cohort in enumerate((first, second)):
            totals = {}
            for arm in ("whole_then_select", "direct", "retained"):
                samples = [v for v in cohort["samples"] if v["arm"] == arm]
                result = {"observations": len(samples), "archive_bytes_read": sum(v["archive_bytes_read"] for v in samples),
                          "wall_ns_total": sum(v["wall_ns"] for v in samples)}
                recorded = review["cohorts"][name]["trials"][index][arm]
                if not samples or any(recorded[k] != v for k, v in result.items()):
                    raise ValueError("frontier review differs from measured costs")
                totals[arm] = result
            cohorts[name]["trials"].append(totals)
    return {"release": release_pin, "review": review_pin, "evidence": release["evidence_sha256"],
            "baseline": release["baseline"], "candidate": candidate, "cohorts": cohorts,
            "scope": release["mode"], "limitations": reports[0]["limitations"]}


def descriptor_matches(active, proposed):
    # The native registry indexes descriptors by role. Portable research descriptors name that role.
    fields = ("implementation", "source", "dependencies", "specification", "evidence")
    return (isinstance(active, dict) and active.get("role", proposed["role"]) == proposed["role"]
            and all(key in active and key in proposed and active[key] == proposed[key] for key in fields))


def campaign_preview(network, campaign):
    candidate, predecessor = campaign["candidate"], campaign["baseline"]
    selected = (network["active"] or {}).get("verification")
    if descriptor_matches(selected, candidate):
        status = "enrolled"
    elif descriptor_matches(selected, predecessor):
        status = "predecessor-matches"
    else:
        status = "predecessor-mismatch"
    from .evolution_constitution import review
    governance = review(network["constitution"], network["constitution"], changes=["verification"], action="ordinary")
    return {"checked_at": _timestamp(), "comparison": status, "governance": governance,
            "active": selected, "proposed": candidate, "research_review": campaign["review"],
            "component": "verification", "gate": network["gates"]["verification"],
            "network": network["pins"], "activation_authority": False}


class EvolutionConsole:
    def __init__(self, source, state, *, registry=None, campaign=None, upstream=None):
        self.source = Path(source).resolve()
        self.state = private_directory(state, "the observation directory must be private to this operator")
        self.registry = registry
        self.campaign = campaign
        self.upstream = upstream
        self.token = secrets.token_urlsafe(32)
        self.index = self.state / "observations.json"

    def _git(self, *args):
        process = run(["git", "--no-replace-objects", "-C", self.source, *args], capture_output=True, timeout=10)
        if process.returncode:
            raise ValueError("committed source is unavailable in the selected checkout")
        return process.stdout

    def _oid(self, ref):
        if ref != "HEAD" and (type(ref) is not str or not OID.fullmatch(ref)):
            raise ValueError("select HEAD or an exact commit")
        oid = self._git("rev-parse", "--verify", ref + "^{commit}").decode("ascii").strip()
        if not OID.fullmatch(oid):
            raise ValueError("unsupported commit identity")
        return oid

    def _entries(self, ref):
        paths = [path for group in COMPONENTS.values() for path in group] + list(EVIDENCE.values())
        raw = self._git("ls-tree", "-z", "-r", ref, "--", *paths)
        entries = {}
        for row in raw.split(b"\0"):
            if row:
                metadata, name = row.split(b"\t", 1)
                mode, kind, oid = metadata.decode("ascii").split()
                if kind == "blob" and mode in {"100644", "100755"}:
                    entries[name.decode("utf-8")] = oid
        return entries

    def _artifact(self, oid):
        size = int(self._git("cat-file", "-s", oid))
        if not 0 < size <= 2 * 1024 * 1024:
            raise ValueError("evidence object exceeds the supported local reader size")
        payload = self._git("cat-file", "blob", oid)
        return payload, loads(payload)

    def _imports(self, entries):
        modules = {path[:-3].replace("/", "."): group for group, paths in COMPONENTS.items() for path in paths}
        topology = {}
        for group, paths in COMPONENTS.items():
            refs = set()
            for path in paths:
                if path not in entries:
                    continue
                oid = entries[path]
                if int(self._git("cat-file", "-s", oid)) > 2 * 1024 * 1024:
                    raise ValueError("source entry point exceeds the parser size limit")
                tree = ast.parse(self._git("cat-file", "blob", oid), filename=path)
                for node in ast.walk(tree):
                    if isinstance(node, ast.Import):
                        imported = [alias.name for alias in node.names]
                    elif isinstance(node, ast.ImportFrom):
                        package = path.split("/")[:-node.level] if node.level else []
                        base = ".".join([*package, *([node.module] if node.module else [])])
                        imported = [base, *(f"{base}.{alias.name}" for alias in node.names)]
                    else:
                        continue
                    refs.update(modules[name] for name in imported if name in modules and modules[name] != group)
            topology[group] = sorted(refs)
        return topology

    def _observe(self, ref, prior_pins):
        revision = self._oid(ref)
        entries = self._entries(revision)
        evidence = {}
        for name, path in EVIDENCE.items():
            blob = entries.get(path)
            if blob:
                raw, _ = self._artifact(blob)
                evidence[name] = {"path": path, "blob": blob, "sha256": sha256(raw).hexdigest(), "bytes": len(raw)}
        return {"revision": revision, "entries": entries, "evidence": evidence, "imports": self._imports(entries),
                "network": self.registry(previous=prior_pins) if self.registry else None,
                "campaign": self.campaign() if self.campaign else None,
                "upstream": self.upstream() if self.upstream else None}

    def capture(self, ref="HEAD"):
        with private_lock(self.state / "observe.lock"):
            old = self._stored() if self.index.exists() else None
            previous = old["current"] if old else None
            prior_pins = previous["network"]["pins"] if previous and previous["network"] else None
            observation = self._observe(ref, prior_pins)
            network = observation["network"]
            pins = network["pins"] if network else None
            measured_at = _timestamp()
            if (previous and previous["revision"] == observation["revision"] and prior_pins == pins
                    and previous.get("campaign") == observation["campaign"] and previous.get("upstream") == observation["upstream"]
                    and previous["measured_at"][:10] == measured_at[:10]):
                if any(previous[k] != observation[k] for k in ("entries", "evidence", "imports")):
                    raise ValueError("existing source observation conflicts with the immutable commit")
                return old
            today = date.fromisoformat(measured_at[:10])
            observation["yesterday"] = None
            observation["extends_yesterday"] = False
            if previous:
                prior_date = date.fromisoformat(previous["measured_at"][:10])
                verified_link = network is not None and network["extends_previous"] is True
                if prior_date + timedelta(days=1) == today:
                    observation["yesterday"] = previous["receipt"]
                    observation["extends_yesterday"] = verified_link
                elif prior_date == today:
                    observation["yesterday"] = previous.get("yesterday")
                    observation["extends_yesterday"] = verified_link and previous.get("extends_yesterday") is True
            observation["measured_at"] = measured_at
            observation["prior"] = previous["receipt"] if previous else None
            observation["receipt"] = _hash(observation)
            write_json(self.state / (observation["receipt"] + ".json"), observation)
            record = {"schema": "sovereign.evolution.observations.v1", "current": observation, "previous": previous}
            write_json(self.index, record, replace=True)
            return record

    def _stored(self):
        data = read_json(self.index)
        for record in (data["current"], data["previous"]):
            if record is None:
                continue
            value = {key: item for key, item in record.items() if key != "receipt"}
            if _hash(value) != record["receipt"] or read_json(self.state / (record["receipt"] + ".json")) != record:
                raise ValueError("stored measurement fails its content commitment")
        expected = data["previous"]["receipt"] if data["previous"] else None
        if data["current"]["prior"] != expected:
            raise ValueError("recorded observations do not form the expected local lineage")
        return data

    def _verified(self, current, name):
        entry = current["evidence"].get(name)
        if entry is None or name not in EVIDENCE:
            raise ValueError("select a committed evidence record")
        path = EVIDENCE[name]
        blob = self._entries(current["revision"]).get(path)
        if (path, blob) != (entry["path"], entry["blob"]):
            raise ValueError("the evidence differs from its measured source tree")
        raw, data = self._artifact(blob)
        if len(raw) != entry["bytes"] or sha256(raw).hexdigest() != entry["sha256"]:
            raise ValueError("the evidence differs from its measured digest")
        if name == "construction":
            construction, review = data["construction"], data["candidate_review"]
            fields = ("parent_cycle", "stage_receipt", "candidate_receipt", "task_sha256")
            if any(construction[k] != review[k] for k in fields):
                raise ValueError("the review identifies a different candidate, parent, stage or task")
            preview = {"stage": construction["state"], "decision": review["decision"],
                       "parent": review["parent_cycle"], "candidate": review["candidate_receipt"],
                       "review": review["review_receipt"], "scope": review["scope"],
                       "authority": review["production_authority"], "approval": review["approval_authority"],
                       "metrics": review["result"]["metrics"]}
        elif name == "frontier":
            preview = {"sources": sorted(data["sources"]), "observations": data["snapshot"]["observations"],
                       "fresh_event": data["fresh_cryptographic_event_confirmed"],
                       "restart": data["restart"]["status"], "archive": data["snapshot"]["archive_sha256"],
                       "checked_blocks": data["legacy_blocks_checked"]}
        else:
            preview = {"results": {key: {field: row[field] for field in ("correct", "wrong", "abstained", "elapsed_ns")}
                                   for key, row in data["aggregate"].items()}}
        return {"id": name, **entry, "revision": current["revision"], "checked_at": _timestamp(), "preview": preview}

    def _native_guides(self, revision):
        paths = ("sovereign_compute/NATIVE-GUIDE.md", "docs/SOVEREIGN-WALLET-SDK.md", "docs/WALLET-FR.md")
        raw = self._git("ls-tree", "-r", "-z", revision, "--", *paths)
        guides = {}
        for row in raw.split(b"\0"):
            if not row:
                continue
            header, name = row.split(b"\t", 1)
            mode, kind, blob = header.decode("ascii").split()
            path = name.decode("utf-8")
            if path not in paths or kind != "blob" or mode != "100644":
                continue
            if int(self._git("cat-file", "-s", blob)) > 128 * 1024:
                raise ValueError("guide exceeds the supported text size")
            guides[path] = {"blob": blob, "text": self._git("cat-file", "blob", blob).decode("utf-8")}
        return guides

    def view(self):
        saved = self._stored()
        current, previous = saved["current"], saved["previous"]
        baseline = previous
        yesterday = current.get("yesterday")
        if yesterday:
            if type(yesterday) is not str or not re.fullmatch("[0-9a-f]{64}", yesterday):
                raise ValueError("invalid daily measurement commitment")
            baseline = read_json(self.state / (yesterday + ".json"))
            if (baseline["receipt"] != yesterday or _hash({k:v for k,v in baseline.items() if k != "receipt"}) != yesterday
                    or date.fromisoformat(baseline["measured_at"][:10]) + timedelta(days=1) != date.fromisoformat(current["measured_at"][:10])):
                raise ValueError("daily baseline differs from the selected measurement")
        groups = []
        for name, paths in COMPONENTS.items():
            members = [{"path": p, "blob": current["entries"].get(p)} for p in paths]
            changes = None if baseline is None else [
                p for p in paths if current["entries"].get(p) != baseline["entries"].get(p)]
            groups.append({"id": name, "members": members, "changed": changes, "imports": current["imports"][name]})
        def header(record):
            return {k: record[k] for k in ("revision", "measured_at", "receipt", "prior")} if record else None
        evidence = [self._verified(current, name) for name in current["evidence"]]
        before = baseline["network"] if baseline else None
        after = current["network"]
        delta = None
        if before and after and (current["extends_yesterday"] if yesterday else after["extends_previous"]) is True:
            delta = {"heights": [before["pins"]["height"], after["pins"]["height"]],
                     "components": [name for name in sorted((before["active"] or {}).keys() | (after["active"] or {}).keys())
                                    if (before["active"] or {}).get(name) != (after["active"] or {}).get(name)]}
        return {"schema": "sovereign.evolution.command.v1", "current": header(current), "previous": header(previous),
                "baseline": header(baseline), "daily_comparison": bool(yesterday), "head": self._oid("HEAD"), "guides": self._native_guides(current["revision"]), "components": groups, "evidence": evidence,
                "network": after, "network_delta": delta, "campaign": current.get("campaign"), "upstream": current.get("upstream"),
                "campaign_changed": baseline is not None and baseline.get("campaign") != current.get("campaign")}

    def action(self, request):
        if type(request) is not dict:
            raise ValueError("select a command center action")
        if request == {"action": "observe"}:
            self.capture()
            return self.view()
        if set(request) == {"action", "observation"} and request["action"] == "preview-campaign":
            current = self._stored()["current"]
            if request["observation"] != current["receipt"] or not self.registry or not self.campaign:
                raise ValueError("select a current research campaign and certified registry")
            network, campaign = self.registry(), self.campaign()
            if (network["pins"] != current["network"]["pins"] or campaign != current.get("campaign")
                    or not network["registry_present"]):
                raise ValueError("campaign or certified registry has changed")
            return campaign_preview(network, campaign)
        if set(request) == {"action", "observation"} and request["action"] == "verify-campaign":
            current = self._stored()["current"]
            if not self.campaign or request["observation"] != current["receipt"]:
                raise ValueError("select a current research campaign")
            evidence = self.campaign()
            if evidence != current["campaign"]:
                raise ValueError("campaign inputs changed since measurement")
            return {"checked_at": _timestamp(), "release": evidence["release"], "review": evidence["review"],
                    "candidate": evidence["candidate"], "cohorts": evidence["cohorts"], "authority": False}
        if set(request) == {"action", "observation"} and request["action"] == "replay":
            current = self._stored()["current"]
            if request["observation"] != current["receipt"] or not self.registry:
                raise ValueError("choose a current measured network before replay")
            network = self.registry()
            if network["pins"] != current["network"]["pins"]:
                raise ValueError("network evidence advanced since the selected observation")
            return {"checked_at": _timestamp(), "pins": network["pins"], **network["recovery"]}
        if set(request) == {"action", "evidence", "observation"} and request["action"] == "verify":
            current = self._stored()["current"]
            if request["observation"] != current["receipt"]:
                raise ValueError("refresh the current measurement before verifying evidence")
            return self._verified(current, request["evidence"])
        raise ValueError("unsupported research preview action")

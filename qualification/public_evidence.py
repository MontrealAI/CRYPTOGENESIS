"""File-level public export rules for release evidence produced by the named CI jobs."""
import gzip
import hashlib
from pathlib import Path, PurePosixPath
import re
import stat

from cryptogenesis.frontier_adapter import PINS
from cryptogenesis.codec import MAX_BYTES, loads


EVOLUTION_FILES = {"genesis.json", "pins.json", "prior-pins.json", "report.json", "peer-observations.json",
                   "producer-storage.json", "source.txt"} | {f"seals/{i:08d}.json" for i in range(1, 10)}
OMEGA_ASSETS_ARCHIVE = "omega-assets-certified-reference.zip"
WIDE_ECONOMY_WORKLOADS = ("hierarchy", "licence", "turnover")
SEAL_FILE = r"[0-9]{8}\.json"


def json_names(prefix, stems):
    return {prefix + name + ".json" for name in stems.split()}


def public_layout(name):
    """Return mandatory members, required repeatable series and optional reviewed paths."""
    seal = SEAL_FILE
    page = r"[0-9a-f]{96}-[0-9a-f]{96}\.json"
    if name in {"cross-host-4.zip", "cross-host-7.zip"}:
        cohort = int(name[-5])
        fixed = {"runner-private/ledger.jsonl"} | json_names("runner-private/", "policy pins summary")
        series = []
        for phase in ("register", "result"):
            fixed.update(f"exchange/{phase}/v{i}.json" for i in range(cohort))
            fixed.update(f"exchange/{phase}/w{i}.json" for i in range(3))
        fixed.update(f"exchange/witness/w{i}.json" for i in range(3))
        # Qualified governance obtains a supermajority, and the registered proposer
        # and winning quorum may differ between the independently executed cohorts.
        for phase in ("governance", "proposal-initial", "proposal-retirement", "proposal-successor",
                      "vote-initial", "vote-retirement", "vote-successor"):
            series.append(rf"exchange/{phase}/v[0-{cohort-1}]\.json")
        return fixed, series, set()
    if name in {"native-readiness-4.zip", "native-readiness-7.zip"}:
        fixed = {"commit.txt", "SHA256SUMS"}
        series = []
        for prefix in ("", "sustained/"):
            fixed |= json_names(prefix + "genesis/", "ceremony consents genesis")
            fixed |= {prefix + "ledger.jsonl", prefix + "report.json"}
            series.append(prefix + "seals/" + seal)
        return fixed, series, set()
    if name == OMEGA_ASSETS_ARCHIVE:
        fixed = {"source.txt", "usage/continuity-instrument.py"} | json_names("", "genesis manifest pins proof")
        fixed |= json_names("commerce/", "asset-proof description genesis manifest paid-proof pins plan reverted-proof scope")
        fixed |= json_names("usage/", "asset-proof execution-costs genesis licence-receipt maintenance-plan manifest "
                                      "overlap-receipt pins plan primary-receipt successor-plan successor-receipt")
        series = [prefix + pattern for prefix in ("", "commerce/", "usage/")
                  for pattern in ("seals/" + seal, "pages/" + page)]
        return fixed, series, {"usage/public-opportunity.json"}
    if name == "universal-evolution-testnet.zip":
        return EVOLUTION_FILES, [], set()
    if name == "native-account-campaign.zip":
        fixed = {"source.txt", "snapshot/manifest.json"} | json_names("", "genesis head balance-proof certification cold-replay")
        return fixed, [r"seals/[0-9]{5}\.jsonl\.gz", "snapshot/pages/" + page], {"partitioned-recovery.json"}
    if name in {"populated-continuity.zip", "populated-frontier-capture.zip"}:
        fixed = {"source.txt", "snapshot/manifest.json", "recovery-snapshot/manifest.json", "retained-rc5/frontier-capture.zip"}
        fixed |= json_names("", "genesis head balance-proof certification continuity recovery-checkpoint recovery-pin recovery-policy verification interruption")
        if name == "populated-frontier-capture.zip":
            fixed |= json_names("", "prospective-frontier frontier-interruption")
        return fixed, [r"seals/[0-9]{5}\.jsonl\.gz", "snapshot/pages/" + page, "recovery-snapshot/pages/" + page], set()
    if name == "universal-programmability.zip":
        fixed = {"source.txt"} | json_names("", "genesis head report verification tooling storage-report "
                                                "prague-reference prague-certified prague-fixtures prague-sparse")
        fixed |= json_names("storage/", "genesis pins contending-payments proof")
        fixed |= {"prague-scale/source.txt"} | json_names("prague-scale/", "genesis head checkpoints controls "
                                                        "vault-proof last-proof job-proof verification")
        return fixed, ["seals/" + seal, "storage/seals/" + seal, "prague-scale/seals/" + seal], set()
    if name in {"frontier-capture.zip", "sponsor-bound-frontier-capture.zip"}:
        fixed = {"source.txt"} | json_names("", "genesis head charter claims asset-proof refusals report verification")
        if name == "frontier-capture.zip":
            fixed |= json_names("", "assurance workbench workbench-handoff")
        fixed |= json_names("study/", "FC-D-evidence FC-I-evidence FC-C-evidence FC-S-evidence opportunity policy "
                                      "development transfer graph harness measurement quality-controls receipt "
                                      "successor-comparison transfer-index")
        fixed |= {"harness/" + path for path in PINS}
        return fixed, ["seals/" + seal, r"study/flywheel/[0-9a-f]{64}\.json"], {"harness/LICENSE", "harness/NOTICE"}
    if name == "productive-and-commercial-testnet.zip":
        fixed = {"source.txt"} | json_names("", "research commerce research-pins commerce-pins")
        fixed |= json_names("research/", "duplicate-sale-refusal genesis operations pins purchase review")
        fixed |= json_names("commerce/", "comparison genesis pins")
        for parent, artifact in (("meter", "meter"), ("peak", "meter"), ("peak", "peak")):
            fixed |= json_names(f"research/{parent}/{artifact}-", "evidence graph receipt result")
        fixed |= {"harness/" + path for path in PINS}
        series = ["research/seals/" + seal, "commerce/seals/" + seal, "commerce/direct/" + seal,
                  r"research/meter/flywheel/[0-9a-f]{64}\.json", r"research/peak/flywheel/[0-9a-f]{64}\.json"]
        return fixed, series, {"harness/LICENSE", "harness/NOTICE"}
    raise ValueError("unknown public evidence profile")


PRIVATE_MATERIAL = re.compile(
    rb'-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----|'
    rb'"(?:private_pem|private_key|secret_key|mnemonic|seed_phrase|recovery_phrase)"\s*:',
    re.IGNORECASE,
)


def _check_native_shard(archive, member):
    with archive.open(member) as compressed, gzip.GzipFile(fileobj=compressed) as stream:
        count = 0
        while line := stream.readline(MAX_BYTES + 2):
            count += 1
            if count > 256 or len(line) > MAX_BYTES + 1 or not line.endswith(b"\n") or PRIVATE_MATERIAL.search(line):
                raise ValueError("invalid record or private material in public native certificate shard")
        if not count:
            raise ValueError("empty native certificate shard")


def _check_partitioned_recovery(archive):
    receipt = loads(archive.read("partitioned-recovery.json"))
    head = loads(archive.read("head.json"))
    snapshot = loads(archive.read("snapshot/manifest.json"))
    replay = loads(archive.read("cold-replay.json"))
    metric_fields = {"slices", "import_ns", "worst_slice_ns", "mean_slice_ns", "max_object_reads_per_slice",
                     "object_reads", "object_bytes_read", "database_bytes", "wallet_proof_bytes",
                     "wallet_proof_create_and_verify_ns"}
    expected = {"schema", "head", "profile", "bits", "max_records", "root", "sections", "custody",
                "wallet_balance"} | metric_fields
    if (type(receipt) is not dict or receipt.keys() != expected
            or receipt["schema"] != "sov.native-account-partitioned-recovery.v1"
            or receipt["profile"] != "valueless, single-host checkpoint projection"
            or type(receipt["bits"]) is not int or not 0 <= receipt["bits"] <= 8
            or type(receipt["max_records"]) is not int or not 1 <= receipt["max_records"] <= 128
            or any(type(receipt[name]) is not int or receipt[name] < 0 for name in metric_fields)
            or type(receipt["root"]) is not str or not re.fullmatch("[0-9a-f]{64}", receipt["root"])):
        raise ValueError("invalid public partitioned recovery receipt")
    if (type(head) is not dict or set(head) != {"chain_id", "height", "block_id", "state_root"}
            or type(head["height"]) is not int or head["height"] < 1
            or any(type(head[k]) is not str or not re.fullmatch("[0-9a-f]{96}:[0-9a-f]{96}", head[k])
                   for k in ("chain_id", "block_id", "state_root"))
            or not head == receipt["head"] == snapshot["head"] == replay["head"]):
        raise ValueError("partitioned recovery receipt differs from its checkpoint")
    index = snapshot["index"]
    sections = {"accounts": index["count"], **index.get("compute_counts", {}),
                "commissions": index.get("commission_count", 0)}
    supply = replay["supply"]
    custody = {"accounts": int(supply["accounts"]), "contracts": int(supply["contracts"]),
               "jobs": int(supply["job_escrow"]), "evm": int(supply.get("evm_contracts", "0"))}
    if ("account_tree" not in index or receipt["sections"] != {k: n for k, n in sections.items() if n}
            or not set(receipt["sections"]) <= {"accounts", "contracts", "jobs", "grants", "receipts", "evm", "commissions"}
            or any(type(n) is not int or n <= 0 for n in receipt["sections"].values())
            or receipt["custody"] != custody or any(type(n) is not int or n < 0 for n in receipt["custody"].values())
            or sum(custody.values()) != int(supply["total"]) or index["count"] != replay["certified_accounts"]
            or type(receipt["wallet_balance"]) is not str or not re.fullmatch("[0-9]{1,19}", receipt["wallet_balance"])
            or receipt["wallet_balance"] != replay["wallet_balance"]):
        raise ValueError("partitioned recovery receipt differs from certified accounts or custody")


def verify_members(archive, name, *, require_partitioned=False, require_wide=False):
    required, series, optional = public_layout(name)
    members = archive.infolist()
    wide = name == OMEGA_ASSETS_ARCHIVE and (
        require_wide or any(member.filename.startswith("wide/") for member in members)
    )
    if wide:
        for workload in WIDE_ECONOMY_WORKLOADS:
            prefix = f"wide/{workload}/"
            required |= json_names(prefix, "accounting genesis pins")
            series.append(prefix + "seals/" + SEAL_FILE)
    patterns = [re.compile(pattern) for pattern in series]
    approved = required | optional
    seen = set()
    matched = set()
    directories = set()
    expanded = 0
    for member in members:
        path = member.filename
        if member.is_dir():
            directories.add(path[:-1])
            continue
        if path in seen or path not in approved:
            allowed = [i for i, pattern in enumerate(patterns) if pattern.fullmatch(path)]
            if path in seen or not allowed:
                raise ValueError(f"unexpected or duplicate member in public evidence: {path}")
            matched.update(allowed)
        seen.add(path)
        expanded += member.file_size
        if member.file_size > 64 * 1024**2 or expanded > 2 * 1024**3 or member.flag_bits & 1:
            raise ValueError("public evidence exceeds supported bounds or is encrypted")
        mode = stat.S_IFMT(member.external_attr >> 16)
        if mode not in (0, stat.S_IFREG):
            raise ValueError("public evidence member must be a regular file")
        if name in {"native-account-campaign.zip", "populated-continuity.zip", "populated-frontier-capture.zip"} and path.startswith("seals/"):
            _check_native_shard(archive, member)
            continue
        raw = archive.read(member)
        if path == "retained-rc5/frontier-capture.zip":
            if hashlib.sha256(raw).hexdigest() != "11950ba58dcc230bab2d20d1b5a4524ebf806cbb7eed7050442f5fbd0abb814f":
                raise ValueError("retained Frontier Capture archive differs from the immutable RC.5 release")
            continue
        if PRIVATE_MATERIAL.search(raw):
            raise ValueError(f"credential material in public evidence member: {path}")
        if path == "usage/continuity-instrument.py":
            source = Path(__file__).resolve().parents[1] / "sovereign_compute" / "continuity_schedule.py"
            if raw != source.read_bytes():
                raise ValueError("public instrument differs from the qualified source")
        if path.startswith("harness/") and path[8:] in PINS:
            if hashlib.sha256(raw).hexdigest() != PINS[path[8:]]:
                raise ValueError("public third-party source file differs from reviewed digest")
    parents = {str(parent) for file in seen for parent in PurePosixPath(file).parents}
    if not required <= seen or len(matched) != len(patterns) or not directories <= parents:
        raise ValueError("public evidence is incomplete or includes an unreviewed directory")
    if wide:
        for workload in WIDE_ECONOMY_WORKLOADS:
            prefix = f"wide/{workload}/"
            pins = loads(archive.read(prefix + "pins.json"))
            seals = sorted(path for path in seen if path.startswith(prefix + "seals/"))
            if (type(pins) is not dict or set(pins) != {"chain_id", "height", "tip", "root"}
                    or type(pins["height"]) is not int or pins["height"] != len(seals)
                    or any(path != f"{prefix}seals/{height:08d}.json"
                           for height, path in enumerate(seals, 1))):
                raise ValueError(f"public wide-economy history differs from its pinned certificate range: {workload}")
    if name == "native-account-campaign.zip":
        if "partitioned-recovery.json" in seen:
            _check_partitioned_recovery(archive)
        elif require_partitioned:
            raise ValueError("missing required partitioned recovery receipt")

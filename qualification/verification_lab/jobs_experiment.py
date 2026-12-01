"""Exercise signed local review and a pinned AGI Jobs v0 zero-cap receiver."""

from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory, TemporaryFile
from time import perf_counter_ns
from uuid import uuid4

from cryptogenesis.codec import canonical
from cryptogenesis.crypto import OpenSSLCrypto
from cryptogenesis.sovereign_pq import Sandbox, export_network_filter

from . import aggregate, disclosure, isolated, jobs

RECEIVER_REVISION = "4e51d6aee7b901e42115d44380a15caacb44e940"
RECEIVER_PREFIX = Path("integrations/alpha-agent")
RECEIVER_PINS = {
    "discovery-lab-work-request.mjs": "337fabca02ece2a25b8cc50e56fea5bf5338f2b6f18343eb4a3353a634aefec4",
    "discovery-lab-contract.mjs": "98c8de8ce2774b7650bf4ee11eeedfb0a69b75fa6d1b080ef823637d77d0ab47",
}


PREFLIGHT = """\
import json, os, sys
from pathlib import Path
os.environ['CRYPTOGENESIS_LIBSODIUM'] = '/review-libsodium.so'
from qualification.verification_lab.jobs import replay
anchor_sha, policy_sha, job_sha = sys.argv[1:]
print(json.dumps(replay(Path('.'), anchor_sha=anchor_sha, policy_sha=policy_sha, job_sha=job_sha)))
"""


def _write(folder, name, value):
    (folder / name).write_bytes(canonical(value))


def _route(jobs_source, bundle, pins):
    with TemporaryDirectory(prefix="verification-jobs-route-") as work, TemporaryFile() as network:
        root = Path(work)
        isolated._files(root, [*isolated.DETACHED, "qualification/verification_lab/jobs.py", "qualification/verification_lab/disclosure.py"])
        for name, expected in RECEIVER_PINS.items():
            with (jobs_source / RECEIVER_PREFIX / name).open("rb") as source:
                raw = source.read(256 * 1024 + 1)
            if len(raw) > 256 * 1024 or sha256(raw).hexdigest() != expected:
                raise ValueError("AGI Jobs receiver differs from the reviewed public revision")
            (root / name).write_bytes(raw)
        shutil.copyfile(isolated.HERE / "jobs_route.mjs", root / "jobs-route.mjs")
        for name in ("anchor.json", "review-policy.json", "job-docket.json"):
            shutil.copyfile(bundle / name, root / name)
        docket_sha = sha256((root / "job-docket.json").read_bytes()).hexdigest()
        replay, replay_ns = isolated._run(root, ["-c", PREFLIGHT, pins["anchor_sha"], pins["policy_sha"],
                                                 pins["job_sha"]], sodium=True, probe=True)
        _write(root, "preflight.json", {"docket_sha256": docket_sha, "result": replay})
        preflight_sha = sha256((root / "preflight.json").read_bytes()).hexdigest()
        contract_sha = sha256((isolated.HERE / "contract.json").read_bytes()).hexdigest()
        job = json.loads((root / "job-docket.json").read_bytes())["job"]
        commission = {"id": job["id"], "branch": "local-verification", "route": "jobs-agialpha"}
        _write(root, "route-context.json", {
            "pins": pins, "docketSha": docket_sha, "preflightSha": preflight_sha, "replayMs": replay_ns // 10**6 + 1,
            "payload": {"schema": "cryptogenesis.local-verification-reference.v1",
                        "job_sha256": pins["job_sha"], "docket_sha256": docket_sha},
            "bindings": {"missionId": f"capability-{uuid4()}", "revision": 0,
                         "purposeDigest": pins["job_sha"], "charterDigest": contract_sha,
                         "modelDigest": sha256((isolated.HERE / "constructor.py").read_bytes()).hexdigest(),
                         "sourceDigest": pins["anchor_sha"],
                         "evaluatorDigest": sha256((isolated.HERE / "jobs.py").read_bytes()).hexdigest()},
            "expectedCommission": commission,
            "commission": {**commission, "capBaseUnits": "0", "currency": "AGIALPHA18",
                           "status": "DRAFT_NOT_SUBMITTED"},
        })
        node = shutil.which("node")
        if node is None:
            raise ValueError("the source-pinned AGI Jobs adapter requires Node.js")
        bindings = ((Path(node).resolve(), "/jobs-node"),
                    (isolated.SODIUM.resolve(strict=True), "/review-libsodium.so"))
        export_network_filter(network.fileno())
        sandbox = Sandbox(root, network, toolchain_bindings=bindings, read_only_workspace=True)
        sandbox.probe()
        started = perf_counter_ns()
        raw = sandbox.run(".", ["/usr/bin/env", "CRYPTOGENESIS_LIBSODIUM=/review-libsodium.so",
                                 "/jobs-node", "--jitless", "/lab/jobs-route.mjs"], timeout=30)
        result = json.loads(raw)
        return {"revision": RECEIVER_REVISION, "source_pins": RECEIVER_PINS, "wall_ns": perf_counter_ns() - started,
                "preflight_replay_wall_ns": replay_ns, "preflight_sha256": preflight_sha, **result}


def exercise(jobs_source, output, anchor, queries, packet, expected):
    proof_result, time_ns = isolated.detached(anchor, queries, packet)
    if proof_result != expected:
        raise ValueError("separate reviewer disagrees with the original-source replay")
    backend = OpenSSLCrypto()
    keys = {role: backend.generate("ed25519") for role in sorted(jobs.ROLES)}
    policy = {"schema": jobs.POLICY, "disclosure": disclosure.enroll(anchor, queries),
              "reviewers": {role: key.public_key for role, key in keys.items()}}
    job = jobs.define(f"autogenesis-{uuid4().hex}", anchor, policy, queries)
    pins = {"anchor_sha": aggregate.digest(anchor), "policy_sha": aggregate.digest(policy),
            "job_sha": aggregate.digest(job)}
    docket = {"schema": jobs.DOCKET, "job": job, "packet": packet, "reviews": []}
    observations = {"detached": proof_result, "source-replay": expected}
    for role, key in keys.items():
        body = jobs.review_body(job, packet, role, observations[role])
        docket["reviews"].append({"body": body, "signature": backend.sign(key, jobs.signing_bytes(body))})

    controls = {}
    for name in ("missing", "duplicated", "substituted-packet", "positive-cap", "conflicting-signature"):
        changed = deepcopy(docket)
        if name == "missing":
            changed["reviews"].pop()
        elif name == "duplicated":
            changed["reviews"][1] = changed["reviews"][0]
        elif name == "substituted-packet":
            changed["packet"]["claims"][0][0] += 1
        elif name == "positive-cap":
            changed["job"]["cap_base_units"] = "1"
        else:
            role = changed["reviews"][0]["body"]["reviewer"]
            conflicting = {**changed["reviews"][0]["body"], "verdict": "rejected-local"}
            changed["reviews"][0] = {
                "body": conflicting, "signature": backend.sign(keys[role], jobs.signing_bytes(conflicting)),
            }
        try:
            jobs.verify_docket(anchor, policy, changed, **pins)
        except ValueError as error:
            controls[name] = {"state": "rejected", "reason": str(error)}
        else:
            raise ValueError(f"accepted adverse local Jobs control: {name}")
    output.mkdir(mode=0o700)
    for name, value in (("anchor.json", anchor), ("review-policy.json", policy), ("job-docket.json", docket),
                        ("trust-digests.json", pins)):
        _write(output, name, value)
    verified = jobs.replay(output, **pins)
    return {"docket": verified, "external_pins": pins, "controls": controls, "detached_wall_ns": time_ns,
            "receiver": _route(jobs_source, output, pins), "production_authority": False}


def main():
    """Inspect a local docket through the pinned, separately staged Jobs receiver."""
    from argparse import ArgumentParser

    parser = ArgumentParser(description=main.__doc__)
    parser.add_argument("--jobs-source", required=True, type=Path)
    parser.add_argument("--bundle", required=True, type=Path)
    parser.add_argument("--anchor-sha", required=True)
    parser.add_argument("--policy-sha", required=True)
    parser.add_argument("--job-sha", required=True)
    args = parser.parse_args()
    pins = {"anchor_sha": args.anchor_sha, "policy_sha": args.policy_sha, "job_sha": args.job_sha}
    print(json.dumps(_route(args.jobs_source, args.bundle, pins), sort_keys=True))


if __name__ == "__main__":
    main()

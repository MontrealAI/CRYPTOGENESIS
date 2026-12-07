"""Generate and independently replay a public TEST committee handoff archive."""

import argparse
import base64
import gzip
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, closing
import hashlib
from pathlib import Path
import socket
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from cryptogenesis import codec
from cryptogenesis.crypto import OpenSSLCrypto
from cryptogenesis.wallet import new_keys, read_json, sign_message, write_json

from . import committee_certification as cert
from . import validator_registry as registry

SCHEMA = "sovereign-committee-certification-test-v1"
SOURCE_FILES = ("qualification/committee_certification.py",
                "qualification/committee_certification_campaign.py",
                "qualification/validator_registry.py",
                "qualification/validator_committee_risk.py",
                "tests/test_committee_certification.py")


def _sha(label, width):
    payload = ("SOVEREIGN/TEST/COMMITTEE-CAMPAIGN/v1/" + label).encode("ascii")
    return (hashlib.sha256 if width == 32 else hashlib.sha384)(payload).digest()


def _elapsed_us(start):
    return (perf_counter_ns() - start) // 1000


def _credential_document(value):
    return cert.Credential(value["keys"][cert.SUITES[0]], value["keys"][cert.SUITES[1]],
                           bytes.fromhex(value["administrator"]), bytes.fromhex(value["infrastructure"]))


def _checkpoint_document(value):
    return cert.Checkpoint(value["height"], bytes.fromhex(value["state_root"]), bytes.fromhex(value["active"]),
                           bytes.fromhex(value["predecessor"]), bytes.fromhex(value["governors"]))


def _committee_document(committee):
    snapshot = committee.epoch.snapshot
    return {
        "epoch": committee.epoch.document(),
        "registry": snapshot.registry.hex(),
        "revision": snapshot.revision,
        "root": snapshot.root.digest.hex(),
        "count": snapshot.root.count,
        "proofs": [proof.encode().hex() for proof in committee.proofs],
        "credentials": [member.document() for member in committee.credentials],
    }


def _open_committee(value):
    epoch = value["epoch"]
    snapshot = registry.Snapshot(bytes.fromhex(value["registry"]), value["revision"],
                                 registry.Node(bytes.fromhex(value["root"]), value["count"]))
    profile = cert.Epoch(bytes.fromhex(epoch["network"]), epoch["epoch"], snapshot,
                         bytes.fromhex(epoch["seed"]), cert.Budget(**epoch["budget"]))
    size = cert.committee_size(snapshot.root.count, profile.budget)
    cert._require(type(value["proofs"]) is list and type(value["credentials"]) is list
                  and len(value["proofs"]) == len(value["credentials"]) == size,
                  "incorrect committee witness count")
    committee = cert.Committee(profile, tuple(registry.Proof.decode(bytes.fromhex(p)) for p in value["proofs"]),
                               tuple(map(_credential_document, value["credentials"])))
    cert._require(_committee_document(committee) == value, "noncanonical committee witness")
    return committee


def _certificate_document(proof):
    return {"header": proof.header.hex(), "pages": [base64.b64encode(page).decode("ascii") for page in proof.pages]}


def _open_certificate(value, authority):
    pages = value["pages"]
    quorum = authority.quorum
    count = (quorum + cert.PAGE_VOTERS - 1) // cert.PAGE_VOTERS
    cert._require(type(pages) is list and len(pages) == count, "incorrect archived certificate pages")
    for index, page in enumerate(pages):
        width = min(cert.PAGE_VOTERS, quorum - index * cert.PAGE_VOTERS) * cert.SIGNATURE_WIDTH
        cert._require(type(page) is str and len(page) == 4 * ((width + 2) // 3), "oversized archive page")
    proof = cert.Certificate(bytes.fromhex(value["header"]), tuple(base64.b64decode(page, validate=True) for page in pages))
    cert._require(_certificate_document(proof) == value, "noncanonical certificate archive")
    return proof


def _sources():
    root = Path(__file__).resolve().parent.parent
    return {name: hashlib.sha256((root / name).read_bytes()).hexdigest() for name in SOURCE_FILES}


def _send(sender, proof):
    for chunk in proof.wire():
        sender.sendall(chunk)
    sender.shutdown(socket.SHUT_WR)


def _comparison(authority, plan, role, proof, votes, backend):
    start = perf_counter_ns()
    indexes = proof.verify(authority, plan.transcript, role, backend)
    binary_us = _elapsed_us(start)
    legacy = codec.canonical({str(index): votes[index] for index in sorted(votes)})
    start = perf_counter_ns()
    decoded = codec.loads(legacy)
    for index in indexes:
        keys = authority.credentials[index].keys()
        message = cert.vote_message(plan.transcript, role, index)
        cert._require(all(backend.verify(suite, keys[suite], decoded[str(index)][suite], message)
                          for suite in cert.SUITES), "corresponding JSON vote verification failed")
    json_us = _elapsed_us(start)
    with ExitStack() as resources:
        sender, receiver = (resources.enter_context(sock) for sock in socket.socketpair())
        sender.settimeout(5)
        receiver.settimeout(5)
        reader = resources.enter_context(receiver.makefile("rb"))
        workers = resources.enter_context(ThreadPoolExecutor(max_workers=1))
        start = perf_counter_ns()
        sent = workers.submit(_send, sender, proof)
        observed = cert.verify_wire(reader, authority, plan.transcript, role, backend)
        sent.result()
        cert._require(observed == indexes and reader.read(1) == b"", "socket frame readback differs")
        socket_us = _elapsed_us(start)
    return {"role": role, "votes": len(indexes), "signature_verifications": 2 * len(indexes),
            "binary_bytes": len(proof.header) + sum(map(len, proof.pages)),
            "json_bytes": len(legacy), "gzip_binary_bytes": len(gzip.compress(proof.header + b"".join(proof.pages),
                                                                             mtime=0)),
            "gzip_json_bytes": len(gzip.compress(legacy, mtime=0)),
            "binary_verify_us": binary_us, "json_verify_us": json_us, "socket_transfer_and_verify_us": socket_us}


def run(archive_path, metrics_path):
    backend = OpenSSLCrypto()
    population = 17
    members = []
    keyrings = []
    for number in range(population + cert.GovernorSet.size + 1):
        keys = new_keys(backend, cert.SUITES)
        members.append(cert.Credential(keys[cert.SUITES[0]].public_key, keys[cert.SUITES[1]].public_key,
                                       _sha(f"admin/{number}", 32), _sha(f"infra/{number}", 32)))
        keyrings.append(keys)
    governors = cert.GovernorSet(tuple(members[-4:]))
    applications = codec.canonical({"currency": "TEST", "domains": {"trade": 700, "services": 300}, "total": 1000})
    budget = cert.Budget(2, 100, 32)
    durations = []
    with TemporaryDirectory(prefix="sovereign-certification-test-") as directory, ExitStack() as resources:
        root = Path(directory)
        materializer = resources.enter_context(closing(registry.Registry(root / "registry.db", _sha("registry", 32))))
        snapshot = materializer.apply(materializer.snapshot(), [
            (index * 20_000_003, member.identity) for index, member in enumerate(members[:population])
        ])
        by_identity = {member.identity: (member, keys) for member, keys in zip(members, keyrings, strict=True)}
        committees = []
        for number in range(3):
            if number == 1:
                snapshot = materializer.apply(snapshot, [(0, None), (registry.CAPACITY - 1, members[population].identity)])
            epoch = cert.Epoch(_sha("network", 48), number, snapshot, _sha(f"seed/{number}", 32), budget)
            ranks = registry.committee_ranks(snapshot, cert.committee_size(population, budget), number, epoch.duty, epoch.seed)
            proofs = tuple(materializer.prove_rank(snapshot, rank) for rank in ranks)
            committees.append(cert.Committee(epoch, proofs, tuple(by_identity[p.identity][0] for p in proofs)))
        initial = cert.Checkpoint(0, cert.state_commitment(applications), committees[0].digest, bytes(48), governors.digest)
        roles = set(member.identity for committee in committees for member in committee.credentials)
        journals = {identity: resources.enter_context(closing(cert.Journal(root / (identity.hex() + ".db"),
                                                                           identity, initial)))
                    for identity in roles}
        steps = []
        previous = initial
        for old, new in zip(committees[:-1], committees[1:], strict=True):
            started = perf_counter_ns()
            plan = cert.Handoff(previous, old, new, governors)
            gov_votes = {index: sign_message(backend, by_identity[member.identity][1],
                                            cert.vote_message(plan.transcript, cert.ADMISSION, index))
                         for index, member in enumerate(governors.credentials[:governors.quorum])}
            admission = cert.Certificate.assemble(governors, gov_votes)
            outgoing_votes = dict(journals[member.identity].vote(plan, cert.OUTGOING, by_identity[member.identity][1],
                                                                 backend, admission=admission)
                                  for member in old.credentials[:old.quorum])
            outgoing = cert.Certificate.assemble(old, outgoing_votes)
            incoming_votes = dict(journals[member.identity].vote(
                plan, cert.INCOMING, by_identity[member.identity][1], backend, admission=admission,
                outgoing_certificate=outgoing, state=applications) for member in new.credentials[:new.quorum])
            incoming = cert.Certificate.assemble(new, incoming_votes)
            certificate_us = _elapsed_us(started)
            evidence = (admission, outgoing, incoming)
            previous = plan.verify(*evidence, backend)
            for journal in journals.values():
                cert._require(journal.advance(plan, *evidence, backend) == previous, "validator journal divergence")
            durations.append({
                "height": previous.height, "certificate_formation_us": certificate_us,
                "shared_identities": len({member.identity for member in old.credentials}
                                         & {member.identity for member in new.credentials}),
                "certificate_measurements": [
                    _comparison(authority, plan, role, proof, votes, backend)
                    for authority, role, proof, votes in (
                        (governors, cert.ADMISSION, admission, gov_votes),
                        (old, cert.OUTGOING, outgoing, outgoing_votes),
                        (new, cert.INCOMING, incoming, incoming_votes),
                    )],
            })
            steps.append(dict(zip(("admission", "outgoing", "incoming"),
                                  map(_certificate_document, evidence), strict=True)))
        example_path = root / (next(iter(journals)).hex() + ".db")
        with closing(cert.Journal(example_path, next(iter(journals)), previous)):
            pass
        journal_bytes = sum(path.stat().st_size for path in root.glob("*.db") if path != root / "registry.db")

    archive = {"schema": SCHEMA, "sources_sha256": _sources(), "genesis": initial.document(),
               "state": applications.hex(), "governors": [member.document() for member in governors.credentials],
               "committees": list(map(_committee_document, committees)), "handoffs": steps}
    pin = initial.digest.hex()
    started = perf_counter_ns()
    recovered = verify(archive, pin, backend)
    replay_us = _elapsed_us(started)
    cert._require(recovered == previous, "keyless handoff replay divergence")
    write_json(archive_path, archive)
    report = {"schema": SCHEMA, "archive_sha256": hashlib.sha256(archive_path.read_bytes()).hexdigest(),
              "archive_bytes": archive_path.stat().st_size, "initial_pin": pin, "final_pin": recovered.digest.hex(),
              "state_root": recovered.state_root.hex(), "credential_slots": population,
              "journal_files": len(journals), "journal_bytes": journal_bytes,
              "steps": durations, "independently_administered_hosts": 0, "keyless_replay_us": replay_us,
              "native_backend": backend.version,
              "illustrative_large_population": {"population": registry.CAPACITY,
                                                "adversarial": 200_000_000_000, "draws": registry.CAPACITY,
                                                "budget_bits": 25,
                                                "committee": cert.committee_size(registry.CAPACITY,
                                                    cert.Budget(200_000_000_000, registry.CAPACITY, 25))}}
    write_json(metrics_path, report)
    return pin


def verify(archive, pin, backend):
    cert._require(archive["schema"] == SCHEMA and archive["sources_sha256"] == _sources(),
                  "incorrect campaign source binding")
    previous = _checkpoint_document(archive["genesis"])
    cert._require(previous.document() == archive["genesis"] and previous.digest.hex() == pin,
                  "wrong independent TEST checkpoint")
    cert._require(cert.state_commitment(bytes.fromhex(archive["state"])) == previous.state_root,
                  "incorrect retained state")
    cert._require(type(archive["governors"]) is list and len(archive["governors"]) == cert.GovernorSet.size,
                  "incorrect archived governor count")
    governors = cert.GovernorSet(tuple(map(_credential_document, archive["governors"])))
    cert._require(type(archive["handoffs"]) is list and 1 <= len(archive["handoffs"]) <= 4
                  and type(archive["committees"]) is list and len(archive["committees"]) == len(archive["handoffs"]) + 1,
                  "incorrect bounded archive length")
    outgoing = _open_committee(archive["committees"][0])
    for key, step in enumerate(archive["handoffs"], 1):
        incoming = _open_committee(archive["committees"][key])
        plan = cert.Handoff(previous, outgoing, incoming, governors)
        previous = plan.verify(_open_certificate(step["admission"], governors),
                               _open_certificate(step["outgoing"], outgoing),
                               _open_certificate(step["incoming"], incoming), backend)
        outgoing = incoming
    return previous


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    start = commands.add_parser("run")
    start.add_argument("archive", type=Path)
    start.add_argument("metrics", type=Path)
    check = commands.add_parser("verify")
    check.add_argument("archive", type=Path)
    check.add_argument("--pin", required=True)
    args = parser.parse_args()
    if args.command == "run":
        print(run(args.archive, args.metrics))
    else:
        print(verify(read_json(args.archive), args.pin, OpenSSLCrypto()).digest.hex())


if __name__ == "__main__":
    main()

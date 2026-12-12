"""Generate a disposable, distinctly named offline TEST chain for the export regression.

Use only artifact 16597689679's nine-role public shapes. No qualification archive
is read or repaired. No validator is started. Process, fault and timing fields
are fixture values, never performance or lifecycle evidence.
"""
from contextlib import ExitStack, closing
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from cryptogenesis import ledger, wallet
from qualification import committee_rotation_campaign as c, proof_components as proofs
from qualification.wallet_journey import SealingFixture

LABEL = "OFFLINE TEST export fixture only"
LIMIT = 335544320


def template(path):
    raw = (path / "report.json").read_bytes()
    if sha256(raw).hexdigest() != "1e23d13c9fe33429f958ade176fbd22da9fdb40bcd50103930f5ee67f3b7e7b6":
        raise ValueError("expected retained nine-role h41 public report")
    return json.loads(raw)


def generate(original, root, lib):
    model = template(original)
    public = root / "native"
    public.mkdir(parents=True)
    names = tuple(f"fixture-{n:02}" for n in range(100))
    crypto = c.ComponentCrypto(lib)
    with TemporaryDirectory(dir=root) as tmp, ExitStack() as stack:
        private = Path(tmp)
        transport = c.lab_transport(private / "tls", {r: 20000+i for i, r in enumerate(names)})
        genesis, keys, policies, evidence, records, registry = c.fixture(
            crypto, transport, names[:4], incremental_payees=True, eligibility_rules=c.election.SINGLE_POOL_COVERAGE)
        genesis["name"] = LABEL
        wallet.write_json(public / "genesis.json", genesis)
        chain = c.StandardNativeLedger(genesis, crypto)
        peers = c.Peers(public, private, chain, keys, transport, lib, stack, 100, False,
                        shared_public_proofs=True, capture_duties=True, public_proof_reservation=LIMIT)
        print("offline preflight", flush=True)
        plan, registry = c.preflight(peers, policies, evidence, records, registry, 160, 5, True, 5)
        pool = stack.enter_context(closing(c.SharedProofReservation(peers.public_pool, LIMIT)))
        stack.enter_context(c.public_retention_profile.capture(peers))
        included = set()
        for h in range(1, 520):
            parent = peers.chain
            outgoing = sorted(parent._state["validators"])
            if h <= 516:
                item = plan.intent(parent)
                if h == 197:
                    pending = plan.intent(parent, offset=2)
                    source = c.leader(outgoing, 0, h)
                    wallet.write_json(public / "handoff-intake.json", {
                        "source_role": source, "old_committee": outgoing,
                        "new_committee": sorted(item["body"]["payload"]["change"]["members"]),
                        "source_role_remains_assigned": False, "signed_test_offer": pending})
            elif h == 517:
                retired = min(n for n in names if n not in outgoing and parent._state["accounts"][c.payee(n)]["balance"])
                paid = parent._state["accounts"][c.payee(retired)]["balance"]
                change = {"kind": c.registry_governance.EXIT, "role": retired, "prior_registry": registry.summary,
                          "proof": registry.prove_role(retired), "signing_policy": policies[retired]}
                item = c.envelope(parent, change, outgoing, evidence, keys, peers.tls)
                registry = registry.retire(retired, c.member_commitment(records[retired]))
            elif h == 518:
                rotated = outgoing[0]
                prior = keys[rotated]
                keys[rotated] = wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS)
                change = {"kind": c.registry_governance.ROTATE_TEST_KEYS, "role": rotated,
                          "prior_registry": registry.summary, "proof": registry.prove_role(rotated),
                          "signing_policy": ledger.make_policy(keys[rotated].values(), version=2)}
                item = c.envelope(parent, change, outgoing, evidence, keys, peers.tls, prior_keys=prior)
            else:
                item = peers.transfer(19)
            # The outgoing roster (old policy) certifies h518. Only h519
            # may use the replacement credential for consensus.
            signers = {**keys, rotated: prior} if h == 518 else keys
            network = SealingFixture(parent, outgoing, signers)
            network.include(item)
            seal = network.seals[0]
            peers.chain = advanced = network.ledger
            if h <= 516:
                plan.check(advanced)
            if h == 192:
                initial = c.checkpoint(advanced)
            prepared = proofs.prepare({"source": "peer-sync", "seal": seal}, "seal", proofs.anchor(parent))
            proofs.publish(public / "seals" / f"{h:08}", prepared)
            pool.publish(private / "subset" / str(h), prepared)
            native = seal["native_block"]
            cert = native["certificate"]
            other = {r: wallet.sign_message(crypto, signers[r], parent.finality_message(native["body"]))
                     for r in outgoing if r not in cert}
            if 201 <= h <= 516:
                included.update(cert)
                wallet.write_json(public / "duties" / f"{h:08}.json", {
                    "height": h, "parent": parent.tip, "proposal": advanced.tip, "scheduled": outgoing,
                    "performed_outbox": other, "included": sorted(cert), "outbox_unreadable": [],
                    "without_matching_application_duty": []})
            if h % 10 == 0:
                # Store a second genuine certificate subset to exercise deduplication.
                alt = {**native, "certificate": {**dict(list(cert.items())[1:]), **other}}
                alternate = {**seal, "native_block": alt}
                assert c.verify_certified(parent, alternate).tip == advanced.tip
                pool.publish(private / "other" / str(h), proofs.prepare(
                    {"source": "peer-sync", "seal": alternate}, "seal", proofs.anchor(parent)))
            index = ((h-1) % 10 if h <= 192 else h-183 if h <= 200 else
                     18+(h-201) % 20 if h <= 516 else h-479)
            row = dict(model["blocks"][index])
            current = sorted(advanced._state["validators"])
            election = advanced._state[c.election.FIELD]
            row.update(height=h, election_epoch=election["selection_epoch"], eligible=election["registry"]["count"],
                       outgoing=outgoing, resulting=current, prevote_signers=sorted(seal["prevotes"]["signatures"]),
                       precommit_signers=sorted(seal["precommits"]["signatures"]), application_signers=sorted(cert),
                       proof_wire_bytes=prepared.wire_bytes, checkpoint=c.checkpoint(advanced))
            if "committee_changed" in row:
                row["committee_changed"] = current != outgoing
            peers.receipts.append(row)
            if h % 50 == 0:
                print("offline sealed", h, flush=True)
        final = c.checkpoint(peers.chain)
        c.witnessed_targets(public, private, crypto, initial, final)
        wallet.write_json(public / "keyless-reconstruction.json", {
            "scope": LABEL, "native_signer": False, "checkpoint": c.checkpoint(c.readback(public, final))})
        (root / "input.json").write_text(json.dumps({
            "scope": LABEL, "blocks": peers.receipts, "checkpoint": final, "permanently_exited": retired,
            "retirement_retained_paid_reward": paid, "rotated_active_role": rotated,
            "certificate_included": sorted(included), "roles": names}))
        print("sealed offline fixture", final["height"], flush=True)


if __name__ == "__main__":
    generate(*map(Path, sys.argv[1:]))

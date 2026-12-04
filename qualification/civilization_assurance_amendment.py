"""Prospectively separate the unchanged FC-S scientific reviewer from an eligible native adjudicator."""

from pathlib import Path
import sys

from cryptogenesis import codec, wallet
from qualification import civilization_assurance as authority
from qualification.unified_network import StandardCrypto
from sovereign_compute import omega_capital

SCHEMA = "sovereign.civilization.successor-role-amendment.v1"
TECHNICAL = "sovereign.civilization.successor-scientific-decision.v1"
DOMAIN = b"SOVEREIGN/civilization/technical-verdict-only/v1\x00"
PARTIES = {"worker-0", "worker-1", "reviewer-1", "reviewer-3", "arbiter"}


def install(custody, actor, purchase, original_terms, revised_terms, document):
    need = authority.require
    need(
        actor in PARTIES
        and original_terms["reviewer"] == "reviewer-1"
        and revised_terms == {**original_terms, "reviewer": "reviewer-3"},
        "amendment can change only the native reviewer of this unfunded successor",
    )
    folder = authority._role_dir(custody, actor)
    scope = wallet.read_json(folder / "scope.json")
    needed = {
        "schema",
        "purchase",
        "original_terms_sha256",
        "revised_terms_sha256",
        "original_refusal_sha256",
        "contract_sha256",
        "population_commitment",
        "stage_population_sha256",
        "technical_reviewer",
        "native_reviewer",
        "reason",
        "approved_utc",
    }
    need(
        type(document) is dict
        and needed <= set(document)
        and document["schema"] == SCHEMA
        and document["purchase"] == purchase
        and document["original_terms_sha256"] == authority.fingerprint(original_terms)
        and document["revised_terms_sha256"] == authority.fingerprint(revised_terms)
        and authority._sha(document["original_refusal_sha256"])
        and document["contract_sha256"] == scope["contract_sha256"]
        and document["population_commitment"] == scope["population_commitment"]
        and authority._sha(document["stage_population_sha256"])
        and document["technical_reviewer"] == "reviewer-1"
        and document["native_reviewer"] == "reviewer-3"
        and document["reason"]
        and document["approved_utc"],
        "amendment does not open the separately frozen original refusal, authority and unchanged contract",
    )
    genesis = wallet.read_json(Path(custody) / "genesis.json")
    need(
        codec.digest("genesis", genesis) == scope["chain_id"]
        and "financial_authority" not in genesis,
        "public role policies came from a different genesis",
    )
    from cryptogenesis.monetary_constitution import monetary_identities

    reserved = (
        monetary_identities(genesis)
        | set(genesis["validators"])
        | set(genesis["governors"])
    )
    parties = {revised_terms[k] for k in ("sponsor", "worker", "reviewer", "arbiter")}
    owners = genesis["omega_reserve"]["affiliations"]
    need(
        "reviewer-1" in reserved
        and not (parties & reserved)
        and len({owners.get(p, p) for p in parties}) == 4,
        "revised adjudicator must independently satisfy the genuine native separation rules",
    )
    authority.add_successor_scope(custody, actor, purchase, original_terms)
    record = {
        "document": document,
        "amendment_sha256": authority.fingerprint(document),
        "purchase": purchase,
        "job": omega_capital.job_id(purchase),
        "original_terms": original_terms,
        "terms": revised_terms,
        "technical_policy": genesis["accounts"]["reviewer-1"]["policy"],
        "native_policy": genesis["accounts"]["reviewer-3"]["policy"],
    }
    need(
        record["technical_policy"]["keys"] != record["native_policy"]["keys"],
        "independent signing roles require different enrolled keys",
    )
    authority._freeze(folder / "approved/successor-amendment.json", record)
    return record["amendment_sha256"]


def applicable(approved, job):
    document = approved / "successor-amendment.json"
    if document.is_file():
        value = wallet.read_json(document)
        if value["job"] == job:
            return value
    return None


def statement(record, binding, native_input):
    need = authority.require
    note = record["document"]
    terms = record["terms"]
    need(
        binding["stage"] == "FC-S"
        and binding["reviewer_address"] == note["technical_reviewer"]
        and binding["contract_sha256"] == note["contract_sha256"]
        and binding["stage_population_sha256"] == note["stage_population_sha256"]
        and binding["population_commitment"] == note["population_commitment"]
        and binding["eligible"] is native_input["approve"]
        and native_input["job"]
        == record["job"]
        == omega_capital.job_id(record["purchase"])
        and native_input["spec"] == terms["spec"],
        "scientific statement does not select the exact inherited FC-S study and sale-derived native Job",
    )
    return {
        "schema": TECHNICAL,
        "amendment_sha256": record["amendment_sha256"],
        "purchase": record["purchase"],
        "native_job": record["job"],
        "scientific_reviewer": note["technical_reviewer"],
        "native_adjudicator": note["native_reviewer"],
        "scientific_receipt_sha256": authority.fingerprint(binding),
        "funding_checkpoint_sha256": binding["funding_checkpoint_sha256"],
        "native_review_input_sha256": authority.fingerprint(native_input),
        "scientific_decision": binding["decision"],
        "eligible": binding["eligible"],
        "economic_authority": False,
        "common_administrators": 1,
    }


def verify(record, binding, native_input, envelope):
    expected = statement(record, binding, native_input)
    policy = record["technical_policy"]
    backend = StandardCrypto()
    authority.require(
        type(envelope) is dict
        and set(envelope) == {"statement", "signatures"}
        and envelope["statement"] == expected
        and set(envelope["signatures"]) == set(policy["keys"]) == authority.SUITES
        and policy["threshold"] == 2
        and all(
            backend.verify(
                suite,
                public,
                envelope["signatures"][suite],
                DOMAIN + codec.canonical(expected),
            )
            for suite, public in policy["keys"].items()
        ),
        "missing or mismatched separately enrolled scientific authorization",
    )
    return authority.fingerprint(envelope)


def approve_technical(custody, actor, binding, native_input, *, amendment_sha256):
    folder = authority._role_dir(custody, actor)
    approved = folder / "approved"
    scope = wallet.read_json(folder / "scope.json")
    record = applicable(approved, native_input["job"])
    authority.require(
        actor == "reviewer-1"
        and record
        and record["amendment_sha256"] == amendment_sha256,
        "incorrect prospective scientific authority",
    )
    authorization = {"binding": binding, "native_input": native_input}
    authority._review(
        scope, approved, native_input, authorization, actor, scientific=True
    )
    authority._freeze(approved / "scientific-intent.json", authorization)


def sign_technical(custody, actor, binding, native_input, *, amendment_sha256):
    request = {
        "actor": actor,
        "binding": binding,
        "native_input": native_input,
        "amendment_sha256": amendment_sha256,
    }
    return authority._run_role(
        custody, actor, request, "civilization_assurance_amendment", "technical_worker"
    )


def technical_worker():
    import fcntl

    try:
        req = codec.loads(sys.stdin.buffer.read(codec.MAX_BYTES + 1))
        root = Path("/role")
        approved = root / "approved"
        scope = wallet.read_json(root / "scope.json")
        record = applicable(approved, req["native_input"]["job"])
        original = wallet.read_json(approved / "scientific-intent.json")
        authority.require(
            req["actor"] == scope["actor"] == "reviewer-1"
            and record
            and req["amendment_sha256"] == record["amendment_sha256"]
            and original
            == {"binding": req["binding"], "native_input": req["native_input"]},
            "scientific signer requires its exact own immutable decision",
        )
        authority._review(
            scope,
            approved,
            req["native_input"],
            original,
            req["actor"],
            scientific=True,
        )
        authority.isolation()
        expected = statement(record, req["binding"], req["native_input"])
        path = root / "journal/scientific/FC-S.json"
        with (root / "journal/lock").open("ab") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            if path.exists():
                signed = wallet.read_json(path)
                verify(record, req["binding"], req["native_input"], signed)
            else:
                backend, keys = authority._load_role_credential()
                signed = {
                    "statement": expected,
                    "signatures": wallet.sign_message(
                        backend, keys, DOMAIN + codec.canonical(expected)
                    ),
                }
                verify(record, req["binding"], req["native_input"], signed)
                wallet.write_json(path, signed)
        result = {"signatures": signed}
    except (KeyError, TypeError, ValueError, OSError) as error:
        result = {"error": str(error)}
    sys.stdout.buffer.write(codec.canonical(result))


def receive_scientific(custody, actor, binding, native_input, envelope):
    approved = authority._role_dir(custody, actor) / "approved"
    record = applicable(approved, native_input["job"])
    authority.require(
        actor == "reviewer-3" and record,
        "scientific result was addressed to a different native adjudicator",
    )
    pin = verify(record, binding, native_input, envelope)
    authority._freeze(approved / "scientific-result.json", envelope)
    return pin

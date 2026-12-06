"""Frozen descriptor, authority and execution interfaces for discovery engines."""

from base64 import b64encode
import re

from cryptogenesis.codec import MAX_INT, canonical, digest
from cryptogenesis.research_storage import HEX, sha256
from sovereign_compute import isolated_vm, wasm_memory

SCHEMA = "sovereign.discovery-engine.v1"
AUTHORITY = "application-query-only"
ABI = "read-only-word-query.v1"
EVIDENCE = "exact-vectors.v1"
MAX_MODULE = 16 * 1024
MAX_WORDS = 128
MAX_FUEL = 100_000
MAX_QUERY_FUEL = 400_000
MAX_CALLS = 16
MAX_DEPTH = 6
MAX_BATCH = 64
MAX_VECTORS = 32
NAMESPACE = re.compile(r"[a-z][a-z0-9-]{0,30}(?:\.[a-z][a-z0-9-]{0,30}){1,3}\Z")
COMMITMENT = re.compile(r"[0-9a-f]{96}:[0-9a-f]{96}\Z")
SIGNING_DOMAIN = b"SOVEREIGN/discovery-journal/v1\x00"
ROLES = {
    "register": "registrar",
    "qualify": "reviewer",
    "admit": "operator",
    "activate": "operator",
    "suspend": "operator",
    "resume": "operator",
    "retire": "operator",
}


class DiscoveryError(ValueError):
    """The requested operation is outside the qualified application profile."""


def fields(value, names, label):
    if type(value) is not dict or value.keys() != set(names.split()):
        raise DiscoveryError(f"invalid {label} fields")


def number(value, minimum, maximum, label):
    if type(value) is not int or not minimum <= value <= maximum:
        raise DiscoveryError(f"{label} is outside its integer bounds")
    return value


def identifier(value):
    if type(value) is not str or not NAMESPACE.fullmatch(value):
        raise DiscoveryError("use a namespaced discovery identifier")
    return value


def commitment(value):
    if type(value) is not str or not COMMITMENT.fullmatch(value):
        raise DiscoveryError("expected an exact discovery commitment")
    return value


def module_pin(value):
    if type(value) is not str or not HEX.fullmatch(value):
        raise DiscoveryError("expected the SHA-256 of the exact engine module")
    return value


def descriptor_pin(descriptor):
    fields(descriptor, "schema id version purpose authority interface evidence module dependencies predecessor",
           "engine descriptor")
    if (descriptor["schema"], descriptor["authority"], descriptor["evidence"]) != (SCHEMA, AUTHORITY, EVIDENCE):
        raise DiscoveryError("unsupported descriptor, authority or evidence policy")
    identifier(descriptor["id"])
    number(descriptor["version"], 1, MAX_INT, "engine version")
    purpose = descriptor["purpose"]
    if (type(purpose) is not str or not 1 <= len(purpose) <= 240
            or any(not 32 <= ord(char) <= 126 for char in purpose) or not purpose.strip()):
        raise DiscoveryError("use a printable engine purpose")
    interface = descriptor["interface"]
    fields(interface, "abi operation words arguments fuel", "engine interface")
    if interface["abi"] != ABI:
        raise DiscoveryError("unsupported query interface")
    number(interface["operation"], 1, MAX_INT, "operation")
    number(interface["words"], 0, MAX_WORDS, "maximum input words")
    arguments = number(interface["arguments"], 0, 3, "argument count")
    number(interface["fuel"], 1, MAX_FUEL, "query fuel")
    sources = descriptor["dependencies"]
    if type(sources) is not list or len(sources) > arguments:
        raise DiscoveryError("one argument is required per exact engine dependency")
    if len(set(map(commitment, sources))) != len(sources):
        raise DiscoveryError("duplicate engine dependency")
    if descriptor["predecessor"] is not None:
        commitment(descriptor["predecessor"])
    module_pin(descriptor["module"])
    return digest("discovery-engine-descriptor-v1", descriptor)


def policy_pin(policy, crypto):
    fields(policy, "realm schema keys", "application authority policy")
    identifier(policy["realm"])
    if policy["schema"] != SCHEMA:
        raise DiscoveryError("unsupported application authority policy")
    keys = policy["keys"]
    fields(keys, "registrar reviewer operator", "authority roles")
    for key in keys.values():
        fields(key, "algorithm public_key", "role key")
        if not crypto.validate_public_key(key["algorithm"], key["public_key"]):
            raise DiscoveryError("invalid application role key")
    if len({key["public_key"] for key in keys.values()}) != len(keys):
        raise DiscoveryError("application roles require distinct keys")
    return digest("discovery-authority-policy-v1", policy)


def sign(crypto, key, policy, previous, action, detail):
    if type(action) is not str or action not in ROLES:
        raise DiscoveryError("unsupported lifecycle action")
    body = {"policy": commitment(policy), "previous": commitment(previous), "action": action, "detail": detail}
    return {"body": body, "signature": crypto.sign(key, SIGNING_DOMAIN + canonical(body))}


def event_pin(event, expected_policy, previous, policy, crypto):
    fields(event, "body signature", "signed event")
    body = event["body"]
    fields(body, "policy previous action detail", "event body")
    action = body["action"]
    if type(action) is not str or action not in ROLES:
        raise DiscoveryError("unsupported lifecycle action")
    if body["policy"] != expected_policy or body["previous"] != previous:
        raise DiscoveryError("event does not extend this exact policy and checkpoint")
    key = policy["keys"][ROLES[action]]
    if not crypto.verify(key["algorithm"], key["public_key"], event["signature"], SIGNING_DOMAIN + canonical(body)):
        raise DiscoveryError("event lacks the required role signature")
    return digest("discovery-journal-entry-v1", event)


def query(descriptor, module, words, args):
    interface = descriptor["interface"]
    if type(words) is not list or len(words) > interface["words"]:
        raise DiscoveryError("query exceeds its input word budget")
    if type(args) is not list or len(args) != interface["arguments"]:
        raise DiscoveryError("query does not supply the typed arguments")
    for value in words + args:
        number(value, 0, MAX_INT, "query word")
    if type(module) is not bytes or not 1 <= len(module) <= MAX_MODULE or sha256(module) != descriptor["module"]:
        raise DiscoveryError("engine module does not match its bounded artifact pin")
    encoded = b64encode(module).decode("ascii")
    isolated_vm.validate(encoded, strict=True, memory_profile=wasm_memory.PROFILE)
    storage = {str(index): value for index, value in enumerate(words, 1) if value}
    if words:
        storage["0"] = len(words)
    target = {"runtime": wasm_memory.COMPONENT, "module": encoded, "owner": 0, "balance": 0, "words": storage}
    effects = isolated_vm.execute({"1": target}, 1, 0, interface["operation"], args + [0] * (3 - len(args)),
                                  interface["fuel"], "", {}, readonly=True, strict=True,
                                  memory_profile=wasm_memory.PROFILE)
    result = number(effects["result"], 0, MAX_INT, "query result")
    return result, effects["fuel"]

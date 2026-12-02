"""Governed signable calls into independently pinned, read-only guest interpreters."""
from cryptogenesis.codec import MAX_INT, digest
from cryptogenesis.crypto import _decode_base64
from cryptogenesis.ledger import LedgerError, _identifier, _integer, _object

from . import isolated_vm, wasm_memory

PREFIX = "guest."
ACTION = "runtime_call"
ABI = "sovereign.read-only-word-program.v1"
MAX_MODULE_BYTES = 2048
MAX_PROGRAM_WORDS = 128


def slot(implementation):
    return _identifier(PREFIX + _identifier(implementation, "guest language version"), "guest capability slot")


def dependencies():
    return digest("portable-runtime-dependencies-v1", {
        "substrate": wasm_memory.COMPONENT, "dependencies": wasm_memory.dependencies(),
        "specification": wasm_memory.specification()})


def specification(implementation, interpreter):
    _decode_base64(interpreter, MAX_MODULE_BYTES)
    return digest("portable-runtime-specification-v1", {
        "version": implementation, "interpreter": interpreter, "abi": ABI, "word_limit": MAX_PROGRAM_WORDS,
        "effects": "read-only", "module_byte_limit": MAX_MODULE_BYTES})


def validate(component, predecessor, proposed):
    module = proposed.get("interpreter")
    if (predecessor is None or predecessor.get("implementation") != wasm_memory.COMPONENT
            or component != slot(proposed["implementation"]) or proposed["dependencies"] != dependencies()
            or proposed["specification"] != specification(proposed["implementation"], module)):
        raise LedgerError("portable interpreter differs from its slot, admitted substrate or exact code specification")
    wasm_memory.validate_descriptor(predecessor)


def validate_code(proposed):
    isolated_vm.validate(proposed["interpreter"], strict=True, memory_profile=wasm_memory.PROFILE)


def inputs(data):
    from . import native

    _object(data, {"component", "pin", "program", "call"}, "portable runtime call")
    component = _identifier(data["component"], "guest capability slot")
    if not component.startswith(PREFIX) or component == PREFIX:
        raise LedgerError("choose the exact guest language slot")
    native.commitment(data["pin"])
    program = data["program"]
    if type(program) is not list or not 1 <= len(program) <= MAX_PROGRAM_WORDS:
        raise LedgerError("guest word program exceeds its declared size")
    for word in program:
        _integer(word, -MAX_INT, MAX_INT, "program word")
    return native.invocation(data["call"])


def evaluate(state, actor, data):
    from cryptogenesis.evolution_registry import active

    operation, args, fuel = inputs(data)
    descriptor = active(state, data["component"])
    if descriptor is None or data["pin"] != digest("evolution-capability-v1", descriptor):
        raise LedgerError("guest interpreter is not admitted at the exact signed descriptor")
    # The only supplied state is the bounded word program. Host writes, events,
    # external calls and payments are denied by the existing isolated query boundary.
    words = {str(i): value for i, value in enumerate(data["program"], 1) if value}
    words["0"] = len(data["program"])
    target = {"runtime": wasm_memory.COMPONENT, "module": descriptor["interpreter"],
              "owner": 0, "balance": 0, "words": words}
    wasm_memory.validate_descriptor(active(state, "wasm") or {})
    caller = state["accounts"][actor]["compute_id"]
    effects = isolated_vm.execute({"1": target}, 1, caller, operation, args, fuel, "", {},
                                  readonly=True, strict=True, memory_profile=wasm_memory.PROFILE)
    if effects["payments"] or effects["events"] or effects["words"] != {"1": words}:
        raise LedgerError("isolated read-only interpreter returned unexpected effects")
    if effects["result"] < 0:
        from .runtime import ExecutionFailure
        raise ExecutionFailure("guest language declined the program or arguments")
    return effects["result"], effects["fuel"]


def receipt(data):
    return {"component": data["component"], "pin": data["pin"],
            "program": digest("portable-runtime-program-v1", data["program"])}


def validate_receipt(state, value):
    from cryptogenesis.evolution_registry import active
    from . import native

    _object(value, {"component", "pin", "program"}, "portable receipt")
    component = _identifier(value["component"], "portable slot")
    native.commitment(value["program"])
    desc = active(state, component)
    if (not component.startswith(PREFIX) or desc is None or value["pin"] != digest("evolution-capability-v1", desc)):
        raise LedgerError("portable receipt differs from the admitted immutable interpreter")

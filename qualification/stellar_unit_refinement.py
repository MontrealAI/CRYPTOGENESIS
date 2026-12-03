"""Exact representation qualification over a public synthetic integer interface."""
import ctypes
from ctypes.util import find_library
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
from shutil import which
import subprocess

from cryptogenesis.codec import MAX_INT


SCALES = range(19)
QUERIES = ("range_and_overflow_guard", "up_roundtrip", "down_roundtrip", "fraction_unrepresentable",
           "injectivity", "aggregate_up", "aggregate_down")
CATEGORIES = ("accounts", "treasury", "frontier_reserve", "contribution_pool", "escrow",
              "contracts", "domain_allocation", "outstanding_settlement", "fees")
TEMPLATE = Path(__file__).with_name("formal") / "StellarUnitRefinement.smt2"


def units(value, old_scale, new_scale):
    if type(value) is not int or not 0 <= value <= MAX_INT:
        raise ValueError("quantity outside the public integer wire range")
    if any(type(s) is not int or s not in SCALES for s in (old_scale, new_scale)):
        raise ValueError("unsupported synthetic representation scale")
    factor = 10 ** abs(new_scale - old_scale)
    if new_scale >= old_scale:
        if value > MAX_INT // factor:
            raise ValueError("refined result exceeds the integer wire range")
        return value * factor
    quotient, remainder = divmod(value, factor)
    if remainder:
        raise ValueError("fractional result cannot be encoded exactly")
    return quotient


def validate(condition, message):
    if not condition:
        raise ValueError(message)


def accepted(value, old, new):
    try:
        return units(value, old, new)
    except ValueError:
        return None


def solver(script, engine):
    if engine == "cvc5":
        import cvc5

        instance = cvc5.Solver()
        instance.setOption("incremental", "true")
        parser = cvc5.InputParser(instance)
        parser.setStringInput(cvc5.InputLanguage.SMT_LIB_2_6, script.decode("ascii"), "StellarUnitRefinement.smt2")
        output = []
        while True:
            command = parser.nextCommand()
            if command.isNull():
                return "".join(output)
            output.append(command.invoke(instance, parser.getSymbolManager()))
    validate(engine == "z3", "unknown SMT solver")

    binary = which("z3")
    if binary:
        out = subprocess.run([binary, "-in", "-smt2"], input=script, capture_output=True, timeout=30, check=True)
        validate(not out.stderr.strip(), "unexpected Z3 diagnostic")
        return out.stdout.decode("ascii")
    path = find_library("z3")
    validate(path, "install Z3 or the Z3 shared library")
    lib = ctypes.CDLL(path)
    ptr = ctypes.c_void_p
    for name, result, arguments in (("Z3_mk_config", ptr, []), ("Z3_mk_context", ptr, [ptr]),
                                    ("Z3_eval_smtlib2_string", ctypes.c_char_p, [ptr, ctypes.c_char_p]),
                                    ("Z3_del_context", None, [ptr]), ("Z3_del_config", None, [ptr])):
        fn = getattr(lib, name)
        fn.restype, fn.argtypes = result, arguments
    config = lib.Z3_mk_config()
    context = lib.Z3_mk_context(config)
    try:
        return lib.Z3_eval_smtlib2_string(context, script).decode("ascii")
    finally:
        lib.Z3_del_context(context)
        lib.Z3_del_config(config)


def qualify(engine="z3"):
    validate(MAX_INT == 2**63 - 1, "the wire envelope moved beyond this frozen qualification")
    template = TEMPLATE.read_text("ascii")
    results = {}
    valid_count = refused_count = roundtrips = portfolio_checks = 0
    for exponent in SCALES:
        ratio = 10 ** exponent
        script = template.replace("@M@", str(MAX_INT)).replace("@F@", str(ratio)).encode("ascii")
        answers = solver(script, engine).splitlines()
        validate(answers == ["unsat"] * len(QUERIES), f"formal result differs for decimal ratio {ratio}: {answers}")
        results[str(exponent)] = dict(zip(QUERIES, answers))
    for old in SCALES:
        for new in SCALES:
            factor = 10 ** abs(old - new)
            cutoff = MAX_INT // factor
            around = {MAX_INT, MAX_INT - 1, cutoff - 1, cutoff, cutoff + 1, factor - 1, factor, factor + 1,
                      cutoff * factor - 1, cutoff * factor, cutoff * factor + 1}
            for value in sorted(set(range(256)) | {a for a in around if 0 <= a <= MAX_INT}):
                rational = Fraction(value, 10**old) * 10**new
                wanted = rational.numerator if rational.denominator == 1 and rational <= MAX_INT else None
                actual = accepted(value, old, new)
                validate(actual == wanted, "independent rational oracle disagrees with integer conversion")
                if actual is None:
                    refused_count += 1
                else:
                    validate(units(actual, new, old) == value, "a synthetic holding changed on round trip")
                    valid_count += 1
                    roundtrips += 1
            amounts = {category: (factor if new < old else 1) for category in CATEGORIES}
            converted = {key: units(v, old, new) for key, v in amounts.items()}
            validate(sum(converted.values()) == units(sum(amounts.values()), old, new)
                     and {k: units(v, new, old) for k, v in converted.items()} == amounts,
                     "individual owner and custody-category balances differ")
            portfolio_checks += 1
    for invalid in ((True, 0, 0), (1.5, 0, 0), ("1", 0, 0), (-1, 0, 0), (MAX_INT + 1, 0, 0),
                    (1, True, 0), (1, -1, 0), (1, 0, 19)):
        validate(accepted(*invalid) is None, "invalid wire value or scale was admitted")
    validate(accepted(1, 1, 0) is None and accepted(MAX_INT, 0, 1) is None,
             "fraction or overflow adverse case was admitted")
    return {"wire_bits": 63, "decimal_scale_pairs": len(SCALES) ** 2, "distinct_ratios": len(results),
            "smt_template_sha256": sha256(TEMPLATE.read_bytes()).hexdigest(),
            "universal_queries": len(QUERIES) * len(results), "smt_results": results,
            "rational_oracle_accepted": valid_count, "rational_oracle_refused": refused_count,
            "roundtrips": roundtrips, "owner_category_portfolios": portfolio_checks, "categories": list(CATEGORIES),
            "adverse_controls": {"one_tenth_in_whole_units": "refused", "wire_max_times_ten": "refused",
                                 "malformed_wire_or_scale_cases": 8}}

"""Time the reservation check on synthetic valid rows, excluding execution and block certification."""

from json import dumps
from statistics import median
from time import perf_counter_ns

from cryptogenesis import application_storage, state_pages


def median_ns(operation):
    operation()
    samples = []
    for _ in range(9):
        start = perf_counter_ns()
        operation()
        samples.append(perf_counter_ns() - start)
    return int(median(samples))


def measure(count):
    row = {"nonce": 1, "balance": 0, "code": "6001600055",
           "storage": {f"{n:064x}": f"{n + 1:064x}" for n in range(4)}}
    records = {f"{n + 1:040x}": row.copy() for n in range(count)}
    storage = {"profile": application_storage.PROFILE, "pages": count,
               "reserved_bytes": count * state_pages.EVM_RECORD_RESERVE}
    compute = {"contracts": {}, "jobs": {}, "grants": {}, "receipts": {},
               "evm": records, "storage": storage}
    state = {"accounts": {}, "compute": compute}
    manifest = state_pages.index(state)
    if manifest["compute_counts"]["evm"] != count or len(manifest["pages"]) != count:
        raise ValueError("baseline did not index the requested population")
    return {"evm_rows": count, "full_index_pages": len(manifest["pages"]),
            "full_index_median_ns": median_ns(lambda: state_pages.index(state)),
            "count_check_median_ns": median_ns(lambda: state_pages.check_application_reservation(compute))}


if __name__ == "__main__":
    print(dumps({"schema": "sovereign.prague-reservation-cost.v1",
                 "scope": "in-memory reservation check only", "repetitions": 9,
                 "measurements": [measure(count) for count in (1, 16, 64, 128)]}))

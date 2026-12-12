"""Attribute complete, simultaneous duty samples without assuming per-signer linearity."""
from math import isfinite


def split(samples, live, window):
    start, stop = window["start_utc_ms"], window["end_utc_ms"]
    rows = (s for s in live if window["start_after_height"] < s["height"] <= window["end_height"])
    first_row = next(rows, None)
    if first_row is None or start >= stop:
        raise ValueError("missing duty interval")
    operators = {key: data["pid"] for key, data in first_row["runtimes"].items()}
    signers = set(operators.values())
    if (len(signers) != len(operators) or sorted(operators) != window["common_synchronized"]
            or any({key: data["pid"] for key, data in r["runtimes"].items()} != operators for r in rows)):
        raise ValueError("operator processes must match the common duty window")
    count = 0
    first = last = peak = None
    for sample in samples:
        if not start <= sample["observed_at_ms"] <= stop:
            continue
        processes = {p["pid"]: p for p in sample["processes"]}
        if (len(processes) != len(sample["processes"]) or not signers < processes.keys()
                or any(type(p["pss_kib"]) is not int or p["pss_kib"] <= 0 or p["disk_io"] is None
                       or not isfinite(p["cpu_seconds_to_date"]) for p in processes.values())):
            raise ValueError("incomplete simultaneous resource counters")
        frame = (sample["observed_at_ms"], processes, sample["loopback"]["rx_bytes"],
                 sum(p["pss_kib"] for p in processes.values()))
        if last:
            if last[0] >= frame[0] or frame[2] < last[2] or processes.keys() != last[1].keys():
                raise ValueError("time, loopback counter or process set changed unexpectedly")
            for pid, p in processes.items():
                old = last[1][pid]
                if (p["start_ticks"] != old["start_ticks"] or p["cpu_seconds_to_date"] < old["cpu_seconds_to_date"]
                        or p["disk_io"]["write_bytes"] < old["disk_io"]["write_bytes"]):
                    raise ValueError("process restart or counter regression")
        if first is None:
            first = frame
        if peak is None or frame[3] > peak[3]:
            peak = frame
        last = frame
        count += 1
    if count < 2:
        raise ValueError("insufficient common duty resource samples")

    def cost(pids):
        def total(frame, value):
            return sum(value(frame[1][pid]) for pid in pids)
        def delta(value):
            return total(last, value) - total(first, value)
        return {"processes": len(pids), "pss_kib_at_combined_peak": total(peak, lambda p: p["pss_kib"]),
                "sampled_cpu_seconds": round(delta(lambda p: p["cpu_seconds_to_date"]), 6),
                "sampled_write_bytes": delta(lambda p: p["disk_io"]["write_bytes"])}

    return {"scope": "TEST common duty samples only. Operator includes consensus, storage and signing.",
            "samples": count, "first_ms": first[0], "last_ms": last[0], "peak_ms": peak[0],
            "peak_sampled_pss_kib": peak[3], "loopback_rx_bytes": last[2] - first[2],
            "operators": cost(signers), "driver_and_launcher": cost(peak[1].keys() - signers)}

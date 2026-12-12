"""Standalone offline comparison of local JSON handling only, no validator starts.

Run with the same installed interpreter in separate processes, once for each mode.
Neither the generated records nor the timings can be consumed by the stage verifier.
"""
from hashlib import sha256
import json
from pathlib import Path
import resource
import sys
from tempfile import TemporaryDirectory
from time import perf_counter, process_time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"scripts/scale_test"))
from exact_history import HistoryWriter, encode, read
from exact_ladder import geometry


def data(n, end):
    for h in range(1,end+1):
        current = min(n, 4+h//2)
        yield dict(height=h, after=dict(
            balances={f"payee-seat-{i}":0 for i in range(current)},
            validator_payees={f"seat-{i}":f"payee-seat-{i}" for i in range(current)}),
            balance_changes={f"payee-seat-{i}":0 for i in range(current)})


def compare(mode, n=256):
    if mode not in ('materialized', 'streamed'):
        raise ValueError("unknown measurement")
    end=geometry(n)['terminal']
    meta=dict(terminal=dict(height=end), scope="JSON test only")
    elapsed, cpu = perf_counter(),process_time()
    with TemporaryDirectory() as tmp:
        path = Path(tmp)/"history"
        if mode == 'materialized':
            history = dict(meta,transitions=list(data(n,end)))
            path.write_bytes(encode(history)+b'\n')
            del history
            restored = json.loads(path.read_bytes())
        else:
            with path.open('wb') as stream:
                writer = HistoryWriter(stream,meta)
                for row in data(n,end):
                    writer.append(row)
                writer.finish()
            restored = read(path,end)
        checksum=sha256(encode(meta))
        for row, original in zip(restored['transitions'],data(n,end),strict=True):
            if row != original:
                raise ValueError("changed row")
            checksum.update(encode(row))
        return dict(mode=mode,scope=meta["scope"],rows=end,content=checksum.hexdigest(),
                    bytes=path.stat().st_size,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                    cpu_s=round(process_time()-cpu,4),elapsed_s=round(perf_counter()-elapsed,4))


if __name__ == '__main__':
    print(json.dumps(compare(sys.argv[1]),sort_keys=True))

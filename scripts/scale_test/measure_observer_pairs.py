"""Local differential packing costs only. No chain execution or duty credit."""
from contextlib import nullcontext
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import process_time_ns, monotonic_ns
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fast_public
import observer_pairs as opt
import public_segments
import rotation_readback
from exact_ladder import require
from ladder_index import digest

PIN = "022e142335776467784495d3f7536f08f000004b79ab684dc77b10af6bee3723"
PINS = ("97ca366c2bf1a7760f1d80643591f22c91f8ac2ec7d642ce3355e910c6d33258",
        "5cbe2baf531f52e06e26338562b9cfd67e3b08270f984151bcd9abb39e1148c7",
        "b63fb21e924b0380742a339c7dae94eab7121ae902f3c84e05ceb6cc2984d70a")


def blocks(groups):
    part = 0
    for file, pin in zip(groups, PINS, strict=True):
        require(digest(file) == pin, "wrong public group")
        with ZipFile(file) as archive:
            for name in sorted(archive.namelist()):
                if name.startswith("data-"):
                    require(name == f"data-{part:08d}.bin", "wrong segment order")
                    part += 1
                    with archive.open(name) as stream:
                        while data := stream.read(1 << 20):
                            yield data
    require(part == 45, "missing group data")


def selected(root, groups):
    raw = (root/"inventory.json").read_bytes()
    index = public_segments.entries(raw, PIN)
    pieces = iter(blocks(groups))
    pending = b""
    result = {}
    for path, (size, pin) in [("inventory.json", (len(raw), PIN)), *index.items()]:
        keep = path.startswith("stage-250/native/seals/") and 497 <= int(path.split("/")[3]) <= 706
        h = sha256()
        out = bytearray()
        while size:
            if not pending:
                pending = next(pieces)
            piece, pending = pending[:size], pending[size:]
            h.update(piece)
            size -= len(piece)
            if keep:
                out.extend(piece)
        require(h.hexdigest() == pin, "wrong inventory member")
        if keep:
            result[path] = bytes(out)
    require(not pending and next(pieces,None) is None, "extra data")
    return result


def run(root, groups):
    require(sys.flags.isolated and __debug__, "isolated TEST only")
    rotation_readback.install(root)
    files = selected(root, groups)
    parts = opt.parts
    native = fast_public.compile_local()
    rows = []
    with fast_public.installed(native):
        for height in range(497,707):
            base = f"stage-250/native/seals/{height:08d}/"
            raw = files[base+"manifest.json"]
            anchor = json.loads(raw)["anchor"]
            require(anchor["height"] == height and raw.endswith(b"\n"), "wrong height")
            def page(key, size):
                return files[base+"parts/"+key+".bin"]
            record = parts.reconstruct(raw[:-1], page, "seal", anchor)
            record = dict(source="peer-sync", seal=record["seal"])
            timings = []
            expected = None
            for arm in ("ABBA" if height%2 else "BAAB"):
                wall, cpu = monotonic_ns(), process_time_ns()
                with (opt.installed() if arm=="B" else nullcontext()), (opt.packet() if arm=="B" else nullcontext()):
                    first = parts.prepare(record,"seal",anchor)
                    second = parts.prepare(record,"seal",anchor)
                timings.append([arm,process_time_ns()-cpu,monotonic_ns()-wall])
                if expected is None:
                    expected = first
                require(first == second == expected, "proof changed")
                require(parts.canonical(first.manifest) == parts.canonical(second.manifest) == parts.canonical(expected.manifest), "manifest bytes changed")
                require(all(page(k,len(v)) == v for k,v in first.pages.items()), "different page")
            rows.append(dict(height=height, manifest=sha256(parts.canonical(first.manifest)).hexdigest(),
                             pages=sorted(first.pages), samples=timings))
    return dict(inventory=PIN, groups=PINS, dispatch=False, qualification_credit=False,
                source={p:digest(HERE/p) for p in ("observer_pairs.py","measure_observer_pairs.py","fast_public.py","public_json.c")},
                rows=rows)


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1]),list(map(Path,sys.argv[2:]))),sort_keys=True,separators=(",",":")))

"""Project the pinned EEST archive into bounded, zero-value bare calls."""
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from hashlib import file_digest, sha256
from pathlib import Path
from subprocess import check_output
import json
import tarfile

from cryptogenesis.codec import canonical
from qualification.prague.differential import run as ref
from qualification.prague.differential.verify_published import ARCHIVE
from sovereign_compute import evm, forks

HERE = Path(__file__).parent
HARD = frozenset({
    "ce7c86456e2c43f84b25b1c550e5ac295d0f9ff35677210a1ca8f79664af597e",
    "6dbe59d88f4db743e1d47867bb45ee201d9a0399a7ab6d9bf8999daa54c47ef7",
    "3446fd840c3462c80969d3a9312b65bada511bc14f288915f525fda8059e7cf6",
})


def digest(value):
    return sha256(canonical(value)).hexdigest()


def project(v):
    tx = v["transaction"]
    address = tx["to"]
    world = v["pre"]
    post, = v["post"]["Prague"]
    if (len(world) != 2 or address not in world or world[address]["code"] == "0x"
            or len(world[address]["code"]) > 49154 or int(world[address]["balance"], 16) >= 2**52
            or int(tx["value"][0], 16) != 0 or len(tx["data"][0]) > 65538
            or "gasPrice" not in tx or "accessLists" in tx or post.get("expectException")):
        return None
    if post["indexes"] != dict(gas=0, data=0, value=0):
        raise ValueError("unexpected fixture index")
    a = world[address]
    storage = {f"{int(k,16):064x}": f"{int(val,16):064x}" for k,val in a["storage"].items() if int(val,16)}
    record = dict(balance=int(a["balance"],16), nonce=int(a["nonce"],16), code=a["code"][2:], storage=storage)
    return ref.request(1, [10000], [0], {address[2:]:record},
                       dict(to=address[2:], gas=2000000, value=0, data=tx["data"][0][2:]))


def cases(path):
    with path.open("rb") as f:
        if file_digest(f, "sha256").hexdigest() != ARCHIVE:
            raise ValueError("wrong EEST archive")
    items = {}
    with tarfile.open(path, "r|gz") as t:
        for entry in t:
            if not entry.name.startswith("fixtures/state_tests/") or not entry.name.endswith(".json"):
                continue
            for name, fixture in json.load(t.extractfile(entry)).items():
                if "Prague" in fixture["post"] and (query := project(fixture)):
                    items[name] = query
    if len(items) != 1391:
        raise ValueError("incomplete case partition")
    return items


def run(profile, q):
    world = q["evm"]
    if q["accounts"] != ref.request(1, [10000], [0], {}, {})["accounts"]:
        raise ValueError("unexpected projection")
    lookup = world | {evm.native_address(1): {"balance":10000, "nonce":0}}
    request = {k:v for k,v in q.items() if k not in ("accounts","evm")}
    result, _ = forks._exchange(profile, request, lookup.get)
    if result.get("receipt",{}).get("outcome") == "success":
        records = dict(world)
        for address, row in result["records"].items():
            if row is None:
                del records[address]
            else:
                records[address] = row
        result["records"] = records
        result["balances"] = {str(int(k[-16:],16)):v for k,v in result["balances"].items()}
    return result


def compare(archive, profile, full, offset):
    items = cases(archive)
    names = sorted(k for k,q in items.items() if digest(q) in HARD or "/eip3651_" in k)
    if len(names) != 11 or not HARD <= {digest(items[k]) for k in names}:
        raise ValueError("missing regression cases")
    if full:
        names.extend(sorted(items.keys()-set(names)))
    seen = {}
    for i in range(offset,len(names),16):
        batch = names[i:i+16]
        queries = [items[k] for k in batch]
        results = json.loads(check_output(["node", HERE/"oracle.mjs"], input=canonical(queries), timeout=240))
        # Do not stack CPU-heavy precompiles on a single qualification host.
        with ThreadPoolExecutor(1 if i == 0 else 2) as pool:
            pending = {}
            for q in queries:
                h = digest(q)
                if h not in seen and h not in pending:
                    pending[h] = pool.submit(run,profile,q)
            for k,q,b in zip(batch,queries,results,strict=True):
                h = digest(q)
                if h not in seen:
                    seen[h] = pending[h].result()
                a = seen[h]
                if "/eip3651_" in k:
                    if int(a["records"][q["message"]["to"]]["storage"]["0"*64],16) != 100:
                        raise ValueError("wrong beneficiary access gas")
                yield dict(case=k, input=h, native=digest(a), ethereumjs=digest(b), match=a==b)


if __name__ == "__main__":
    cli = ArgumentParser()
    cli.add_argument("archive",type=Path)
    cli.add_argument("--osaka",action="store_true")
    cli.add_argument("--full",action="store_true")
    cli.add_argument("--start", type=int, default=0, help="emit only the suffix after N previously recorded cases")
    args = cli.parse_args()
    if args.start and (not args.full or not 0 < args.start < 1391):
        cli.error("invalid suffix")
    if args.osaka and args.full:
        cli.error("the full projection is Prague only")
    profile = forks.OSAKA if args.osaka else forks.WARM
    passed = True
    for row in compare(args.archive,profile,args.full,args.start):
        print(json.dumps(dict(profile=profile,**row),sort_keys=True),flush=True)
        passed &= row["match"]
    if not passed:
        raise SystemExit("reference differences")

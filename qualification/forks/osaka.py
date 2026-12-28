"""Run registered Osaka cases against the sparse worker, Geth and EthereumJS."""
from argparse import ArgumentParser
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from qualification.osaka_candidate import compare as ref
from sovereign_compute import forks


def compare(executable):
    cfg = json.loads((ref.HERE/"contract.json").read_bytes())
    if (ref.fingerprint(executable) != cfg["geth"]["sha256"]
            or ref.fingerprint(ref.HERE/"package-lock.json") != cfg["ethereumjs"]["lock_sha256"]
            or json.loads((ref.HERE/"node_modules/@ethereumjs/vm/package.json").read_bytes())["version"]
            != cfg["ethereumjs"]["vm"]):
        raise ValueError("reference versions changed")
    cases = ref.fixtures(ref.HERE/"p256-entry-fixture.json")
    if list(cases) != cfg["cases"]:
        raise ValueError("case set changed")
    batch = [{"name": name, "request": request, "addresses": sorted({ref.ORIGIN, *request["accounts"],
              *([request["message"]["to"]] if "to" in request["message"] else [])}), "slots":[ref.ZERO]}
             for name,request in cases.items()]
    js = ref.client_run(["node",str(ref.HERE/"reference.mjs")],data=batch)
    js.check_returncode()
    expected = json.loads(js.stdout)
    with TemporaryDirectory() as tmp:
        for name,test in cases.items():
            message = test["message"]
            query = dict(chain="0000000000000001"+"00"*24, tip=ref.ZERO, actor=1, height=1,
                         static=test["static"], message=message)
            lookup = test["accounts"] | {ref.ORIGIN:test["sender"]}
            result,_ = forks._exchange(forks.OSAKA,query,lookup.get)
            records = test["accounts"] | result["records"]
            records[ref.ORIGIN] = dict(test["sender"], code="", storage={}, nonce=1)
            candidate = dict(receipt=result["receipt"],accounts=records)
            geth,_ = ref.geth(executable,test,Path(tmp))
            if (ref.projection(result["receipt"]) != geth or not ref.matches_ethereumjs(candidate,expected[name])
                    or result["balances"]):
                raise ValueError(f"unexpected result for {name}: {candidate} {geth} {expected[name]}")
            yield dict(name=name, native=candidate, geth=geth, ethereumjs=expected[name])


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("geth",type=Path)
    print(json.dumps(list(compare(parser.parse_args().geth.resolve())),indent=2))

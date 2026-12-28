"""Check the exact case partition and join disjoint result files without masking failures."""
from argparse import ArgumentParser
from pathlib import Path
import json
from .vectors import cases, digest, forks


def verify(archive, reports):
    expected = {k:digest(q) for k,q in cases(archive).items()}
    seen = set()
    output = {}
    for report in reports:
        with report.open() as stream:
            for line in stream:
                item = json.loads(line)
                name = item["case"]
                key = item["input"]
                if (item["profile"] != forks.WARM or name in seen or expected.get(name) != key
                        or item["match"] is not True or item["native"] != item["ethereumjs"]
                        or len(bytes.fromhex(item["native"])) != 32
                        or output.setdefault(key,item["native"]) != item["native"]):
                    raise ValueError(name)
                seen.add(name)
    if seen != expected.keys() or len(output) != 1238:
        raise ValueError("incomplete Prague partition")
    return {"profile":forks.WARM, "cases":len(seen), "distinct_inputs":len(output)}


if __name__ == "__main__":
    cli = ArgumentParser()
    cli.add_argument("archive",type=Path)
    cli.add_argument("reports",type=Path,nargs="+")
    args = cli.parse_args()
    print(json.dumps(verify(args.archive,args.reports)))

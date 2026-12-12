"""Turn raw read-only GitHub job artifacts into auditable per-seed public records."""
from pathlib import Path, PurePosixPath
from zipfile import ZipFile
import argparse
import json
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
import sustained_audit as audit
from sustained_compare import check, encode, pin, SEPARATE


def collect(source, ledger, rep):
    hosts, packets = [], {}
    for arm in range(3):
        key=f"{rep}{arm}"
        filename=source/f"standalone-{key}.zip"
        expected=ledger[key]
        check(pin(filename.read_bytes())==expected["transport"],"transport mismatch")
        folder=f"{'GHI'[rep]}-{arm+2}"
        with ZipFile(filename) as z:
            check(len(z.namelist())==11 and not z.testzip(),"damaged transport bundle")
            members={}
            for name in z.namelist():
                path=PurePosixPath(name)
                label=path.name
                check(label not in members and (label=="machine.json" or path.parent.name==folder),"wrong arm")
                members[label]=z.read(name)
        host=audit.read(members.pop("machine.json"))
        check(host["arm"]==arm and host["repeat"]==rep and host["source"]==SEPARATE
              and host["run"]=="49001982460","misbound host")
        check(pin(encode({k:pin(v) for k,v in members.items()}))==expected["inventory"],"job inventory mismatch")
        hosts.append(host)
        packets.update({folder+"/"+k:v for k,v in members.items()})
    packets["machine.json"]=encode(dict(repeat=rep,source=SEPARATE,hosts=hosts))
    return audit.archive(audit.report(packets,rep,False))


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("source",type=Path)
    cli.add_argument("inventory",type=Path)
    cli.add_argument("dest",type=Path)
    args=cli.parse_args()
    inventory=json.loads(args.inventory.read_bytes())
    args.dest.mkdir()
    manifest=[]
    for rep,seed in enumerate("GHI"):
        raw=collect(args.source,inventory,rep)
        (args.dest/(seed+".zip")).write_bytes(raw)
        manifest.append(f"{pin(raw)}  {seed}.zip\n")
    (args.dest/"SHA256SUMS").write_text("".join(manifest))
    print("".join(manifest),end="")


if __name__=="__main__":
    main()

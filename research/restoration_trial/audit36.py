"""Compare private replay inputs with the two pinned distributions. Never attest adoption."""
import hashlib
import json
from pathlib import Path
import sys
from zipfile import ZipFile

from bind32 import need
from bind36 import qualify, PIN

BASE = "785925266c7e47f359e506531ecd0d9a6faed6cf8995e5cb2e149cbc4dd3ceaa"


def audit(root, archive):
    matrix = {}
    target = qualify(archive, PIN, matrix)
    need(json.loads((root/"target").read_bytes()) == target and
         json.loads((root/"matrix.json").read_bytes()) == dict(matrix,pins=target), "matrix")
    builds, origins = {}, {}
    for mode, histories in (("review",["public","queue","native","carry"]),("forward",["history","conflict"])):
        wheel, = (root/mode).glob("*.whl")
        site = root/mode/"site"
        with ZipFile(wheel) as z:
            names = z.namelist()
            need(len(names) == len(set(names)), "repeated member")
            for name in names:
                path = site/name
                if name.endswith(".dist-info/RECORD"):
                    continue  # installer regenerates this file
                need(path.is_file() and not path.is_symlink() and path.read_bytes() == z.read(name), name)
            for package in ("cryptogenesis","qualification","sovereign_compute"):
                need(all(p.relative_to(site).as_posix() in names for p in (site/package).rglob("*")
                         if p.is_file()), "extra application file")
        profile = "isolated" if mode == "review" else "forward"
        hosts = set()
        for folder in histories:
            raw = (root/folder/"origin").read_bytes()
            g = json.loads(raw)
            cfg = g["opening_continuity"]
            plan = cfg["panel_recovery"]["restoration"]
            need(plan["pins"] == dict(target,distribution=BASE) and
                 plan["profile"] == f"sovereign.r36.{profile}.test.1" and
                 "R3.6" in g["name"] and g["native_asset"] == dict(symbol="TEST",decimals=9), "binding")
            hosts.add(cfg["admission_host"])
            origins[folder] = hashlib.sha256(raw).hexdigest()
        host, = hosts
        builds[mode] = dict(wheel=wheel.name, sha256=hashlib.sha256(wheel.read_bytes()).hexdigest(),
                            installed_host=host, compared_members=len(names)-1)
    need(len(set(origins.values())) == 6 and builds["review"]["installed_host"] !=
         builds["forward"]["installed_host"], "separation")
    cold, hot = (json.loads((root/name).read_bytes()) for name in ("cold.json","carry.json"))
    need(all(cold[k] == hot[k] for k in ("origin","tip")), "carry replay")
    return dict(base=BASE,builds=builds,genesis_file_sha256=origins,edition=PIN,authority="none",
                field="unverified",adoption="unsigned",disposition="HOLD")


if __name__ == "__main__":
    print(json.dumps(audit(*map(Path,sys.argv[1:])),indent=2))

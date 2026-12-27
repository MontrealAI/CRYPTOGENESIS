"""Two-process TEST history recovery. No private material, custody restore or network."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
ARCHIVE = Path("disposable-public-history.json")


def need(ok, label):
    if not ok:
        raise AssertionError(label)


def saved_reader(f, channel, lab, mode, previous=None, rollback=None):
    # Only pass actual native replay results and canonical content links.
    # The file persists between otherwise independent Node.js invocations.
    import community_public_render as render
    site = Path(os.environ["FIXTURE_RUNTIME"]).parent
    raw = (site/"verify.js").read_bytes()
    from hashlib import sha256
    need(sha256(raw).hexdigest()=="cbe7f9f46f4f5d1060e971c5b3e07770a73a2bc58754cd63344af3032d59e7f3",
         "unexpected compatibility reader")
    source = render.revise_reader(raw.decode())
    payload = channel.fetch()
    replay = f.port.Reader(f.port.decode_parts(payload), lab.reader_pins())
    entry = channel.publisher.entry
    objects = channel.publisher.objects
    link = entry["cid"]
    chunks = []
    for h in range(entry["height"],0,-1):
        need(channel.pub.raw_cid(objects[link])==link, "content mismatch")
        item = channel.pub.parse(objects[link])
        need(item["height"]==h, "height mismatch")
        for key in ("seals", "checkpoints", "receipts"):
            need(item[key]==channel.pub.raw_cid(payload[key][h-1].encode()),"object mismatch")
        chunks.insert(0,dict(item,link=link))
        link = item["previous"]
    need(link is None,"missing parent")
    view = dict(latest=lab.reader_pins(),rows=replay.rows,chunks=chunks,
                payload=dict(checkpoints=payload["checkpoints"]))
    packet = dict(source=source,view=dict(view,rollback=rollback),record=lab.floor,
                  previous=previous,mode=mode)
    subprocess.run(["node",str(HERE/"check_saved_history.mjs")],check=True,timeout=30,
                   input=json.dumps(packet).encode())
    return view


def produce(f, build):
    from check_build import EXPECTED
    from build_candidate import names, read
    overlay = build / "overlay"
    manifest = json.loads(read(build / "candidate.json", EXPECTED))
    need(manifest["live"] is False and manifest["signing"] is False and
         names(overlay) == set(manifest["files"]), "inactive build scope")
    for name, digest in manifest["files"].items():
        read(overlay / name, digest)
    sys.path.insert(0, str(overlay))
    import community_publication as pub
    need(Path(pub.__file__) == overlay / "community_publication.py", "publication source")

    lab = f.Lab()
    old = lab.payload()
    initial = lab.reader_pins()
    from feed_lab import Channel
    channel = Channel(pub, lab, old, Path.cwd())
    floor = lab.renew()
    channel.publish()
    data = f.port.decode_parts(old)
    block = data["seals"][-1]["native_block"]
    ids = [f.port.transaction_id(item) for item in block["body"]["transactions"]]
    cp = f.port.loads(lab.payload()["checkpoints"][-1])
    fresh = pub.renewed_receipts(lab.head, data["checkpoints"][-1], cp, block, ids,
                                old["receipts"][-1].encode(), int(time.time()), profile=lab._profile)
    need(initial["head"] != floor["head"] and initial["tip"] == floor["tip"] and
         f.wire(fresh) != old["receipts"][-1], "H5 renewal")

    keys = f.fresh()
    body = lab._registration(f.port.policy(keys), 25)
    request = dict(body=body, proof=f.wallet.sign_message(f.c, keys, f.ledger.proof_message(body)))
    from tip_renewal import renew_fixture
    five = saved_reader(f, channel, lab, "start")
    grant = channel.post("grant", f.wire(request))
    saved_reader(f, channel, lab, "advance", five["chunks"][-1]["link"])
    register = renew_fixture(lab,channel)
    saved_reader(f, channel, lab, "renew", register["old"])
    need(register["txid"]==grant, "renewed grant identity")
    tx = lab.head.transaction("transfer", lab.visitor, dict(to=lab.recipient, fee=9, amount=7))
    payment = channel.post("pay", f.wire(f.signed(keys, tx)))
    prior = saved_reader(f, channel, lab, "advance", register["new"])
    transfer = renew_fixture(lab,channel)
    saved_reader(f, channel, lab, "renew", transfer["old"])
    saved_reader(f, channel, lab, "reload", transfer["new"], prior)
    need(transfer["txid"]==payment, "renewed payment identity")
    public = channel.fetch()
    channel.close()
    need(public["receipts"][4] == f.wire(fresh), "published proof differs from native proof")
    # No cached rows, balances, signer objects or pins in the replay input.
    with ARCHIVE.open("x", encoding="ascii") as out:
        json.dump({key: public[key] for key in ("profile", "seals", "receipts", "checkpoints")}, out)
        out.flush()
        os.fsync(out.fileno())
    return dict(head=lab.reader_pins(), floor=floor, visitor=lab.visitor, recipient=lab.recipient,
                ids=[*ids, grant, payment], state=lab.head.state_commitment(),
                extensions=[register,transfer],
                proofs=[f.port.digest(f.port.loads(s)[0]) for s in public["receipts"][4:]])


def replay(f, expected):
    # A fresh process never constructs Lab. Rebuild every row from public objects.
    data = f.port.decode_parts(json.loads(ARCHIVE.read_bytes()))
    reader = f.port.Reader(data, expected["head"])
    rows = reader.rows
    need(len(rows) == 7 and len(data["receipts"]) == 7 and
         reader.current.state_commitment() == expected["state"], "recovered head")
    f.history.authenticate(data["policy"], expected["head"]["pin"], data["checkpoints"][-1],
                           at_unix=int(time.time()), minimum_height=7, backend=f.c)
    need(all(sum(account[0] for account in r["accounts"].values()) == 10000 for r in rows),
         "supply drift")
    floor = expected["floor"]
    need(rows[4]["receipt"]["block_hash"] == floor["tip"] and
         f.port.digest(data["checkpoints"][4]) == floor["head"], "renewed H5")
    for row, txid, proof in zip(rows[4:], expected["ids"], expected["proofs"], strict=True):
        need(row["ids"] == [txid] and row["settlements"] == [proof], "receipt continuity")
    for height,ext in enumerate(expected["extensions"],6):
        row = rows[height-1]
        need(ext["height"]==height and ext["old"]!=ext["new"] and ext["txid"]==row["ids"][0] and
             ext["prior_digest"]!=ext["digest"]==row["settlements"][0],"wrong renewed receipt")
    owner, dest = expected["visitor"], expected["recipient"]
    grant, pay = (seal["native_block"]["body"]["transactions"][0]["body"] for seal in data["seals"][5:])
    need(grant["kind"] == "sponsor_account" and grant["actor"] == "sponsor" and
         grant["payload"]["account"] == owner and grant["payload"]["amount"] == 25 and
         grant["payload"]["fee"] == 14 and rows[5]["accounts"] ==
         {**rows[4]["accounts"], owner: [25, 0], "sponsor": [9532, 3], "fees": [69, 0]}, "H6 grant")
    need(pay["kind"] == "transfer" and pay["actor"] == owner and
         pay["payload"] == dict(to=dest, amount=7, fee=9) and rows[6]["accounts"] ==
         {**rows[5]["accounts"], owner: [9, 1], dest: [114, 0], "fees": [78, 0]}, "H7 payment")


def main(build, site):
    env = {"PATH": os.environ["PATH"], "FIXTURE_RUNTIME": str(site / "runtime")}
    if "CRYPTOGENESIS_BUNDLED_LIBCRYPTO" in os.environ:
        env["CRYPTOGENESIS_BUNDLED_LIBCRYPTO"] = os.environ["CRYPTOGENESIS_BUNDLED_LIBCRYPTO"]
    with tempfile.TemporaryDirectory() as work:
        # Preserve public commitments via a separate pipe, independent of the history file.
        cmd = [sys.executable, "-ISB", str(Path(__file__).resolve())]
        pins = subprocess.run([*cmd, "--produce", str(build)], check=True, timeout=300,
                              cwd=work, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE).stdout
        subprocess.run([*cmd, "--replay"], check=True, timeout=300, cwd=work, env=env, input=pins)
    print("PASS six separate JS reads of verified native rows, final rollback refused")
    print("PASS disposable published feed H5-H7, one relay call per operation, STOP, cold H7 replay after producer exit, renewed H5/H6/H7, H6 grant 25+14,"
          " H7 payment 7+9, same three proofs and 10000 TEST")


if __name__ == "__main__":
    os.umask(0o077)
    if sys.argv[1:] == ["--replay"] or (len(sys.argv) == 3 and sys.argv[1] == "--produce"):
        sys.path.insert(0, str(HERE))
        import lab_ledger as fixture
        if sys.argv[1] == "--produce":
            print(json.dumps(produce(fixture, Path(sys.argv[2]))))
        else:
            replay(fixture, json.load(sys.stdin))
    elif len(sys.argv) == 3:
        main(*(Path(p).resolve(strict=True) for p in sys.argv[1:]))
    else:
        raise SystemExit("usage: check_renewed_cold.py BUILD SITE")

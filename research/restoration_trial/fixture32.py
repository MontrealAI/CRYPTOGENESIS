"""Entirely invented structural test data. No actual review documents or keys."""
import csv
import io
import json
from pathlib import Path
import sys
from zipfile import ZipFile, ZipInfo

from bind32 import qualify, sha


def table(fields, rows):
    stream = io.StringIO()
    writer = csv.writer(stream)
    writer.writerow(fields.split())
    writer.writerows(rows)
    return stream.getvalue().encode()


def archive(files):
    stream = io.BytesIO()
    with ZipFile(stream, "w") as z:
        for name, data in sorted(files.items()):
            z.writestr(ZipInfo(name), data)
        z.writestr(ZipInfo("SHA256SUMS.txt"), "".join(
            f"{sha(data)}  {name}\n" for name, data in sorted(files.items())))
    return stream.getvalue()


def fixture():
    prior, current, book = {}, {}, []
    for prefix, name, ids, extra in [
        ("01", "Constitution", [f"1.{n}" for n in range(1, 118)], ["3.5", "5.5"]),
        ("02", "Dynasty-Charter", [f"D3.{n}" for n in range(1, 55)], ["D5.8"])
    ]:
        file = f"{prefix}-{name}-R3.2.md"
        def body(i, value):
            return f"### {i} Test\n\n{value}\n\n"
        prior[f"source/{prefix}-{name}-R3.md"] = "".join(body(i, "old") for i in ids).encode()
        text = ""
        for i in ids + extra:
            value = "new" if i in extra + ["D3.6"] else "old"
            text += body(i, value)
            book.append([i, "Test", file, sha(value.encode()), "HOLD"])
        current[file] = text.encode()
    minimum, earlier, rows = [], [], []
    q = "## Q10 · Test\n\n"
    a = "".join(f"## A{i} · Test\n\nData\n\n" for i in range(1, 18))
    for schedule, prefix, count in [("Q10", "Q10/", 29), ("Q11", "R3.1/F", 11), ("Q12", "R32-", 12)]:
        for n in range(1, count+1):
            case = f"{prefix}{n:02}"
            rows.append([case, schedule, "Test", "ref", "do", "HOLD"])
            if schedule == "Q10":
                minimum.append([n, "Test", "do", "ref"])
                q += "**Test**  do  Review links: ref\n\n"
            elif schedule == "Q11":
                earlier.append([case[-3:], "Test", "prior" if n == 6 else "do", "ref"])
                a += f"| F{n:02} · Test | do | ref | HOLD |\n"
            else:
                q += f"### {case} · Test\n\ndo\n\nReferences: ref.\n\n"
    current["03-Adoption-and-Assurance-R3.2.md"] = a.encode()
    current["04-TESTNET-Supplement-R3.2.md"] = q.encode()
    source = dict(schema="constitution-omega-review-source/1", edition="8.8.8-R3.2",
                  status="unsigned proposed review", exact_source_sha256={k: sha(v) for k, v in current.items()})
    current["R3.2-source-commitments.json"] = json.dumps(source, sort_keys=True).encode()
    current["R3.2-consolidated-clause-register.csv"] = table(
        "clause title source canonical_body_sha256 disposition", book)
    current["R3.2-unified-acceptance-register.csv"] = table(
        "case_id schedule subject references minimum_demonstration disposition", rows)
    current["R3.2-README.md"] = current["R3.2-revision-record.md"] = b"test"
    prior["source/R2-minimum-cases-original.csv"] = table("case gate minimum proposed_references", minimum)
    prior["source/R3-additional-acceptance.csv"] = table("case subject minimum_demonstration references", earlier)
    for name in ("R2-clause-register-original.csv", "R3-amendment-record.md", "R3-clause-crosswalk.csv",
                 "R3.1-scope-reconciliation.md"):
        prior["source/" + name] = b"test"
    files = {"source/" + k: v for k, v in current.items()}
    files.update({k.replace("source/", "source/historical-"): v for k, v in prior.items()
                  if k.startswith("source/R")})
    files["R3.1-original-review.zip"] = archive(prior)
    files["R3.1-user-supplied.pdf"] = files["Constitution-Omega-v8.8.8-R3.2.pdf"] = b"synthetic"
    return files


if __name__ == "__main__":
    path = Path(sys.argv[1])
    files = fixture()
    raw = archive(files)
    def refuse(data, expected):
        path.write_bytes(data)
        try:
            qualify(path, expected)
        except ValueError:
            return
        raise RuntimeError("unexpected admission")
    refuse(files["R3.1-original-review.zip"], sha(raw))
    for suffix, before, after in [
        ("commitments.json", b"8.8.8-R3.2", b"8.8.8-R3.1"),
        ("clause-register.csv", b"1.1,", b"1.2,"),
        ("acceptance-register.csv", b"R32-12", b"R32-11"),
        ("acceptance-register.csv", b"HOLD", b"PASS"),
        ("Assurance-R3.2.md", b"A17", b"A16"),
    ]:
        name, = [n for n in files if n.endswith(suffix) and "historical-" not in n]
        changed = dict(files)
        changed[name] = files[name].replace(before, after, 1)
        if name.endswith(".md"):
            key = "source/R3.2-source-commitments.json"
            changed[key] = files[key].replace(sha(files[name]).encode(), sha(changed[name]).encode())
        data = archive(changed)
        refuse(data, sha(data))
    path.write_bytes(raw)
    qualify(path, sha(raw))
    print(sha(raw))

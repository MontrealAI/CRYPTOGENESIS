"""Local unsigned TEST review. The expected archive digest must come from outside the ZIP."""
import csv
import io
import json
from pathlib import Path
import re
import sys
from zipfile import ZipFile

from bind import pair, sha


def need(ok, label):
    if not ok:
        raise ValueError(label)


def rows(data):
    return list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))


def clauses(data):
    return re.findall(r"^### (D?\d+\.\d+) +([^\n]+)\n(.*?)(?=^##|\Z)", data.decode(), re.M | re.S)


def inventory(raw, expected):
    need(sha(raw) == expected, "archive digest")
    with ZipFile(io.BytesIO(raw)) as z:
        names = z.namelist()
        need(len(names) == len(set(names)) == 19 and "SHA256SUMS.txt" in names, "inventory")
        need(sum(i.file_size for i in z.infolist()) < 16 * 1024**2, "review size")
        manifest = z.read("SHA256SUMS.txt")
        lines = manifest.decode().splitlines()
        hashes = {n: h for h, n in (line.split("  ", 1) for line in lines)}
        need(len(lines) == len(hashes) == 18 and set(hashes) == set(names) - {"SHA256SUMS.txt"}, "manifest")
        data = {n: z.read(n) for n in hashes}
        need(all(sha(data[n]) == h for n, h in hashes.items()), "member digest")
        return data, manifest


def qualify(package, expected):
    data, manifest = inventory(package.read_bytes(), expected)
    def src(name):
        return data["source/" + name]
    names = ["01-Constitution-R3.2.md", "02-Dynasty-Charter-R3.2.md",
             "03-Adoption-and-Assurance-R3.2.md", "04-TESTNET-Supplement-R3.2.md"]
    commitment = src("R3.2-source-commitments.json")
    spec = json.loads(commitment)
    need((spec["schema"], spec["edition"], spec["status"]) ==
         ("constitution-omega-review-source/1", "8.8.8-R3.2", "unsigned proposed review"), "edition")
    need(spec["exact_source_sha256"] == {n: sha(src(n)) for n in names}, "source commitments")
    constitution, charter, assurance, supplement = map(src, names)
    book = src("R3.2-consolidated-clause-register.csv")
    register = src("R3.2-unified-acceptance-register.csv")
    minimum = src("historical-R2-minimum-cases-original.csv")
    previous = data["R3.1-original-review.zip"]
    with ZipFile(io.BytesIO(previous)) as old:
        prior = {i: b.strip() for n in old.namelist() if n.startswith(("source/01-", "source/02-"))
                 for i, _, b in clauses(old.read(n))}
        for n, b in data.items():
            if n.startswith("source/historical-"):
                need(b == old.read(n.replace("historical-", "")), "historical record")
    need(len(prior) == 171, "prior clauses")
    parsed = [(i, title, n, b.strip()) for n in names[:2] for i, title, b in clauses(src(n))]
    actual = {i: b for i, _, _, b in parsed}
    need(len(actual) == len(parsed) == 174 and set(actual) == set(prior) | {"3.5", "5.5", "D5.8"},
         "clause identifiers")
    need([i for i in prior if actual[i] != prior[i]] == ["D3.6"], "predecessor changes")
    for row, (i, title, n, b) in zip(rows(book), parsed, strict=True):
        need((row["clause"], row["title"], row["source"], row["canonical_body_sha256"]) ==
             (i, title, n, sha(b.encode())) and row["disposition"] == "HOLD", "clause " + i)
    a, q = assurance.decode(), supplement.decode()
    sections = re.findall(r"^## (A\d+) · ([^\n]+)\n(.*?)(?=^## |\Z)", a, re.M | re.S)
    need([s[0] for s in sections] == [f"A{i}" for i in range(1, 18)]
         and all(b.strip() for _, _, b in sections), "schedules")
    cases = rows(register)
    ids = [f"Q10/{i:02}" for i in range(1, 30)] + [f"R3.1/F{i:02}" for i in range(1, 12)]
    ids += [f"R32-{i:02}" for i in range(1, 13)]
    need([r["case_id"] for r in cases] == ids, "case identifiers")
    originals = rows(minimum) + rows(src("historical-R3-additional-acceptance.csv"))
    need(len(originals) == 40, "prior cases")
    for j, row in enumerate(cases):
        i = ids[j]
        subject, test, refs = (row[k] for k in ("subject", "minimum_demonstration", "references"))
        need(row["disposition"] == "HOLD" and row["schedule"] == ("Q10" if j < 29 else "Q11" if j < 40 else "Q12")
             and all((subject, test, refs)) and not any(list(row.values())[6:]), "decision " + i)
        if j < 40:
            old = originals[j]
            if i == "R3.1/F06":  # Scope clarification. Check the current text against A11 below.
                need(test != old["minimum_demonstration"], "F06 scope revision")
                old = dict(old, minimum_demonstration=test)
            need((subject, test, refs) == (old.get("gate", old.get("subject")),
                 old.get("minimum", old.get("minimum_demonstration")), old.get("proposed_references", old.get("references"))),
                 "inherited " + i)
        if j < 29:
            need(f"**{subject}**  {test}  Review links: {refs}" in q, i)
        elif j < 40:
            if i == "R3.1/F11":  # A11 qualifies this historical label more precisely.
                subject = subject.replace("R3 ", "R3.1 ")
            need(f"| {i.split('/')[-1]} · {subject} | {test} | {refs} |" in a, i)
        else:
            need(f"### {i} · {subject}\n\n{test}\n\nReferences: {refs}." in q, i)
    return dict(package=expected, pdf=sha(data["Constitution-Omega-v8.8.8-R3.2.pdf"]),
                constitution=pair(constitution), charter=pair(charter), assurance=pair(assurance),
                supplement=sha(supplement), register=sha(book), cases=sha(register), minimum=sha(minimum),
                scope=sha(src("historical-R3.1-scope-reconciliation.md")), manifest=sha(manifest),
                sources=sha(commitment), predecessor=sha(previous),
                schedules=sha(json.dumps(sections, separators=(",", ":")).encode()))


if __name__ == "__main__":
    print(json.dumps(qualify(Path(sys.argv[1]), sys.argv[2]), sort_keys=True, indent=2))

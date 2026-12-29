"""Shared private review checks from R3.4 onward. No document content in the pins."""
import io
import json
from pathlib import Path
import re
import sys
from zipfile import ZipFile

from bind import pair, sha
from bind32 import clauses, need, rows


def inventory(raw, expected, count=17):
    need(sha(raw) == expected, "archive digest")
    with ZipFile(io.BytesIO(raw)) as z:
        names = z.namelist()
        need(len(names) == len(set(names)) == count and "SHA256SUMS.txt" in names, "inventory")
        need(sum(i.file_size for i in z.infolist()) < 16 * 1024**2, "review size")
        manifest = z.read("SHA256SUMS.txt")
        lines = manifest.decode().splitlines()
        hashes = {n: h for h, n in (line.split("  ", 1) for line in lines)}
        need(len(lines) == len(hashes) == count - 1 and set(hashes) == set(names) - {"SHA256SUMS.txt"}, "manifest")
        data = {n: z.read(n) for n in hashes}
        need(all(sha(data[n]) == h for n, h in hashes.items()), "member digest")
        return data, manifest


def qualify(package, expected):
    return inspect_review(package, expected, False)


def inspect_review(package, expected, latest, matrix=None, r36=False, r37=False, r38=False,
                   r310=False, r311=False):
    edition, old_version = ("R3.5", "R3.4") if latest else ("R3.4", "R3.3")
    if r36:
        edition, old_version = "R3.6", "R3.5"
    if r37:
        edition, old_version = "R3.7", "R3.6"
    if r38:
        edition, old_version = "R3.8", "R3.7"
    if r310:
        edition, old_version = "R3.10", "R3.8"
    if r311:
        edition, old_version = "R3.11", "R3.10"
    aurarchy = r310 or r311
    data, manifest = inventory(package.read_bytes(), expected, 18 if r36 or aurarchy else 17)

    def src(name):
        need("source/" + name in data, "edition or missing source")
        return data["source/" + name]

    names = [f"01-Constitution-{edition}.md", f"02-Dynasty-Charter-{edition}.md",
             f"03-Adoption-and-Assurance-{edition}.md", f"04-TESTNET-Supplement-{edition}.md"]
    commitment = src(f"{edition}-source-commitments.json")
    spec = json.loads(commitment)
    need((spec["schema"], spec["edition"], spec["status"]) ==
         ("constitution-omega-review-source/1", f"8.8.8-{edition}", "unsigned proposed review"), "edition")
    need(spec["exact_source_sha256"] == {n: sha(src(n)) for n in names}, "source commitments")
    constitution, charter, assurance, supplement = map(src, names)
    book = src(f"{edition}-consolidated-clause-register.csv")
    register = src(f"{edition}-unified-acceptance-register.csv")
    minimum = src(f"historical-{old_version}-unified-acceptance-register.csv")
    previous = data[f"{old_version}-original-review.zip"]
    need(sha(previous) == spec["predecessor_zip_sha256"], "predecessor")
    inventory(previous, spec["predecessor_zip_sha256"], 18 if r37 or r311 else 17)
    with ZipFile(io.BytesIO(previous)) as old:
        prior = {i: b.strip() for n in old.namelist() if n.startswith(("source/01-", "source/02-"))
                 for i, _, b in clauses(old.read(n))}
        for n, b in data.items():
            if n.startswith("source/historical-"):
                need(b == old.read(n.replace("historical-", "")), "historical record")
    prior_count = {"R3.3": 178, "R3.4": 183, "R3.5": 186, "R3.6": 190, "R3.7": 195, "R3.8": 199, "R3.10": 203}
    need(len(prior) == prior_count[old_version], "prior clauses")
    parsed = [(i, title, n, b.strip()) for n in names[:2] for i, title, b in clauses(src(n))]
    actual = {i: b for i, _, _, b in parsed}
    additions = {"8.5", "16.5", "19.9"} if latest else {"5.6", "6.6", "12.6", "15.7", "19.8"}
    if r36:
        additions = {"3.6", "6.7", "12.7", "17.7"}
        need(sha(data["Encyclopedia-Edition-5-reference.pdf"]) ==
             spec["encyclopedia_reference_sha256"], "reference")
    if r37:
        additions = {"7.11", "8.6", "9.15", "9.16", "9.17"}
    if r38:
        additions = {"7.12", "8.7", "17.8", "21.5"}
    if aurarchy:
        need(register.startswith(minimum), "inherited case bytes")
    if r310:
        additions = {"8.8", "8.9", "8.10", "17.9"}
        need(sha(data["AURARCHY-Omega-EN-reference.pdf"]) ==
             spec["aurarchy_reference_sha256"], "design reference")
    if r311:
        additions = {"8.11", "16.6"}
        need(sha(data["AURARCHY-expanded-user-proposal.txt"]) ==
             spec["aurarchy_expanded_reference_sha256"], "expanded design reference")
    need(len(actual) == len(parsed) == len(prior) + len(additions) and set(actual) == set(prior) | additions,
         "clause identifiers")
    need([i for i in prior if actual[i] != prior[i]] == (["3.5"] if r38 else "3.5 7.2 8.1 9.1 9.2 9.3 9.4 12.2 12.6 13.2 17.3 17.6 21.3".split() if r37 else [] if latest else ["3.5"]), "predecessor changes")
    for row, (i, title, n, b) in zip(rows(book), parsed, strict=True):
        need((row["clause"], row["title"], row["source"], row["canonical_body_sha256"]) ==
             (i, title, n, sha(b.encode())) and row["disposition"] == "HOLD", "clause " + i)
    a, q = assurance.decode(), supplement.decode()
    sections = re.findall(r"^## (A\d+) · ([^\n]+)\n(.*?)(?=^## |\Z)", a, re.M | re.S)
    schedules = {"R3.4": 23, "R3.5": 25, "R3.6": 26, "R3.7": 27, "R3.8": 28, "R3.10": 29, "R3.11": 30}
    need([s[0] for s in sections] == [f"A{i}" for i in range(1, schedules[edition]+1)]
         and all(b.strip() for _, _, b in sections), "schedules")
    cases = rows(register)
    ids = [f"Q10/{i:02}" for i in range(1, 30)] + [f"R3.1/F{i:02}" for i in range(1, 12)]
    ids += [f"R32-{i:02}" for i in range(1, 13)]
    ids += [f"R33-{i:02}" for i in range(1, 9)] + [f"R34-{i:02}" for i in range(1, 13)]
    for successor in list(schedules)[1:list(schedules).index(edition)+1]:
        ids += [f"{successor.replace('.', '')}-{i:02}" for i in range(1, 9)]
    need([r["case_id"] for r in cases] == ids, "case identifiers")
    need(cases[:60 if not latest else -8] == rows(minimum), "inherited cases")
    for j, row in enumerate(cases):
        i = ids[j]
        subject, test, refs = (row[k] for k in ("subject", "minimum_demonstration", "references"))
        group = 10 + sum(j >= k for k in (29, 40, 52, 60, 72, 80, 88, 96, 104, 112))
        need(row["disposition"] == "HOLD" and row["schedule"] == f"Q{group}"
             and all((subject, test, refs)) and not any(list(row.values())[6:]), "decision " + i)
        if j < 29:
            need(f"**{subject}**  {test}  Review links: {refs}" in q, i)
        elif j < 40:
            if i == "R3.1/F11":  # A11 qualifies this historical label more precisely.
                subject = subject.replace("R3 ", "R3.1 ")
            need(f"| {i.split('/')[-1]} · {subject} | {test} | {refs} |" in a, i)
        else:
            need(f"### {i} · {subject}\n\n{test}\n\nReferences: {refs}." in q, i)
    if matrix is not None:
        matrix.update(clauses=rows(book), cases=cases, schedules=[
            dict(id=i, title=t, body_sha256=sha(b.strip().encode()),
                 references=[r["case_id"] for r in cases if re.search(r"\b"+i+r"\b", r["references"])],
                 disposition="HOLD") for i, t, b in sections])
    return dict(package=expected, pdf=sha(data[f"Constitution-Omega-v8.8.8-{edition}.pdf"]),
                constitution=pair(constitution), charter=pair(charter), assurance=pair(assurance),
                supplement=sha(supplement), register=sha(book), cases=sha(register), minimum=sha(minimum),
                scope=sha(src(f"{edition}-revision-record.md")), manifest=sha(manifest),
                sources=sha(commitment), predecessor=sha(previous),
                schedules=sha(json.dumps(sections, separators=(",", ":")).encode()))


if __name__ == "__main__":
    package = Path(sys.argv[1])
    result = qualify(package, sys.argv[2])
    # Differentiate archive mismatch from wrong edition even with a matching old digest.
    from tempfile import TemporaryDirectory
    with TemporaryDirectory() as tmp, ZipFile(package) as current:
        previous = Path(tmp) / "previous.zip"
        previous.write_bytes(current.read("R3.3-original-review.zip"))
        for digest in (result["package"], result["predecessor"]):
            try:
                qualify(previous, digest)
            except ValueError as exc:
                print("Predecessor refused:", exc, file=sys.stderr)
            else:
                raise ValueError("wrong edition accepted")
    print(json.dumps(result, sort_keys=True, indent=2))

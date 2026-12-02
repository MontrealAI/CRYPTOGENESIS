"""Classify changes in the *stored evidence* for bounded, advisory follow-up."""

from collections import Counter
from hashlib import sha256 as digest
from html.parser import HTMLParser
from pathlib import Path
import re

from . import evidence_binding
from .public_observations import MAX_SOURCE_BYTES
from .research_storage import HEX, read_bounded, retain, sha256


TOPICS = {"signature": ("signature", "signatures"), "proof": ("proof", "theorem", "lean", "nanoda"),
          "lattice": ("lattice", "lattices", "ml-dsa", "dilithium"),
          "hash-based": ("slh-dsa", "sphincs"), "isogeny": ("isogeny", "sqisign"),
          "symmetric": ("faest", "vole"), "verification": ("verify", "verification"),
          "checkpoint": ("checkpoint", "witness", "receipt"), "parameters": ("parameter", "parameters"),
          "implementation": ("implementation", "implementations", "version")}
TOKEN = re.compile(r"[\w]+(?:-[\w]+)*", re.UNICODE)
PROJECTION = "lexical-sequence-v1"


class VisibleText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ignored = None
        self.text = []

    def handle_starttag(self, tag, attrs):
        if self.ignored is None and tag in ("script", "style"):
            self.ignored = tag

    def handle_endtag(self, tag):
        if tag == self.ignored:
            self.ignored = None

    def handle_data(self, data):
        if self.ignored is None:
            self.text.append(data)


def project(raw, name):
    text = raw.decode("utf-8", errors="strict")
    if name != "anthropic_lattice_readme":
        parser = VisibleText()
        parser.feed(text)
        parser.close()
        text = " ".join(parser.text)
    sequence = digest()
    counts = Counter()
    n = 0
    for token in TOKEN.finditer(text.casefold()):
        word = token.group()
        sequence.update(word.encode("utf-8") + b"\0")
        n += 1
        for label, words in TOPICS.items():
            counts[label] += word in words
    return {"tokens": n, "sha256": sequence.hexdigest(), "topics": dict(counts)}


def body(store, identity, size):
    if not HEX.fullmatch(identity) or store.is_symlink():
        raise ValueError("invalid public body store or identity")
    raw = read_bounded(store / (identity + ".bin"), MAX_SOURCE_BYTES)
    if len(raw) != size or sha256(raw) != identity:
        raise ValueError("stored source body differs from the verified observer receipt")
    return raw


def experiment(before, after, change):
    # Query the grammar using two separately derived paths, then deliberately cross them.
    rows = [{"observer_digest": change[key + "_sha256"], "stored_digest": sha256(data),
             "observer_bytes": change[key + "_bytes"], "stored_bytes": len(data)}
            for key, data in (("previous", before), ("observed", after))]
    failures = [{**rows[i], "stored_digest": rows[1 - i]["stored_digest"]} for i in (0, 1)]
    task = {"schema": evidence_binding.SCHEMA, "mission": "public-source-body-binding",
            "positive": rows, "negative": failures, "queries": rows + failures}
    program = evidence_binding.compile_task(task, "exact")
    return program, [evidence_binding.decide(program, row) for row in task["queries"]]


def analyze(observer, state, changes):
    result = {}
    for name, change in sorted(changes.items()):
        store = Path(observer) / "source-bodies"
        bodies = {}
        for version in ("previous", "observed"):
            try:
                bodies[version] = body(store, change[version + "_sha256"], change[version + "_bytes"])
            except FileNotFoundError:
                if change.get(version + "_body_retained") is True:
                    raise ValueError("a previously retained public source body is missing") from None
        if len(bodies) != 2:
            result[name] = {"status": "source-body-unavailable", "projection": PROJECTION}
            continue
        before, after = bodies["previous"], bodies["observed"]
        program, decisions = experiment(before, after, change)
        if decisions != ["consistent", "consistent", "inconsistent", "inconsistent"]:
            raise ValueError("the generated source-body binding failed its discrimination checks")
        record = {"status": "checked", "projection": PROJECTION, "previous": sha256(before), "observed": sha256(after),
                  "binding_program": retain(state / "source-programs", program), "binding_decisions": decisions}
        try:
            old = project(before, name)
            new = project(after, name)
        except (UnicodeError, AssertionError, ValueError):
            record["status"] = "lexical-projection-unavailable"
        else:
            record.update(previous_projection=old["sha256"], observed_projection=new["sha256"],
                          previous_tokens=old["tokens"], observed_tokens=new["tokens"],
                          lexical_sequence_changed=old["sha256"] != new["sha256"],
                          changed_term_counts={key: [old["topics"].get(key, 0), new["topics"].get(key, 0)]
                                               for key in TOPICS if old["topics"].get(key, 0) != new["topics"].get(key, 0)})
        result[name] = record
    return {"sources": result, "approval_authority": False,
            "scope": "Ordered word projection and topic frequencies. Changes in links, punctuation, layout or mathematics require source review."}

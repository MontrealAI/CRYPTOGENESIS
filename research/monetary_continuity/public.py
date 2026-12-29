"""Bind the complete public R3.11 English edition, never invent a private ZIP receipt."""
from hashlib import sha256, sha384, sha3_384
from pathlib import Path
import json

root = Path("docs/constitution/r3.11")
manifest = (root / "manifest.json").read_bytes()
expected = {
    "illustrated-html": "61d364f204e31b202a604e547dabf3bcc41aa579ad33f3db2b284b86cf93e9d3",
    "illustrated-pdf": "af18995e5a204a76ba150fae47d44581441ba41bc0e5c52031e77d9c782c926d",
    "stellar-html": "b3665674d1309c084c4ce4ffb81e8c193d9efd07b76265ff84886b4019453507",
    "stellar-pdf": "6e2dfb13f4f30b5194f6f426256e4d94256f76d3ffddfde1f7ea07a4fa72ce80",
}
data = json.loads(manifest)
if data["revision"] != "R3.11" or data["status"] != "unsigned-review-no-operative-effect":
    raise ValueError("review only")
for name, pin in expected.items():
    raw = b"".join(p.read_bytes() for p in sorted((root / name).glob("part-*")))
    if sha256(raw).hexdigest() != pin:
        raise ValueError(name)
    if name == "stellar-html":
        entire = raw


def document(scope):
    # Each role references the full edition, including Charter and assurance schedules.
    raw = b"R3.11/public/" + scope.encode() + b"\0" + entire
    return sha384(raw).hexdigest() + ":" + sha3_384(raw).hexdigest()


# Public inputs to the generic builder. This register is not the private source register.
def local(name):
    return sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()


print(json.dumps(dict(package=sha256(manifest).hexdigest(), pdf=expected["stellar-pdf"],
                      constitution=document("constitution"), charter=document("charter"),
                      assurance=document("assurance"), supplement=expected["illustrated-pdf"],
                      register=expected["stellar-html"], scope=local("install.py"),
                      cases=local("issue.py"), minimum=local("verify.py")), sort_keys=True))

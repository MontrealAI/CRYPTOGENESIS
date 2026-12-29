"""Stage a private, independently named successor without editing the H12 sources."""
from hashlib import sha256
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
BASE = {
    "__init__.py": "ee7ed92b94e2956e4ce291f4ab6f37814f951b9d117c7a8b87a2b0f60f309180",
    "custody.py": "9ad7cf2043e5258b418cab104c692d2ec9235c0d80f831255f0868bee56492c3",
    "mandate.py": "d589d675aa286609b740c093234e0f2c3c61b6a6bf700adcf4120697ae9d4dc4",
    "node.py": "160cedd3b271349845c032472f88a7b807c7f42ced5f2179adca8e6137b71277",
    "osaka.py": "63194de84804e787906fb09a8bdc72dbee54a6147daceacba835246f8e447b68",
    "peer.py": "0335e3c4cf58d53e588d7682e977fbbdf00541cfe4aecbe9c71e6b5d5c88f27e",
    "prepare.py": "cf6b1578c25a7805a2f1b01bdc22ae7428d89007138c92a212ab1001d524af0a",
    "profile.py": "c72f79fa83795eae504e7082cf6cd9ec071a80e3af8d9b68c9eb96c2dc82067d",
    "program.py": "49151f0a1fe0bfdb04a08f76b9f8e2e5dea00b6a0c2656282122f2eef89f8138",
    "test_mandate.py": "83bf6dd15fa2874705f5ffad96fab7fdc2643ed4b6aebd2c7d36a254a861732d",
    "test_profile.py": "6c6485352933030eec8bbf6889c18a046bc59de2d39a1e8de08c18444ab43c8a",
}


def replace(text, old, new):
    if text.count(old) != 1:
        raise ValueError("base scope changed")
    return text.replace(old, new)


def stage(source, output):
    output.mkdir()
    for filename, pin in BASE.items():
        raw = (source / filename).read_bytes()
        if sha256(raw).hexdigest() != pin:
            raise ValueError("expected the exact #425 input " + filename)
        text = raw.decode("utf-8")
        if filename == "profile.py":
            text = replace(text, "TEST-X-", "TEST-Y-")
            text = replace(text, '"custody.py", "node.py", "peer.py")',
                           '"custody.py", "node.py", "peer.py", "operate.py", "continuity.py")')
        elif filename == "custody.py":
            text = replace(text, "if r not in driver)", 'if r not in driver and r != "visitor")')
        elif filename == "node.py":
            text = replace(text, "def enroll(seat, data, wrapping, exchange):",
                           "def enroll(seat, data, wrapping, exchange, owner):")
            text = replace(text, "    genesis = p.construct(",
                           '    policies["visitor"] = owner\n    genesis = p.construct(')
            # Only the opt-in, owner-bound entry point is supported in this image.
            text = text[:text.index("\ndef run(seat,")].rstrip() + "\n"
        elif filename == "peer.py":
            text = replace(text, "import os\n", "import os\nimport re\n")
            text = replace(text, '    if type(name) is not str or name not in _OWNERS:',
                           '''    if type(name) is str:
        result = re.fullmatch(r"(?:proposal|block|witness)-[1-9][0-9]{0,18}", name)
        if result:
            return SEATS[0]
        match = re.fullmatch(r"(?:vote-[1-9][0-9]{0,18}-node([1-4])|attest-[1-9][0-9]{0,18}-watch([1-3]))", name)
        if match:
            return SEATS[int(match.group(1) or match.group(2)) - 1]
    if type(name) is not str or name not in _OWNERS:''')
            text = replace(text, "header[-1] <= 32", "header[-1] <= 40")
        elif filename == "prepare.py":
            before = '        if len(transactions) > 1 and "founding" in self._state:'
            text = replace(text, before, '''        if "founding" in self._state and height > 12:
            from newnet.continuity import check_shape
            if len(transactions) != 1:
                raise LedgerError("one external payment per continuation block")
            check_shape(transactions[0], height)
''' + before)
        compile(text, filename, "exec")
        (output / filename).write_bytes(text.encode())
    for n in ("client.py", "continuity.py", "operate.py", "private.yaml", "fixture.py", "test_admission.py"):
        (output / n).write_bytes((HERE / n).read_bytes())
    recipes = {"Dockerfile": "a381802d17175653017f7a1bc8343d92c07eea5d537953edfd2afda8a4714fc7",
               "compose.yaml": "a9e9ed94757ac1d8d217c034a9571840ba7c136b927116002446864387690356"}
    for n, key in recipes.items():
        recipe = (source / n).read_bytes()
        if sha256(recipe).hexdigest() != key:
            raise ValueError("unexpected #425 packaging input")
        if n == "Dockerfile":
            text = replace(recipe.decode(), '"newnet.node"', '"newnet.operate"')
            recipe = replace(text, "/var/lib/wrapping /exchange",
                             "/var/lib/wrapping /exchange /config /wallet /wrapping").encode()
        (output / n).write_bytes(recipe)


if __name__ == "__main__":
    stage(Path(sys.argv[1]), Path(sys.argv[2]))

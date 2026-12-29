"""Build a separate TEST runtime. Never patch the original wheel or its installation."""
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile
import sys

WHEEL = "785925266c7e47f359e506531ecd0d9a6faed6cf8995e5cb2e149cbc4dd3ceaa"


def edit(path, expected, changes):
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != expected:
        raise ValueError("unexpected base source")
    text = raw.decode("utf-8")
    for old, new in changes:
        if text.count(old) != 1:
            raise ValueError(f"ambiguous integration point {old!r}")
        text = text.replace(old, new)
    compile(text, str(path), "exec")
    path.write_bytes(text.encode("utf-8"))


def prepare(wheel, dest):
    if sha256(wheel.read_bytes()).hexdigest() != WHEEL:
        raise ValueError("expected the exact #424 TEST wheel")
    dest.mkdir(mode=0o755)
    with ZipFile(wheel) as z:
        for member in z.namelist():
            if member.startswith(("cryptogenesis/", "sovereign_compute/")):
                z.extract(member, dest)
    core = dest / "cryptogenesis"
    edit(core / "constitutional_test.py",
         "9163a1855015388fbc93fefefd8578fa74f3c892f506774a75fce4fd0d74ee15", [
        ('    evolution = "evolution_registry" in genesis',
         '''    from newnet import profile
    if profile.selected(genesis):
        return profile.check(genesis)
    evolution = "evolution_registry" in genesis''')])
    edit(core / "ledger.py",
         "11093af99b3102d2c76adba677e6bc472e4f9247a8d4f014172c0f84b8966bc2", [
        ('            if len(governors) not in (4, 7) or set(governors)',
         '''            from newnet import profile
            sizes = (0,) if profile.selected(genesis) else (4, 7)
            if len(governors) not in sizes or set(governors)'''),
        ('            founder_authority.configure(self, genesis, state, seen_keys, admitted)',
         '''            founder_authority.configure(self, genesis, state, seen_keys, admitted)
            from newnet import profile
            if profile.selected(genesis):
                profile.initialize(self, genesis, state, seen_keys, admitted)'''),
        ('        if "founder_authority" in state:\n            from .founder_authority import protect_role_keys',
         '''        if "founding" in state:
            for witness in self._genesis["constitutional_test"]["witnesses"].values():
                if proposed.intersection(witness["keys"].values()):
                    raise LedgerError("credential reserved for TEST checkpoint witnesses")
        if "founder_authority" in state:
            from .founder_authority import protect_role_keys'''),
        ('        kind = body["kind"]\n        if type(kind) is not str or kind not in _KINDS:',
         '''        kind = body["kind"]
        if "founding" in state:
            from newnet import profile
            if profile.handle(self, state, item, height):
                return
        if type(kind) is not str or kind not in _KINDS:'''),
        ('        if len(transactions) > 1 and "test_federation" in self._genesis and any(',
         '''        if len(transactions) > 1 and "founding" in self._state:
            from newnet import profile
            if any(type(t) is dict and type(t.get("body")) is dict and
                   t["body"].get("kind") == profile.KIND for t in transactions):
                raise LedgerError("a founding decision requires a separate certificate")
        if len(transactions) > 1 and "test_federation" in self._genesis and any(''')])
    edit(core / "evolution_registry.py",
         "1fb2ad9961d27b5e9b7722d5c91e2257bdf9e026b865fb2362f6e21c632e2167", [
        ('    installed = dict(BASE)',
         '''    installed = dict(BASE)
    from newnet import profile
    if profile.selected(genesis):
        from newnet import osaka
        from sovereign_compute import forks
        osaka.check_genesis(genesis)
        installed["evm"] = forks.OSAKA''')])
    # Ship a new derived-tree identity. Do not carry the unmodified wheel's RECORD.
    h = sha256()
    for f in sorted(dest.rglob("*")):
        if f.is_file():
            h.update(f.relative_to(dest).as_posix().encode() + b"\x00" + sha256(f.read_bytes()).digest())
    print("derived TEST core", h.hexdigest())


if __name__ == "__main__":
    prepare(Path(sys.argv[1]), Path(sys.argv[2]))

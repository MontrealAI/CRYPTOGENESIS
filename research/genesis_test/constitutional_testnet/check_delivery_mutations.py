"""Use the actual review artifact as a positive control and make in-memory changes."""
from io import BytesIO
import json
from pathlib import Path
import sys
from zipfile import ZipFile
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import verify_delivery as v


def exercise(path, expected, source, root):
    raw = path.read_bytes()
    print(json.dumps(v.verify(raw, expected, source, root), sort_keys=True))
    with ZipFile(BytesIO(raw)) as archive:
        original = {k: archive.read(k) for k in archive.namelist()}
    inventory = v.inventory(root, source)
    refused = []
    def reject(label, data, sha):
        try:
            v.verify(data, sha, source, root)
        except ValueError as error:
            v.check(str(error) == label, str(error))
            refused.append(label)
        else:
            raise AssertionError(label)
    reject("archive checksum", raw + b"x", expected)
    def mutate(label, name, replacement, refresh=True):
        contents = dict(original)
        contents[name] = replacement
        if refresh:
            contents["SHA256SUMS"] = v.checksums(contents)
        stream = BytesIO()
        with ZipFile(stream, "w") as target:
            for member, value in contents.items():
                target.writestr(member, value)
        changed = stream.getvalue()
        # Supply even a matching new outer digest to exercise inner checks.
        reject(label, changed, v.digest(changed))
    with patch.object(v, "inventory", return_value=inventory):
        mutate("observer bytes", v.WHEEL, b"z" + original[v.WHEEL][1:])
        mutate("source record", "SOURCE", b"0"*40 + b"\n")
        mutate("tree record", "TREE", b"0"*40 + b"\n")
        mutate("operator inventory", "SOURCE-FILES.sha256", b"")
        mutate("manifest bytes", "SHA256SUMS", b"", False)
        mutate("archive members", "EXTRA", b"unexpected")
        row = json.loads(original["build.json"])
        mutate("build record", "build.json", json.dumps(dict(row, authority="LIVE")).encode())
        mutate("duplicate build field", "build.json", b'{"authority":"NONE",' + original["build.json"][1:])
    v.check(len(refused) == 9, "negative trial count")
    print("PASS refused all nine changes:", ", ".join(refused))


if __name__ == "__main__":
    exercise(Path(sys.argv[1]), sys.argv[2], sys.argv[3], Path(sys.argv[4]))

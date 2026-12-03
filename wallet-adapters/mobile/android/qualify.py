"""Build twice, test native-wallet handoff interoperability, and sign a disposable Android package."""

from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory
from struct import unpack
from zipfile import ZIP_STORED, ZipFile
import os
import secrets
import sys

from build import build

PROJECT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT.parents[2]))
from cryptogenesis.codec import canonical
from cryptogenesis.wallet import read_json
from cryptogenesis.wallet_sdk import prepare_transfer_handoff
from qualification.mobile_watch import export
from sovereign_compute.proof_bundle import load_history


def resource_layout(path):
    """Android 11+ requires the installed resource table to be stored and word-aligned."""
    with ZipFile(path) as archive, path.open("rb") as stream:
        table = archive.getinfo("resources.arsc")
        stream.seek(table.header_offset + 26)
        name_bytes, extra_bytes = unpack("<HH", stream.read(4))
        offset = table.header_offset + 30 + name_bytes + extra_bytes
        if table.compress_type != ZIP_STORED or offset % 4:
            raise ValueError("Android resource table is compressed or unaligned")
        return {"storage":"uncompressed","data_offset":offset,"required_alignment":4}


def qualify(history, pins, account, recipient, cache, out):
    out.mkdir(mode=0o700, parents=True)
    with TemporaryDirectory() as directory:
        temporary = Path(directory)
        raw, signed = out / "sovereign-watch-unsigned.apk", out / "sovereign-watch-valueless.apk"
        build(cache, raw)
        second = temporary / "second.apk"
        build(cache, second)
        if raw.read_bytes() != second.read_bytes():
            raise ValueError("independent clean builds differ")
        card = out / "account.watch"
        checked = export(history, pins, account, card)
        cp = os.pathsep.join(str(cache / name) for name in ("apksig.jar", "zxing.jar"))
        run(["java", "-m", "jdk.compiler/com.sun.tools.javac.Main", "-cp", cp, "-d", temporary,
             PROJECT / "QualifyApk.java", PROJECT / "tests/VerifyCard.java",
             PROJECT / "src/ai/montreal/sovereign/watch/WatchCard.java"], check=True)
        cp += os.pathsep + str(temporary)
        proposal = out / "transfer-proposal.json"
        run(["java", "-cp", cp, "ai.montreal.sovereign.watch.VerifyCard", card, checked["watch_file_sha384"],
             checked["receive_address"], proposal, recipient], check=True)
        chain = load_history(history, pins)
        native = prepare_transfer_handoff(chain, read_json(proposal), account)
        if native["request"]["transaction"]["payload"]["to"] != recipient:
            raise ValueError("native wallet reviewed a different recipient")
        keystore = temporary / "qualification.p12"
        env = {**os.environ, "QUALIFICATION_KEY_PASSWORD": secrets.token_urlsafe(32)}
        run(["keytool", "-genkeypair", "-storetype", "PKCS12", "-keystore", keystore, "-alias", "qualification",
             "-storepass:env", "QUALIFICATION_KEY_PASSWORD", "-keyalg", "RSA", "-keysize", "3072", "-dname",
             "CN=Disposable local valueless qualification", "-validity", "14", "-noprompt"], env=env, check=True)
        run(["java", "-cp", cp, "QualifyApk", keystore, raw, signed], check=True, env=env)
        report = {"resource_table":{"unsigned":resource_layout(raw),"signed":resource_layout(signed)},
                  "snapshot":checked, "reproducible_unsigned_sha256":sha256(raw.read_bytes()).hexdigest(),
                  "test_signed_sha256":sha256(signed.read_bytes()).hexdigest(), "native_transfer_review":True,
                  "signing_schemes":[2,3], "scope":"JVM interoperability and Android package qualification on Linux"}
        (out / "qualification.json").write_bytes(canonical(report))


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    for name in ("history", "pins", "cache", "out"):
        p.add_argument("--" + name, required=True, type=Path)
    for name in ("account", "recipient"):
        p.add_argument("--" + name, required=True)
    a = p.parse_args()
    qualify(a.history, read_json(a.pins), a.account, a.recipient, a.cache.resolve(), a.out.resolve())

"""Prove side-by-side consumer recovery from the exact founding wallet. TEST data only."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import plistlib
import re
import secrets
import subprocess
import sys
from tarfile import open as open_tar
from tempfile import TemporaryDirectory
from urllib.request import urlopen
from zipfile import ZipFile

ORIGIN = "9ace5995a423c160bb2f865d4da60416dd1628dc"
PIN = {
    "linux": (".tar.gz", "e3b30483395511373fd9548cf2ae7e30788aa1c949a5b2f2c3fb286485c92a0c"),
    "darwin": ("-macos.zip", "d0349ce7a4725188d16fd71323bc2534cf1d53030eaaecbceb82a1fca66a4029"),
    "win32": ("-windows-x64.zip", "0305c4d93e121cca6e59eae52f6585e9191d7b25359385b45e152bf57356d3c4"),
}
BASE = "https://github.com/MontrealAI/CRYPTOGENESIS/releases/download/sovereign-v1.0.0/"


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def install(root, package, source):
    """Install under a disposable home. Never replace the user's actual shortcut."""
    stage = root / source[:12]
    stage.mkdir()
    env = os.environ.copy()
    python = sys.executable
    if sys.platform == "darwin":
        subprocess.run(["ditto", "-x", "-k", package, stage], check=True)
        app = stage / "SOVEREIGN Wallet.app/Contents"
        meta = plistlib.loads((app / "Info.plist").read_bytes())
        check(meta["SovereignSourceCommit"] == source, "wrong Mac application")
        launch = [app / "MacOS/sovereign-wallet"]
        runtime = app / "Resources/runtime"
    elif sys.platform == "win32":
        with ZipFile(package) as archive:
            archive.extractall(stage)
        bundle = stage / "SOVEREIGN-WALLET"
        dest = root / "app"
        subprocess.run([bundle / "python/python.exe", "-IB", bundle / "install.py",
                        "--destination", dest, "--no-shortcut"], check=True, stdout=subprocess.DEVNULL)
        installed = dest / "releases" / source
        python = installed / "python/python.exe"
        launch = [python, "-IB", installed / "launch.py"]
        env.update(CRYPTOGENESIS_LIBCRYPTO=str(installed / "python/libcrypto-3.dll"),
                   CRYPTOGENESIS_LIBSODIUM=str(installed / "native/libsodium.dll"))
        runtime = installed / "wallet"
    else:
        with open_tar(package, "r:gz") as archive:
            archive.extractall(stage, filter="data")
        env.update(HOME=str(root), XDG_DATA_HOME=str(root / "data"), SOVEREIGN_PYTHON=sys.executable,
                   SOVEREIGN_INSTALL_BIN=str(root / "bin"))
        subprocess.run([stage / "SOVEREIGN-WALLET/install-wallet"], env=env, check=True,
                       stdout=subprocess.DEVNULL)
        launch = [root / "bin/sovereign-wallet"]
        check(source in launch[0].read_text(), "launcher did not select expected release")
        runtime = root / "data/sovereign-wallet/releases" / source / "runtime"
    subprocess.run([*launch, "--help"], check=True, env=env, stdout=subprocess.DEVNULL)
    check((runtime / "cryptogenesis/wallet_sdk.py").is_file(), "installed wallet absent")
    return python, runtime, env


# Pass the temporary credentials only through private process pipes.
WORKER = """
import json, sys
from pathlib import Path
runtime, home = map(Path, sys.argv[1:])
sys.path.insert(0, str(runtime))
from cryptogenesis import wallet_sdk
assert Path(wallet_sdk.__file__).resolve().is_relative_to(runtime.resolve())
data = json.load(sys.stdin)
phrase = data['phrase']
old = wallet_sdk.Vault(home / 'prior')
if 'expected' not in data:
    keys = old.create('trial', phrase)['keys']
    print(json.dumps(dict(expected=keys, encrypted=old.extract('trial'))))
else:
    keys, encrypted = data['expected'], data['encrypted']
    assert set(keys) == {'ml-dsa-65', 'slh-dsa-sha2-128f'}
    assert old.list() == [dict(name='trial', keys=keys)] and old.extract('trial') == encrypted
    if data.get('restore'):
        new = wallet_sdk.Vault(home / 'restored')
        assert new.check_backup(encrypted, phrase) == keys and new.list() == []
        try:
            new.restore('wrong', encrypted, phrase + 'changed')
        except ValueError:
            assert new.list() == []
        else:
            raise ValueError('accepted a wrong passphrase')
        assert new.restore('recovered', encrypted, phrase)['keys'] == keys
        assert new.list() == [dict(name='recovered', keys=keys)]
        assert new.extract('recovered') == encrypted and old.extract('trial') == encrypted
    print(json.dumps(sorted(keys)))
"""


def exercise(root, original, current, source):
    def call(app, packet):
        python, path, env = app
        raw = subprocess.check_output([python, "-IB", "-c", WORKER, path, root], env=env,
                                      input=json.dumps(packet).encode())
        return json.loads(raw)

    prior = install(root, original, ORIGIN)
    data = dict(phrase=secrets.token_urlsafe(32))
    data.update(call(prior, data))
    candidate = install(root, current, source)
    families = call(candidate, dict(data, restore=True))
    check(call(prior, data) == families, "old vault changed after upgrade")
    return dict(families=families, original_intact=True, restored=True, wrong_passphrase_refused=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source")
    parser.add_argument("archive", type=Path)
    parser.add_argument("--prior", type=Path, help="local copy of the same pinned founding release")
    args = parser.parse_args()
    suffix, digest = PIN[sys.platform]
    check(re.fullmatch("[0-9a-f]{40}", args.source) and args.source != ORIGIN, "wrong target")
    check(args.archive.name == "SOVEREIGN-WALLET-" + args.source[:12] + suffix, "wrong archive")
    name = "SOVEREIGN-WALLET-" + ORIGIN[:12] + suffix
    with TemporaryDirectory() as folder:
        root = Path(folder).resolve()
        old = root / name
        if args.prior:
            old.write_bytes(args.prior.read_bytes())
        else:
            with urlopen(BASE + name, timeout=90) as stream:
                old.write_bytes(stream.read(40 * 1024 * 1024))
        check(sha256(old.read_bytes()).hexdigest() == digest, "prior wallet differs from release")
        current = root / args.archive.name
        current.write_bytes(args.archive.read_bytes())
        result = exercise(root, old, current, args.source)
        print(json.dumps(dict(scope="disposable side-by-side installation and vault recovery",
                              platform=sys.platform, machine=platform.machine(), prior=ORIGIN,
                              prior_sha256=digest, source=args.source,
                              archive_sha256=sha256(current.read_bytes()).hexdigest(), **result),
                         sort_keys=True))


if __name__ == "__main__":
    main()

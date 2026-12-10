#!/bin/bash
# Prepare the immutable GENESIS release on a native Apple Silicon Mac.
set -euo pipefail
umask 077

stop() {
  printf '%s\n' "$1" >&2
  exit 1
}

[[ "$(/usr/bin/uname -s)" == Darwin && "$(/usr/bin/uname -m)" == arm64 ]] ||
  stop 'Open a native Apple Silicon Terminal on the Mac Studio and rerun.'
command -v brew >/dev/null || stop 'Install Homebrew using the Mac preparation guide, then reopen Terminal.'
missing_runtime() {
  stop 'In Terminal, run brew install python@3.13 openssl@3 libsodium gh, then rerun.'
}
python_prefix="$(brew --prefix python@3.13)" || missing_runtime
openssl_prefix="$(brew --prefix openssl@3)" || missing_runtime
sodium_prefix="$(brew --prefix libsodium)" || missing_runtime
gh_prefix="$(brew --prefix gh)" || missing_runtime
python_base="$python_prefix/bin/python3.13"
sodium_path="$sodium_prefix/lib/libsodium.dylib"
[[ -x "$python_base" && -x "$openssl_prefix/bin/openssl" && -r "$sodium_path" && -x "$gh_prefix/bin/gh" ]] || missing_runtime
export PATH="$gh_prefix/bin:$openssl_prefix/bin:/usr/bin:/bin:/usr/sbin:/sbin"
export GH_HOST=github.com
export CRYPTOGENESIS_LIBSODIUM="$sodium_path"

exec "$python_base" -I -S -B - "$0" "$@" <<'PY'
from argparse import ArgumentParser
from contextlib import redirect_stdout
from ctypes import CDLL, c_char_p
from datetime import datetime, timezone
from fcntl import LOCK_EX, LOCK_NB, flock
from hashlib import file_digest
from io import StringIO
import json
import os
from pathlib import Path, PurePosixPath
import platform
import re
import stat
from subprocess import CalledProcessError, run
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile


REPO = 'MontrealAI/CRYPTOGENESIS'
TAG = 'sovereign-v1.0.0'
RELEASE_ID = 476059085
ASSET_COUNT = 16
SOURCE = '9ace5995a423c160bb2f865d4da60416dd1628dc'
TREE = '547200bd59a9a94bc8dc9c20e7cccfc497dce5ce'
WHEEL = 'cryptogenesis_omega-0.1.0-py3-none-any.whl'
MANIFEST = 'repository-software-manifest.json'
PINS = {
    MANIFEST: '86bfe76d71b0ac5cbede1b738de5f16015a8ab2d8e35203192923ef41fba1e51',
    WHEEL: '625d71c878d0c9306b0c27aa699c972d466e0321cb5ccdaa2daef3a515a4677f',
}
LAUNCHER = 'sovereign-genesis-control'
MODULE_ROOTS = {'cryptogenesis', 'qualification', 'sovereign_compute', 'cryptogenesis_omega-0.1.0.dist-info'}


def private_directory(path):
    path.mkdir(mode=0o700, exist_ok=True)
    info = path.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o700:
        raise ValueError(f'Use a private folder owned by your Mac account at {path}.')
    return path


def sha256(path):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ValueError(f'{path.name} needs to be a regular file.')
        return file_digest(stream, 'sha256').hexdigest()


def require_asset(path, name):
    if sha256(path) != PINS[name]:
        raise ValueError(f'{name} differs from the approved release fingerprint. Keep it for review.')


def gh(*args):
    return run(['gh', *args], check=True, capture_output=True, text=True).stdout


def github_inventory():
    release = json.loads(gh('api', f'repos/{REPO}/releases/tags/{TAG}'))
    target = json.loads(gh('api', f'repos/{REPO}/git/ref/tags/{TAG}'))['object']
    if ((release['id'], release['tag_name'], release.get('target_commitish')) != (RELEASE_ID, TAG, SOURCE)
            or release.get('immutable') is not True or release.get('draft') is not False
            or release.get('prerelease') is not False or (target.get('type'), target.get('sha')) != ('commit', SOURCE)):
        raise ValueError('The live release identity differs from the approved immutable release.')
    inventory = {}
    for entry in release['assets']:
        name = entry['name']
        digest = entry.get('digest')
        if (not re.fullmatch(r'[A-Za-z0-9._-]+', name) or name in ('.', '..') or name in inventory
                or not isinstance(digest, str) or not re.fullmatch(r'sha256:[a-f0-9]{64}', digest)
                or type(entry['size']) is not int or entry['size'] < 1 or entry['state'] != 'uploaded'):
            raise ValueError('The immutable release has an unexpected asset record.')
        inventory[name] = (entry['id'], entry['size'], digest.removeprefix('sha256:'))
    if len(inventory) != ASSET_COUNT or any(inventory.get(name, (None, None, None))[2] != sha for name, sha in PINS.items()):
        raise ValueError('The live sixteen-asset inventory differs from the release pins.')
    return inventory


PUBLISHER_READBACK = '''
import sys
sys.path.append(sys.argv.pop(1))
from qualification import production_release
from qualification.repository_distribution import main

# Reuse the released authenticated GET transport for the public metadata reads.
# The released verifier still checks the Git tag, all assets and the publisher.
production_release._public_api = production_release.delivery.api
main()
'''


def authenticate_release(assets, staging, *, allow_download):
    try:
        gh('auth', 'status', '--hostname', 'github.com')
    except CalledProcessError:
        raise ValueError('In Terminal, run gh auth login --hostname github.com --web, then rerun.') from None
    try:
        inventory = github_inventory()
    except CalledProcessError:
        raise ValueError('GitHub could not read the immutable release. Check the connection.') from None

    fresh = not assets.exists() and not assets.is_symlink()
    if fresh and not allow_download:
        raise ValueError('Run software preparation first to authenticate the complete release.')
    if not fresh and (assets.is_symlink() or not assets.is_dir()):
        raise ValueError('The retained release must be a real directory.')
    wheel = (staging if fresh else assets) / WHEEL
    try:
        if fresh:
            gh('release', 'download', TAG, '--repo', REPO, '--pattern', WHEEL, '--dir', str(staging))
        require_asset(wheel, WHEEL)
        gh('release', 'verify-asset', TAG, str(wheel), '--repo', REPO)
    except CalledProcessError:
        raise ValueError('GitHub could not authenticate the bootstrap wheel. Check GitHub CLI and the connection.') from None

    verifier = staging / 'publisher-verifier'
    unpack(verifier, wheel_members(wheel))
    directory = staging / 'full-release' if fresh else assets
    mode = 'fetch' if fresh else 'verify'
    command = [sys.executable, '-I', '-S', '-B', '-c', PUBLISHER_READBACK, str(verifier), mode, str(directory),
               '--source', SOURCE, '--tree', TREE, '--manifest-sha256', PINS[MANIFEST]]
    if fresh:
        command += ['--release-id', str(RELEASE_ID)]
    completed = run(command, capture_output=True, text=True)
    if completed.returncode:
        raise ValueError(f'The complete publisher verification did not pass. {completed.stderr.strip()}')
    receipt = json.loads(completed.stdout)
    expected = {'repository': REPO, 'tag': TAG, 'source': SOURCE, 'tree': TREE, 'asset_count': ASSET_COUNT,
                'manifest_sha256': PINS[MANIFEST], 'scope': 'software-distribution-only',
                'attestation_verified': True, 'financial_admission': False, 'financial_activation': False}
    if any(receipt.get(key) != value for key, value in expected.items()) or (
            fresh and (receipt.get('id'), receipt.get('immutable_release_verified')) != (RELEASE_ID, True)):
        raise ValueError('The project publisher verifier returned an unexpected release receipt.')
    if {entry.name for entry in directory.iterdir()} != inventory.keys():
        raise ValueError('The verified directory differs from the live release inventory.')
    for name, (_, size, digest) in inventory.items():
        item = directory / name
        if item.lstat().st_size != size or sha256(item) != digest:
            raise ValueError(f'{name} differs from the immutable GitHub asset.')
    if github_inventory() != inventory:
        raise ValueError('The immutable release inventory changed during verification.')
    if fresh:
        directory.rename(assets)
    return receipt


def wheel_members(wheel):
    members = {}
    with ZipFile(wheel) as archive:
        for entry in archive.infolist():
            name = PurePosixPath(entry.filename)
            if (str(name) != entry.filename or name.is_absolute() or '..' in name.parts or not name.parts
                    or name.parts[0] not in MODULE_ROOTS or name in members or entry.is_dir()
                    or stat.S_ISLNK(entry.external_attr >> 16) or name.suffix in {'.pth', '.pyc'}):
                raise ValueError('The immutable wheel has an unexpected package member.')
            members[name] = archive.read(entry)
    return members


def unpack(directory, members):
    directory.mkdir(mode=0o700)
    for name, content in members.items():
        item = directory / name
        item.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with item.open('xb') as destination:
            destination.write(content)


def read_engine(assets):
    for name in PINS:
        require_asset(assets / name, name)
    manifest = json.loads((assets / MANIFEST).read_bytes())
    if (manifest.get('schema'), manifest.get('source'), manifest.get('tree')) != (
            'sovereign.repository-software-distribution.v1', SOURCE, TREE) or manifest.get('financial_activation') is not False:
        raise ValueError('The manifest differs from the approved source and tree.')
    if manifest['files'][WHEEL]['sha256'] != PINS[WHEEL]:
        raise ValueError('The wheel differs from its manifest entry.')
    return wheel_members(assets / WHEEL)


def verify_runtime(runtime, members):
    if runtime.is_symlink() or not runtime.is_dir():
        raise ValueError('The verified engine folder is missing or is a link. Run software preparation first.')
    directories = {parent for name in members for parent in name.parents}
    checked = set()
    for child in runtime.rglob('*'):
        name = PurePosixPath(child.relative_to(runtime).as_posix())
        if child.is_symlink():
            raise ValueError(f'Unexpected link in the verified engine at {name}.')
        if child.is_dir() and name in directories:
            continue
        if name not in members or not child.is_file() or child.read_bytes() != members[name]:
            raise ValueError(f'Unexpected or changed engine file at {name}. Keep it for review.')
        checked.add(name)
    if checked != members.keys():
        raise ValueError('The installed engine is incomplete. Keep it for review.')


def check_crypto(runtime):
    sys.path.append(str(runtime))
    from cryptogenesis.cli import main
    from qualification.founding_web import main as control

    report = StringIO()
    with redirect_stdout(report):
        if main(['doctor']) != 0:
            raise ValueError('The installed engine failed its cryptographic self-test.')
    doctor = json.loads(report.getvalue())
    version = re.match(r'^OpenSSL (\d+)\.(\d+)\.', doctor['openssl'])
    families = sorted(item['algorithm'] for item in doctor['algorithms'] if item.get('ok') is True)
    if (doctor.get('ok') is not True or not version or tuple(map(int, version.groups())) < (3, 5)
            or not {'ml-dsa-65', 'slh-dsa-sha2-128f'} <= set(families)):
        raise ValueError('OpenSSL 3.5 or later and both post-quantum self-tests must pass.')
    sodium = CDLL(os.environ['CRYPTOGENESIS_LIBSODIUM'])
    if sodium.sodium_init() < 0:
        raise ValueError('The approved libsodium runtime could not initialize.')
    sodium.sodium_version_string.restype = c_char_p
    sodium_version = sodium.sodium_version_string().decode('ascii')
    try:
        with redirect_stdout(StringIO()):
            control(['--help'])
    except SystemExit as error:
        if error.code != 0:
            raise ValueError('The authenticated Genesis Control entry point did not open.') from None
    return doctor['openssl'], families, sodium_version


def prepare(root, helper):
    software = private_directory(private_directory(root) / 'software')
    fd = os.open(software / '.prepare.lock', os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    with os.fdopen(fd, 'rb') as lock:
        info = os.fstat(lock.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o600:
            raise ValueError('The software preparation lock needs to be a private regular file.')
        try:
            flock(lock.fileno(), LOCK_EX | LOCK_NB)
        except BlockingIOError:
            raise ValueError('Software preparation is running in another Terminal. Rerun once it finishes.') from None
        with TemporaryDirectory(prefix='.prepare-', dir=software) as temporary:
            stage = Path(temporary)
            print('Authenticating all sixteen assets and the publisher attestation…', flush=True)
            assets = software / 'verified-release'
            publisher = authenticate_release(assets, stage, allow_download=True)
            members = read_engine(assets)
            runtime = software / 'verified-engine'
            if not runtime.exists() and not runtime.is_symlink():
                extracted = stage / 'engine'
                unpack(extracted, members)
                extracted.rename(runtime)
            verify_runtime(runtime, members)
            openssl, families, sodium = check_crypto(runtime)

            launcher = private_directory(root / 'bin') / LAUNCHER
            if not launcher.exists() and not launcher.is_symlink():
                candidate = stage / LAUNCHER
                candidate.write_bytes(helper.read_bytes())
                candidate.chmod(0o700)
                os.link(candidate, launcher)
            if not os.access(launcher, os.X_OK) or sha256(launcher) != sha256(helper):
                raise ValueError('The installed Genesis Control launcher differs from this helper. Keep it for review.')
            receipt = {
                'schema': 'sovereign.genesis-macos-software-readiness.v1', 'scope': 'software-preparation-only',
                'observed_at': datetime.now(timezone.utc).isoformat(timespec='seconds'),
                'platform': platform.system(), 'architecture': platform.machine(), 'python': platform.python_version(),
                'release_id': RELEASE_ID, 'source': SOURCE, 'tree': TREE, 'wheel_sha256': PINS[WHEEL],
                'manifest_sha256': PINS[MANIFEST], 'launcher_sha256': sha256(launcher),
                'asset_count': publisher['asset_count'], 'publisher_attestation_verified': True,
                'immutable_release_verified': True, 'openssl': openssl, 'algorithms_passed': families,
                'libsodium': sodium, 'libsodium_initialized': True, 'github_cli': gh('--version').splitlines()[0],
                'financial_activation': False,
            }
            report = stage / 'software-readiness.json'
            report.write_text(json.dumps(receipt, sort_keys=True, indent=2) + '\n', encoding='utf-8')
            report.replace(software / report.name)
            print(f'\nSOFTWARE READY · Local launcher verified\n{launcher}\n'
                  f'Receipt saved to {software / report.name}\n'
                  'Next, confirm the designated Mac and ceremony with the enrolled operator.')


def start_control(launcher):
    software = launcher.parent.parent / 'software'
    assets = software / 'verified-release'
    runtime = software / 'verified-engine'
    verify_runtime(runtime, read_engine(assets))
    with TemporaryDirectory(prefix='.control-', dir=software) as temporary:
        authenticate_release(assets, Path(temporary), allow_download=False)
    sys.path.append(str(runtime))
    from qualification import production_release
    from qualification.founding_web import main

    production_release._public_api = production_release.delivery.api
    main(sys.argv[2:])


helper = Path(sys.argv[1]).absolute()
try:
    if helper.name == LAUNCHER:
        start_control(helper)
    else:
        parser = ArgumentParser(description='Prepare the verified SOVEREIGN Genesis Control software.')
        parser.add_argument('--software-root', type=Path, default=Path.home() / 'SOVEREIGN-Genesis-v1')
        prepare(parser.parse_args(sys.argv[2:]).software_root.expanduser().absolute(), helper)
except (AttributeError, CalledProcessError, KeyError, OSError, TypeError, ValueError) as error:
    print(f'Software preparation is held. {error}', file=sys.stderr)
    sys.exit(1)
PY

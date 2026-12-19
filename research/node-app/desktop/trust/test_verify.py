"""Synthetic fixtures only. All generated keys live in memory for a single test."""
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

sys.path.insert(0, str(Path(__file__).resolve().parent))
import verify as v
import audit

NOW = 2_000_000_000


def pair():
    return [Ed25519PrivateKey.generate() for _ in range(2)]


def key(private):
    return private.public_key().public_bytes_raw().hex()


def quorum(keys):
    return dict(keys=list(map(key, keys)), threshold=2)


def signed(body, keys):
    return v.canonical(dict(signed=body, signatures={
        key(k): k.sign(v.canonical(body)).hex() for k in keys}))


class InventoryTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.state = self.home/'state'
        self.state.mkdir(mode=0o700)
        self.clock = self.enterContext(patch('verify.time.time', return_value=NOW))
        self.out = self.home/'out'
        self.out.mkdir()
        self.sums = self.out/'SHA256SUMS'
        # Deliberately tiny synthetic runtime. Only tests replace the production pins.
        self.components = [dict(type='library',name='fake',version='1')]
        self.enterContext(patch('audit.COMPONENTS', v.digest(v.canonical(self.components))))
        self.enterContext(patch('audit.RUNTIME', v.digest(self.row('bin/node', b'pretend'))))
        self.enterContext(patch('audit.MODULES', v.digest(b'')))
        self.kit()
        self.root, self.release = pair(), pair()
        self.one = self.home/'one'
        self.two = self.home/'two'
        self.manifest = self.home/'inventory'
        self.bootstrap()
        self.publish()

    def row(self, suffix, data):
        return (v.digest(data) + '  ' + audit.PREFIX + suffix + '\n').encode()

    def kit(self, version=v.VERSION, *, actual=None, arch='amd64', runtime=b'pretend',
            mismatch=False, extra=False, hook=False, components=None, payload=b'empty',
            depends=audit.DEPENDS):
        self.version = version
        package = v.package_name(version)
        for p in self.out.glob('*.deb'):
            p.unlink()
        root = self.home/'fixture'
        if root.exists():
            shutil.rmtree(root)
        base = root/audit.PREFIX
        (root/'DEBIAN').mkdir(parents=True)
        (root/'DEBIAN/control').write_text(f"""Package: {audit.APP}
Version: {actual or version}
Architecture: {arch}
Section: utils
Priority: optional
Maintainer: Example <nobody@example.invalid>
Installed-Size: 1
Depends: {depends}
Description: Synthetic TEST only
""")
        if hook:
            (root/'DEBIAN/postinst').write_text('#!/bin/sh\nexit 0\n')
            (root/'DEBIAN/postinst').chmod(0o755)
        entries = {audit.PREFIX+'bin/node':runtime,audit.PREFIX+'run':b'fixture',
                   audit.PREFIX+'app/launch.py':payload, audit.DESKTOP:b'desktop', audit.ICON:b'icon'}
        rows = []
        for path, data in entries.items():
            dst = root/path
            dst.parent.mkdir(exist_ok=True,parents=True)
            dst.write_bytes(data)
            if dst.name in ('run','node'):
                dst.chmod(0o755)
            rows.append(v.digest(data) + '  ' + path + '\n')
        if mismatch:
            (base/'run').write_bytes(b'altered')
        if extra:
            (base/'extra').write_bytes(b'not listed')
        bom = v.canonical(dict(bomFormat='CycloneDX',
            metadata={'component':dict(name=audit.APP,version=version,type='application')},
            components=self.components if components is None else components))
        for name, data in [('FILES.sha256',''.join(rows).encode()), ('mirror.cdx.json',bom)]:
            (base/name).write_bytes(data)
            (self.out/name).write_bytes(data)
        for path in [root,*root.rglob('*')]:
            if path.is_dir():
                path.chmod(0o755)
            elif path.name not in ('run','node','postinst'):
                path.chmod(0o644)
        subprocess.run(['/usr/bin/dpkg-deb','--build','--root-owner-group','-Zgzip',root,
                        self.out/package], check=True, stdout=subprocess.DEVNULL)
        self.sums.write_text(''.join(v.digest((self.out/name).read_bytes())+'  '+name+'\n'
                                    for name in ['FILES.sha256','mirror.cdx.json',package]))

    def test_newer_manifest_cannot_downgrade_package(self):
        self.kit('0.2.0~test10')
        self.publish(version=4)
        self.check()
        self.kit('0.2.0~test9')
        self.publish(version=5)
        with self.assertRaisesRegex(ValueError, 'Rollback'):
            self.check()
        self.kit('0.2.0~test11')
        self.publish(version=6)
        self.check()

    def test_rollback_below_initial_minimum(self):
        self.kit('0.2.0~test2')
        self.publish()
        with self.assertRaisesRegex(ValueError, 'minimum'):
            self.check()

    def test_manifest_version_must_identify_this_payload(self):
        self.publish(packageVersion='0.2.0~test4')
        with self.assertRaisesRegex(ValueError, 'inventory members'):
            self.check()

    def test_version_syntax_is_unambiguous(self):
        for version in (True, 3, None, '0.2.0~test03', '0.2.0~test3+backport', '1:0.2.0~test3'):
            self.publish(packageVersion=version)
            with self.assertRaisesRegex(ValueError, 'Unsupported TEST'):
                self.check()

    def test_package_replacement_under_newer_metadata(self):
        self.check()
        self.kit(payload=b'changed')
        self.publish(version=2)
        with self.assertRaisesRegex(ValueError, 'Rollback'):
            self.check()

    def test_real_control_version_and_architecture(self):
        for version, opts in enumerate([{'actual':'0.2.0~test2'}, {'arch':'arm64'}], 1):
            self.kit(**opts)
            self.publish(version=version)
            with self.assertRaisesRegex(ValueError,'Wrong package'):
                self.check()

    def test_audited_members_and_pins_under_valid_signatures(self):
        errors = [({'runtime':b'changed'},'Runtime'),({'extra':True},'Unexpected package'),
                  ({'mismatch':True},'Payload mismatch'),({'hook':True},'maintainer script'),
                  ({'components':[]},'SBOM'),({'depends':'extra-package'},'system dependencies')]
        for version,(opts,error) in enumerate(errors, 1):
            self.kit(**opts)
            self.publish(version=version)
            with self.assertRaisesRegex(ValueError,error):
                self.check()
        self.kit()
        self.publish(version=len(errors)+1)
        self.check()

    def bootstrap(self, expires=NOW + 600):
        body = dict(type=v.ROOT, version=1, expires=expires, root=quorum(self.root),
                    release=quorum(self.release))
        self.one.write_bytes(signed(body, self.root))
        self.pin = v.digest(self.one.read_bytes())

    def publish(self, keys=None, version=1, **fields):
        body = dict(type=v.MANIFEST, version=version, expires=NOW + 300, rootVersion=1,
                    packageVersion=self.version, sha256sums=v.digest(self.sums.read_bytes()))
        self.manifest.write_bytes(signed(body | fields, keys or self.release))

    def check(self, *roots):
        return v.verify(self.out, roots or [self.one], self.manifest, self.pin, self.state)

    def refused(self, *roots):
        with self.assertRaises((InvalidSignature, OSError, ValueError)):
            self.check(*roots)

    def test_exact_inventory_and_retry(self):
        self.assertEqual(self.check(), self.check())
        (self.out/v.DEB).write_bytes(b'changed')
        self.refused()

    def test_pin(self):
        self.pin = '0'*64
        self.refused()

    def test_threshold_and_wrong_role(self):
        for keys in ([self.release[0]]*2, self.root, pair(), self.release + pair()):
            self.publish(keys)
            self.refused()

    def test_signature_and_canonical_encoding(self):
        data = self.manifest.read_bytes()
        for bad in (data.replace(b'"version":1', b'"version":2'),
                    data.replace(b'"version":1', b'"version":1,"version":1'), data+b'\n'):
            self.manifest.write_bytes(bad)
            self.refused()

    def test_exact_sums_format_even_if_signed(self):
        good = self.sums.read_bytes()
        for version, bad in enumerate((good[:-1], good.replace(b'  ', b' '), good + good,
                    good.replace(b'FILES.sha256', b'../FILES.sha256'),
                    b''.join(reversed(good.splitlines(keepends=True)))), 1):
            self.sums.write_bytes(bad)
            self.publish(version=version)
            with self.assertRaisesRegex(ValueError, 'Inventory format'):
                self.check()

    def test_extra_missing_and_linked(self):
        extra = self.out/'extra'
        extra.touch()
        self.refused()
        extra.unlink()
        target = self.out/'mirror.cdx.json'
        target.rename(self.home/'copy')
        self.refused()
        target.symlink_to(self.home/'copy')
        self.refused()

    def test_replaced_sums(self):
        self.sums.write_bytes(b'changed')
        self.refused()

    def test_rollback_and_same_version_change(self):
        self.publish(version=2)
        self.check()
        self.publish(version=1)
        self.refused()
        self.publish(version=2, expires=NOW + 100)
        self.refused()
        self.publish(version=3)
        self.check()

    def test_expiry_and_clock(self):
        self.check()
        self.clock.return_value = NOW - 1
        self.refused()
        self.clock.return_value = NOW + 300
        self.refused()
        self.clock.return_value = NOW + 600
        self.refused()

    def test_rotation_requires_both_quorums_and_no_gaps(self):
        new, release = pair(), pair()
        body = dict(type=v.ROOT, version=2, expires=NOW + 600,
                    root=quorum(new), release=quorum(release))
        self.publish(release, version=2, rootVersion=2)
        for keys in (new, self.root, new+self.root[:1], self.root+new[:1]):
            self.two.write_bytes(signed(body, keys))
            self.refused(self.one, self.two)
        self.two.write_bytes(signed(body | {'version': 3}, self.root+new))
        self.refused(self.one, self.two)
        self.two.write_bytes(signed(body, self.root+new))
        self.check(self.one, self.two)

    def test_revocation_survives_missing_release_and_restart(self):
        self.check()
        new, release = pair(), pair()
        body = dict(type=v.ROOT, version=2, expires=NOW + 600,
                    root=quorum(new), release=quorum(release))
        self.two.write_bytes(signed(body, self.root+new))
        self.manifest.unlink()
        self.refused(self.one, self.two)
        self.publish()
        self.refused(self.one)
        self.publish(version=2, rootVersion=2)
        self.refused(self.one, self.two)
        self.publish(release, version=2, rootVersion=2)
        self.check(self.one, self.two)
        self.two.write_bytes(signed(body | {'expires': NOW+601}, self.root+new))
        self.refused(self.one, self.two)

    def test_revocation_survives_failed_subsequent_rotation(self):
        self.check()
        new = pair()
        body = dict(type=v.ROOT, version=2, expires=NOW + 600,
                    root=quorum(new), release=quorum(pair()))
        self.two.write_bytes(signed(body, self.root+new))
        self.refused(self.one, self.two, self.home/'missing')
        self.refused(self.one)

    def test_expired_predecessor_rotates_to_current_root(self):
        self.bootstrap(expires=NOW)
        self.refused()
        new, release = pair(), pair()
        body = dict(type=v.ROOT, version=2, expires=NOW + 600,
                    root=quorum(new), release=quorum(release))
        self.two.write_bytes(signed(body, self.root+new))
        self.publish(release, version=2, rootVersion=2)
        self.check(self.one, self.two)


if __name__ == '__main__':
    unittest.main()

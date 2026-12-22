"""Exercise only disposable files; do not call the live privileged CLI."""
from pathlib import Path
import os
import tempfile

from payment_boot_source_stage import bundle_files, case_from, install, sha


class MockFence:
    def __init__(self, root, fail_at=None):
        self.root = root
        self.fail_at = fail_at
        self.calls = 0

    def check(self):
        self.calls += 1
        if self.calls == self.fail_at:
            raise ValueError('lost original-writer fence')

    def owns(self, p, where):
        assert where == 'boot' and p.resolve().is_relative_to(self.root)


def refuse(fn):
    try:
        fn()
    except (ValueError, RuntimeError, OSError):
        return
    raise AssertionError('invalid inactive stage was accepted')


def run(guard, actual_bundle, verify_sources=None):
    # Test-only accommodation: fixture source is intentionally unprivileged.
    safe_dir = guard.safe_dir
    guard.safe_dir = lambda p, owner=os.geteuid(), mode=None: safe_dir(p, os.geteuid(), mode)
    bundle = bundle_files(guard, actual_bundle)
    receipt = b'{"fixture_stop_only":true}\n'
    case = dict(schema='community-00001-h4-inactive-seat-stage/1', seat='seat-a',
                run='a'*64, volume='vol-'+'1'*17, root_volume='vol-'+'2'*17,
                node='/dev/nvme1n1', decision='b'*64, provider_plan='c'*64,
                stop_readback=sha(receipt), expires=120)
    raw = guard.canonical(case) + b'\n'
    assert case_from(guard, raw, sha(raw), 100) == case
    refuse(lambda: case_from(guard, raw, '0'*64, 100))
    refuse(lambda: case_from(guard, raw, sha(raw), 120))
    same = guard.canonical(case | {'root_volume':case['volume']}) + b'\n'
    refuse(lambda: case_from(guard, same, sha(same), 100))
    with tempfile.TemporaryDirectory() as d:
        root = Path(d).resolve()
        dst = root / 'inactive'
        def op(*, preview=False, path=dst, proof=receipt, fence=None, now=100):
            return install(guard, case, bundle, proof, fence or MockFence(root),
                           preview=preview, destination=path, clock=lambda: now)
        assert op(preview=True)['mode'] == 'read-only-preview' and not dst.exists()
        refuse(lambda: op(proof=b'mismatched'))
        refuse(lambda: op(now=120))
        refuse(lambda: op(fence=MockFence(root,fail_at=3)))
        assert not dst.exists() and not list(root.iterdir())
        assert op()['mode'] == 'root-source-staged-inactive'
        out = dst / 'sources' / 'SHA256SUMS'
        assert out.read_bytes() == bundle[1]['SHA256SUMS']
        assert (dst / 'sources').stat().st_mode & 0o777 == 0o700  # Exact bootstrap contract.
        if verify_sources is not None:
            verify_sources(dst / 'sources')
        inode = out.stat().st_ino
        op()
        assert out.stat().st_ino == inode
        other = root / 'alias'
        other.symlink_to(dst, target_is_directory=True)
        refuse(lambda: op(path=other))
        out.chmod(0o600)
        out.write_bytes(b'tampered')
        refuse(op)
        assert out.read_bytes() == b'tampered'
        # Only disposable fixture cleanup needs writable parent directories.
        (dst / 'sources').chmod(0o700)
        dst.chmod(0o700)
    print('PASS: exact inactive source, dry preview, atomic publish, idempotent and eight refusals')

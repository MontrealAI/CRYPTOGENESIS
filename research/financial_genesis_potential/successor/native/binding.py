"""Bind the current main Ledger, inserting one TEST-only extension point in a disposable copy."""
import ctypes.util, hashlib, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent / 'base' / 'main' / 'cryptogenesis'
EXPECTED = '7c35c0c634c11ed8b716de8e0a80382775ee9483d8ed52e89df53f6aac088a29'
MAIN = '4980c5ab5c2266a2675450f4debba27e22a5629b'
sha = lambda raw: hashlib.sha256(raw).hexdigest()
temp = tempfile.TemporaryDirectory(prefix='potential-test-')
pkg = Path(temp.name)/'cryptogenesis'
pkg.mkdir()
MODULES = '__init__ reader_identity codec native_accounts state_pages crypto ledger certified_time evm_storage_tree evm_storage wallet_storage wallet node archive custody monetary_treasury _evp'.split()
for f in [BASE/(n+'.py') for n in MODULES]:
    (pkg/f.name).write_bytes(f.read_bytes())
src = (pkg/'ledger.py').read_bytes()
if sha(src)!=EXPECTED or src.count(b'expected_supply = self._supply\n')!=1:
    raise ValueError('unrecognized native runtime')
# An unextended Ledger retains every original check, including constant supply.
patch = src.replace(b'expected_supply = self._supply\n',
 b'expected_supply = self._supply\n        if hasattr(self, "_potential_test_supply"):\n            expected_supply = self._potential_test_supply(candidate)\n')
(pkg/'ledger.py').write_bytes(patch)
sys.path.insert(0, temp.name)
from cryptogenesis import ledger as L
from cryptogenesis.codec import canonical, loads, digest
if Path(L.__file__).resolve() != (pkg/'ledger.py').resolve():
    raise ValueError('unexpected package')
def crypto():
    library = ctypes.util.find_library('crypto')
    if library and not Path(library).is_absolute():
        import sysconfig
        library=next((str(p) for d in ('/lib','/usr/lib') if (p:=Path(d)/sysconfig.get_config_var('MULTIARCH')/library).exists()),None)
    return L.OpenSSLCrypto(memory_library=library)

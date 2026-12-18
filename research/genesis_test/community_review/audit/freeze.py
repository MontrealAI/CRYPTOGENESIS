"""Generate a retrospective lab record. No opening authorization."""
from source import BASE,TIP,sources
from review import Path,raw,read,sha,require
import sys
base=Path(sys.argv[1])
diff,patch=sources(base)
(base/'diff.json').write_bytes(raw(diff))
(base/'core.patch').write_text(patch)
d=read(base/'history.json')
cfg={k:d[k] for k in ['chain','genesis','policy','pin']}
seats={n:{s:sha(raw(read(base/(s+'.json'))[n])) for s in ['before','settled','reopened']} for n in cfg['genesis']['validators']}
inputs={str(p.relative_to(base)):sha(p.read_bytes()) for p in base.rglob('*') if p.is_file() and p!=base/'build.json'}
def files(root):
    return {str(p.relative_to(root)):sha(p.read_bytes()) for p in root.rglob('*') if p.is_file()}
assets=files(Path('web'))
require(assets==files(base/'web'),'asset drift')
artifacts={p.name:sha(p.read_bytes()) for p in Path('inputs').iterdir() if p.name.startswith(('SOVEREIGN-NODE-P1-','Browser-Genesis-Native-'))}
config=dict(schema='community-test-evidence-1',scope='isolated Experimental TEST',baseline=BASE,integrated=TIP,
    community_00001=dict(genesis=None,approved_platforms=[],approved_validators=[],approval='HOLD'),
    profile_sha256=sha(raw(cfg)),genesis_sha256=sha(raw(cfg['genesis'])),chain=cfg['chain'],witness_pin=cfg['pin'],
    platform='Linux x86_64 Debian 13',seats=seats,inputs=inputs,packages=artifacts,
    chromium=sha(Path('chromium').read_bytes()),browser_worker=sha(raw(assets)),
    validator_executable=sha(Path(sys.executable).read_bytes()),
    validator_entry=inputs['audit/seat.py'],verifier=inputs['audit/review.py'],
    toolchain='CPython 3.12.16 / zlib 1.4 / OpenSSL 3.5.10 / Chromium 158.0.8127.0',
    extra_files={p:sha(Path(p).read_bytes()) for p in ['/usr/bin/openssl','/usr/lib/x86_64-linux-gnu/libz.so.1',
        '/usr/lib/x86_64-linux-gnu/libzstd.so.1','NODE-P1/lib/libcrypto.so.3','NODE-P1/lib/libssl.so.3','NODE-P1/FILES.sha256']},
    provenance='Git trees and local byte measurements. No publisher or independent operator signature.')
(base/'build.json').write_bytes(raw(config))
print(sha(raw(config)))

"""Disposable-only bridge from browser/gateway mailbox to exact GuardedRound.
Simulated stdio channel endpoints, authentic stock native seals and witnesses.
No operational field launcher, AWS, or real signer keys.
"""
import os
from pathlib import Path
repo = Path(os.environ['COMPOSED_REPO'])
src = repo/'research/genesis_test/browser_visitor_field/guided/reconciliation/guided_integration.py'
fixture = repo/'research/genesis_test/browser_visitor_https/fixture.py'
source = src.read_text()
old = "exec(compile(prefix,str(fixture),'exec'))"
assert source.count(old)==1
source = source.replace(old, "exec(compile(prefix,str(fixture),'exec')); exec(compile(Path(os.environ['SYNTHETIC_GUARDED']).read_text(),'<disposable-guarded-bridge>','exec'))")
exec(compile(source,str(src),'exec'))

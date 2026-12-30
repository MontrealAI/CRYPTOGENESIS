"""Prepare a reproducible, isolated installed R3.18 research profile from the exact #439 runtime.

The derived runtime is not an approved production installation. It never packages the private review or raw histories.
"""
from pathlib import Path
from hashlib import sha256
from base64 import urlsafe_b64encode
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
import json,sys
ROOT=Path(__file__).resolve().parent
R=ROOT/'runtime'; O=ROOT/'dist'; O.mkdir(exist_ok=True)
BASE='f36645fb058d0e0ef8cee5a93a5dda06b09229d6'
COMMIT='3ffdb0f1143f022672b7def413111f3bf6a7cfa3'
EDITION='ec014c285cc6d027032bebac26a2057db791bb56eba25cd7014383c3a7e3b843'
def read(p,expected):
    b=p.read_bytes()
    if sha256(b).hexdigest()!=expected:raise ValueError('input differ '+str(p))
    return b.decode()
def once(s,a,b):
    if s.count(a)!=1:raise ValueError('ambiguous patch anchor')
    return s.replace(a,b,1)

def build_inputs():
    p=R/'cryptogenesis/ledger.py'
    s=read(p,'5dc04e368d1d13022c14bf10addf37ca78e68a2da2fdd2709f13c0bc8faad500')
    start=s.index('                if kind == "replace_validator":\n                    old = state["validators"].pop')
    stop=s.index('            state["governance_nonce"] += 1',start)
    original=s[start:stop]
    # Route the native already-authorized replacement and the separately authorized
    # R3.18 Class-C replacement through the exact same effects. Legacy rotation retains its own effects.
    replacement='''                if kind == "replace_validator":
                    self._authorized_validator_replacement_effects(state, payload, replacement)
                else:
                    incoming = payload["validator"]
                    old = state["validators"][incoming]
                    if "revoked_validator_keys" in state:
                        removed = set(old["keys"].values()) - set(replacement["keys"].values())
                        revoked = {digest("revoked-validator-key", key) for key in removed}
                        state["revoked_validator_keys"] = sorted(revoked.union(state["revoked_validator_keys"]))
                    state["validators"][incoming] = deepcopy(replacement)
'''
    helper='''    @staticmethod
    def _authorized_validator_replacement_effects(state, payload, replacement):
        """Internal mutation only. Caller must have verified its full authority, policy and possession.
        No envelope admission, vote, nonce, epoch or signature acceptance in this helper.
        """
        old = state["validators"].pop(payload["outgoing"])
        state["retired_validators"] = sorted([*state["retired_validators"], payload["outgoing"]])
        incoming = payload["incoming"]
        if "validator_payees" in state:
            del state["validator_payees"][payload["outgoing"]]
            state["validator_payees"][incoming] = payload["payee"]
        if "revoked_validator_keys" in state:
            removed = set(old["keys"].values()) - set(replacement["keys"].values())
            revoked = {digest("revoked-validator-key", key) for key in removed}
            state["revoked_validator_keys"] = sorted(revoked.union(state["revoked_validator_keys"]))
        state["validators"][incoming] = deepcopy(replacement)

'''
    s=once(s,original,replacement)
    s=once(s,'    def _apply(self, state: dict, item: dict, height: int) -> None:',helper+'    def _apply(self, state: dict, item: dict, height: int) -> None:')
    compile(s,str(p),'exec')
    p.write_text(s)
    p=R/'membership_lab.py'
    s=read(p,'fc11688a88a6548863a834df6c18d024739c145587cbb7fd83551b83ab18cac7')
    s=once(s,"PREFIX='SOVEREIGN-R318-LOCAL-MEMBERSHIP-TEST-'", "PREFIX='SOVEREIGN-R318-INSTALLED-COMPOSED-TEST-'")
    start=s.index("        old=state['validators'].pop(out)")
    stop=s.index("        state['governance_nonce']",start)
    s=once(s,s[start:stop],'''        L.Ledger._authorized_validator_replacement_effects(state, {'outgoing':out,'incoming':inc}, data['policy'])
''')
    s=once(s,'class MembershipTrial(NetworkTrial):','class MembershipTrial(NetworkTrial):\n    fresh = c.ComposedTrial.fresh')
    s=once(s,'from composed_lab import claim, roster_pin, verify_checkpoint, CHECKPOINT, FRESHNESS, nonce_valid','from composed_lab import claim, roster_pin, verify_checkpoint, CHECKPOINT, FRESHNESS, nonce_valid, verify_fresh, accept_fresh\nfrom research.genesis_test.constitutional_experiment.newnet import program')
    c=read(R/'composed_lab.py','df7226a6e863eb5105b208b1ae1b5279b5bfa07e4cc001754cbfc259085c7378')
    pfx=c[c.index("        t.do('owner',{'ref':'network-funding'"):c.index('        for i in range(1,5): e.add(t,i,ready=(i==4))')]
    pfx=once(pfx,'        paid=t.ledger.tip','        paid=t.ledger.tip; paid_height=t.ledger.height')
    pfx=once(pfx,"e.read(root/'4')['receipt']","e.read(root/str(paid_height))['receipt']")
    # The existing composed participant and compute path now executes on the same
    # membership-enabled chain, prior to ordinary governance and validator handoff.
    first=s.index("        t.do('owner',{'ref':'fund'")
    last=s.index('        for i in range(1,5): e.add(t,i,ready=(i==4))',first)
    s=once(s,s[first:last],pfx)
    s=once(s,"supply_atoms=str(10**18),refusals=t.failures","supply_atoms=str(10**18),native_wasm_receipts=len(result['receipts']),wallet_recovery_height=paid_height+2,freshness_records=2,refusals=t.failures")
    compile(s,str(p),'exec');p.write_text(s)
    cli='''"""Disposable TEST launcher; never joins existing networks."""
import argparse
from pathlib import Path
from types import SimpleNamespace
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('mode',choices=('run','verify'))
    p.add_argument('root',type=Path)
    p.add_argument('source',type=Path)
    p.add_argument('--origin');p.add_argument('--tip');p.add_argument('--height',type=int);p.add_argument('--checkpoint-pin')
    a=p.parse_args()
    import membership_lab as lab
    if a.mode=='run': lab.main(a.root,a.source)
    else:
        if not (a.origin and a.tip and a.height and a.checkpoint_pin):p.error('externally authenticated pins required')
        import verify_membership;verify_membership.check(a)
if __name__=='__main__': main()
'''
    (R/'r318_installed_cli.py').write_text(cli)
def build_wheel():
    # Explicitly allow only canonical source paths, required data and the selected experimental modules.
    files={}
    for sub in ('cryptogenesis','sovereign_compute','research/operational_sovereignty/engine','research/genesis_test/constitutional_experiment/newnet'):
        for p in sorted((R/sub).rglob('*')):
            if p.is_file() and not p.is_symlink() and not any(x=='__pycache__' or x.startswith('.') for x in p.relative_to(R).parts) and p.suffix in {'.py','.js','.mjs','.cjs','.json','.wasm','.wat','.html','.css','.txt','.md','.svg'}:
                files[str(p.relative_to(R))]=p.read_bytes()
    for n in ('mixed_r318.py','transport_lab.py','recovery_profile.py','composed_lab.py','membership_lab.py','verify_membership.py','r318_installed_cli.py'):
        files[n]=(R/n).read_bytes()
    assert all('private-source' not in n for n in files)
    manifest={'source_commit':COMMIT,'base_commit':BASE,'review_source_commitment':EDITION,'status':'isolated valueless experimental qualification only','files':{n:sha256(b).hexdigest() for n,b in sorted(files.items())}}
    files['r318_installed_manifest.json']=(json.dumps(manifest,sort_keys=True,separators=(',',':'))+'\n').encode()
    name='sovereign_r318_installed_lab';version='8.8.8+r318.test1'
    dist=f'{name}-{version}.dist-info/'
    files[dist+'METADATA']=(f'Metadata-Version: 2.4\nName: {name.replace("_","-")}\nVersion: {version}\nSummary: Isolated R3.18 valueless laboratory; not approved deployment\nRequires-Python: >=3.12\n').encode()
    files[dist+'WHEEL']=b'Wheel-Version: 1.0\nGenerator: r318-isolated-research\nRoot-Is-Purelib: true\nTag: py3-none-any\n'
    files[dist+'entry_points.txt']=b'[console_scripts]\nr318-qualification = r318_installed_cli:main\n'
    records=[]
    for n,b in sorted(files.items()):
        enc=urlsafe_b64encode(sha256(b).digest()).rstrip(b'=').decode()
        records.append(f'{n},sha256={enc},{len(b)}')
    files[dist+'RECORD']=('\n'.join(records+[dist+'RECORD,,'])+'\n').encode()
    fn=f'{name}-{version}-py3-none-any.whl'
    out=O/fn
    with ZipFile(out,'w',compression=ZIP_DEFLATED,compresslevel=9) as z:
        for n,b in sorted(files.items()):
            zi=ZipInfo(n,date_time=(2026,1,1,0,0,0));zi.external_attr=0o644<<16;zi.compress_type=ZIP_DEFLATED
            z.writestr(zi,b,compress_type=ZIP_DEFLATED,compresslevel=9)
    print(out.name,sha256(out.read_bytes()).hexdigest(),len(files),flush=True)
    return out
if __name__=='__main__':
    if '--rebuild-only' not in sys.argv:build_inputs()
    build_wheel()

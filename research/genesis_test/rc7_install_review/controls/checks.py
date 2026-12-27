"""Additional offline checks against the installed program."""
from pathlib import Path
import os,sys,subprocess,tempfile,shutil,json,unittest
BASE=Path(__file__).resolve().parents[1]
def main(app,mode):
    sys.path.insert(0,str(app))
    import node
    node.integrity()
    sys.path.insert(0,str(BASE/'controls'))
    if mode=='signers':
        os.chdir(app/'runtime')
        from qualification import device_broker,cross_round_signer
        from tests import test_device_signer_continuity
        node.need(Path(device_broker.__file__).resolve().is_relative_to(app/'runtime'),'signer')
        suite=unittest.defaultTestLoader.loadTestsFromModule(test_device_signer_continuity)
        r=unittest.TextTestRunner(verbosity=2).run(suite)
        node.need(r.wasSuccessful() and r.testsRun==4 and not r.skipped,'signer continuity')
        v=cross_round_signer.assess()
        node.need(v['cases']==240 and v['accepted']+v['refused_unchanged']==240 and
                  v['accepted']==v['accepted_idempotent'] and v['refused_unchanged']>0
                  and v['existing_signature_replays']>0,'cross-round signer')
        return dict(continuity_tests=4,**{k:v[k] for k in ['cases','accepted','refused_unchanged',
                                                    'accepted_idempotent','existing_signature_replays']})
    if mode=='partition':
        sys.path.insert(0,str(BASE/'source/constitutional_testnet'))
        import peer_trial
        with tempfile.TemporaryDirectory() as work:
            return peer_trial.run(Path(work)/'peers',0,'629ff7ea3f0a60fb6fbcefb4d3803de4ae0be136',minimum_height=12,pause=0)
    node.need(mode=='negative','test mode')
    anchor='b13e7c7f83259f708ce3610183421c56e8f6289c7954c59d02e6fe594f6232a3'
    proof=BASE/'evidence/hosted/public'
    def run(folder,pin):
        return subprocess.run([sys.executable,'-ISB',app/'node.py','observer',folder,pin],capture_output=True,timeout=90)
    node.need(run(proof,anchor).returncode==0,'baseline')
    cases=['wrong-pin','missing','reordered','terminal','checkpoint']
    for c in cases:
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)/'public'
            shutil.copytree(proof,folder,copy_function=shutil.copyfile)
            if c=='missing': (folder/'2.json').unlink()
            if c=='reordered': shutil.copyfile(folder/'1.json',folder/'2.json')
            if c=='terminal': shutil.copyfile(folder/'1.json',folder/'4.json')
            if c=='checkpoint': shutil.copyfile(folder/'policy.json',folder/'checkpoint.json')
            result=run(folder,'0'*64 if c=='wrong-pin' else anchor)
            node.need(result.returncode==1 and not result.stdout,'unexpected receipt handling')
    return dict(valid_baseline=True,refused=cases)
if __name__=='__main__':
    print(json.dumps(main(Path(sys.argv[1]).resolve(strict=True),sys.argv[2]),sort_keys=True))

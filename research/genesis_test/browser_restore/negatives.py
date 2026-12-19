"""Replay refusal tests on private copies of public evidence."""
import json, pathlib, subprocess, sys, tempfile, shutil
root=pathlib.Path(__file__).resolve().parent
with tempfile.TemporaryDirectory() as d:
    path=pathlib.Path(d)
    (path/'candidate').symlink_to(root/'candidate')
    shutil.copy(root/'verify.py',path)
    shutil.copytree(root/'proof',path/'proof')
    def run(expect,reason=None):
        p=subprocess.run([sys.executable,'-ISB',path/'verify.py',sys.argv[1]],capture_output=True)
        if (p.returncode==0)!=expect: raise ValueError('unexpected replay result')
        if reason and (p.returncode!=1 or not p.stderr.rstrip().endswith(('ValueError: '+reason).encode())):
            raise ValueError('unexpected refusal reason')
    run(True)
    for name,keys,value in [
        ('replay',['chain'],'different'),
        ('replay',['rows',3,'epoch'],1),
        ('replay',['rows',3,'fees'],10),
        ('replay',['rows',3,'validators'],[]),
        ('replay',['rows',3,'governance_nonce'],1),
        ('replay',['rows',3,'seal'],'changed'),
        ('replay',['rows',3,'extra'],True),
        ('pins',['chain'],'different'),
        ('restored',['owner','balance'],85),
        ('restored',['second','amount'],6),
        ('replay',['rows',3,'ids'],[]),
        ('history',['seals',3,'native_block','certificate'],{}),
        ('history',['receipts',2],[]),
        ('history',['checkpoints',3,'statement','height'],5)]:
        file=path/'proof'/(name+'.json')
        data=file.read_bytes()
        row=json.loads(data)
        target=row
        for key in keys[:-1]:target=target[key]
        if keys[-1]!='extra' and target[keys[-1]]==value:raise ValueError('ineffective mutation')
        target[keys[-1]]=value
        file.write_text(json.dumps(row))
        reason=None
        if name=='replay' and keys[-1]!='ids':
            reason='reported chain' if keys==['chain'] else 'native replay row'
        run(False,reason)
        file.write_bytes(data)
        print('refused',name,keys)
    run(True)

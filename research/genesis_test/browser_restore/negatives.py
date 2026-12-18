"""Replay refusal tests on private copies of public evidence."""
import json, pathlib, subprocess, sys, tempfile, shutil
root=pathlib.Path(__file__).resolve().parent
with tempfile.TemporaryDirectory() as d:
    path=pathlib.Path(d)
    (path/'candidate').symlink_to(root/'candidate')
    shutil.copy(root/'verify.py',path)
    shutil.copytree(root/'proof',path/'proof')
    def run(expect):
        p=subprocess.run([sys.executable,'-ISB',path/'verify.py',sys.argv[1]],capture_output=True)
        if (p.returncode==0)!=expect: raise ValueError('unexpected replay result')
    run(True)
    for name,keys,value in [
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
        if target[keys[-1]]==value:raise ValueError('ineffective mutation')
        target[keys[-1]]=value
        file.write_text(json.dumps(row))
        run(False)
        file.write_bytes(data)
        print('refused',name,keys)
    run(True)

"""Signer-free negative controls. Only the common history checks use a historical clock."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import tempfile
from cryptogenesis import codec
from audit import historical, audit


def run(root):
    pins, when = historical(root)
    def refuse(label, expected, at=when):
        try:
            with redirect_stdout(StringIO()):
                audit(root,expected,at)
        except (ValueError, FileNotFoundError):
            print('REFUSED',label)
            return
        raise RuntimeError(label)
    with redirect_stdout(StringIO()):
        audit(root,pins,when)
    refuse('expired',pins,when+3601)
    refuse('wrong history',dict(pins,history='0'*64))
    refuse('unexpected replacement',dict(pins,entrant='0'*64))
    refuse('unsupported gap claim',dict(pins,duty_heights=[1,2,3]))
    refuse('same payment twice',dict(pins,after=pins['before']))
    for file in ('5.json','before.json','seal-6.json'):
        path = root/file
        raw = path.read_bytes()
        if file=='5.json':
            path.unlink()
        elif file=='before.json':
            path.write_bytes((root/'after.json').read_bytes())
        else:
            seal = codec.loads(raw)
            votes = seal['precommits']['signatures']
            votes['validator-3'] = votes.pop('validator-4')
            path.write_bytes(codec.canonical(seal))
        refuse(file,pins)
        path.write_bytes(raw)


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as temp:
        run(Path(temp))

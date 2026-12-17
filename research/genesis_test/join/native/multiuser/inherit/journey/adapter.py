from pathlib import Path
import hashlib
here=Path(__file__).resolve().parent


def adapt(root):
    target=root/'strict.py'
    source=target.read_text()
    before=source.index('def expression(')
    end=source.index('def strict_request(')
    source=source[:before]+(here/'branch.py').read_text()+source[end:]
    source=source.replace('cost = expression(contract["module"])',
        'cost = expression(contract["module"], [r["caller"],r["operation"],*r["args"]])')
    source=source.replace('a straight\n    # line at return. No second basic block is admitted by this decoder.',
        'the executed path at return for the measured cases.')
    assert 'cost = expression(contract["module"],' in source
    target.write_text(source)
    return {f.relative_to(root).as_posix():hashlib.sha256(f.read_bytes()).hexdigest()
            for f in sorted(root.rglob('*')) if f.is_file()}

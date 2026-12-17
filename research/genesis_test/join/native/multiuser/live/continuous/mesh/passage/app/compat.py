"""Retain the v1 viewer manifest across both parsing and stream verification."""
from hashlib import sha256
from pathlib import Path


def patch(web):
    path=Path(web)/'watch.js'
    if sha256(path.read_bytes()).hexdigest()!='7ce3db04c6cf9bc397b926974fc609c856974e4c991708bf465fc9285671852f':
        raise ValueError('Require the first linked viewer build')
    script=path.read_text(encoding='utf-8')
    script=script.replace('  const raw=hint?null:await routes.proof(root)',
                          '  let raw=hint?null:await routes.proof(root)')
    script=script.replace('   m=manifestOf(raw||await blockText(location.origin,root,state))',
                          '   if(raw===null)raw=await blockText(location.origin,root,state)\n   m=manifestOf(raw)')
    path.write_text(script,encoding='utf-8')


if __name__=='__main__':
    import sys
    patch(Path(sys.argv[1]))

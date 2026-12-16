"""Explicit Linux native operator reference. Only for the disposable lab controller."""
import os
from pathlib import Path
import port
from importlib.metadata import version


class Control:
    def __init__(self,root):
        assert version('wasmtime')=='51.0.0'
        self.roles={}
        self.retired=set()
        self.path=root.parent/'native-control'
        self.path.mkdir(mode=0o700)
        self.source=(root/'field.py').read_text()

    def invoke(self,name,args):
        if name in self.retired:
            raise ValueError('Retired actor')
        if name not in self.roles:
            if args[0] not in ('seat','party','council'):
                raise ValueError('Requires initialization')
            ctx={'__name__':'reference'}
            exec(Path(port.__file__).read_text(),ctx)
            exec(self.source,ctx)
            self.roles[name]=ctx
        ctx=self.roles[name]
        original=Path.cwd()
        try:
            os.chdir(self.path)
            if args[0]=='retire':
                seat=ctx['actor']
                assert seat.identity==name and seat.db is None
                seat.store.close()
                seat.queue.close()
                self.retired.add(name)
                del self.roles[name]
                return True
            return ctx['dispatch'](*args)
        finally:
            os.chdir(original)

    async def bind(self,page):
        await page.expose_function('referenceCall',self.invoke)
        await page.evaluate("""()=>{
          window.proxySeat=name=>{
            const f=(...args)=>referenceCall(name,args)
            f.close=()=>f('retire')
            return f
          }
          let remaining=[...names,'gov']
          role=()=>proxySeat(remaining.shift())
        }""")

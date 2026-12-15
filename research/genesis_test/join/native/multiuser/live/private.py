from pathlib import Path
def prepare(root):
    here=Path(__file__).resolve().parent
    worker=(root/'worker.js').read_text().replace("  return py\n","  py.runPython(await(await fetch('fixture.py')).text())\n  return py\n")
    (root/'fixture.js').write_text(worker)
    (root/'fixture.py').write_bytes((here/'fixture.py').read_bytes())
    runtime=(root/'runtime.js').read_text().split('const delay')[0]
    runtime=runtime.replace('function role()', 'function sharedFixtures()').replace("'worker.js'","'fixture.js'")
    lab=root/'lab.js'
    lab.write_text(runtime+lab.read_text().replace(""" for(const n of names)wallets.push(role())
 gov=role()""",""" const shared=sharedFixtures()
 let tail=Promise.resolve()
 const fixture=n=>(...args)=>tail=tail.then(()=>shared(n,...args))
 for(const n of names)wallets.push(fixture(n))
 gov=fixture('gov')""").replace("for(const n of roster)validators.push(role())","for(const n of roster.slice(0,4))validators.push(role())"))

"""Build the integrated private TEST kit without modifying either predecessor."""
from adapter import adapt,here
import hashlib,os,sys,tempfile,shutil,json
from pathlib import Path
parent=here.parent
sys.path.insert(0,str(parent/'survive'))
import kit
from kit import edit
from compare import laboratory

# Archive team input from 33f960ee376c87656663011e9f65968208c7106a.
def shared(name):
    data=(Path(os.environ['FLAG'])/name).read_bytes()
    if hashlib.sha256(data).hexdigest()!={
        'operations.py':'4d5637a974305dfd30c5726a28f98c7f5bafc0b57045e828660264ca2443cc67',
        'phone.js':'397efbb4474476e95632765b5769a2e8532b4ac9acdf202ebccaf62af2db116c'}[name]:
        raise ValueError('Unexpected archive adapter')
    return data.decode()


def build(root):
    root=Path(root).resolve()
    kit.build(root)
    with tempfile.TemporaryDirectory() as tmp:
        lab=Path(tmp)
        laboratory(lab)
        adapt(lab)
        for name in ['strict.py','lab.js','lab.html']:
            shutil.copy(lab/name,root)
        worker=root/'worker.js'
        header=(lab/'worker.js').read_text().split('importScripts(')[0]
        worker.write_text(header+worker.read_text())
        edit(worker,"  py.runPython(await(await fetch('field.py'))",
            "  py.runPython(await(await fetch('strict.py')).text())\n  py.runPython(await(await fetch('field.py'))")
    edit(root/'lab.js',' validators[i].close()', " if(i!==3)await validators[i].close()")
    # Don't initialize signing workers for future replacements at genesis.
    edit(root/'lab.js','for(const n of roster)validators.push(role())',
         'for(const n of roster.slice(0,4))validators.push(proxySeat(n))')
    edit(root/'lab.js'," const tx=await gov('motion'",
         """ if(validators[k])throw Error('Incoming signer already active')
 validators[k]=proxySeat(roster[k])
 seats[roster[k]]=await validators[k]('seat',roster[k])
 const tx=await gov('motion'""")
    field=root/'field.py' 
    stream=(parent/'survive/stream.py').read_text()
    operations=shared('operations.py')
    # Take the new event decoder and signer. The original bulk decoder stays out.
    operations=operations[:operations.index('    if op == "sync_wallet"')] + operations[operations.index('    if op in ("quote_job"'):]
    field.write_text('\n'.join([(kit.web/'field.py').read_text(),(parent.parent/'candidate/extension.py').read_text(),
        operations,(parent/'progression.py').read_text(),stream,(here/'mission.py').read_text()]))
    edit(field,"or 'native_compute' in data['genesis']","or 'evolution_registry' not in data['genesis']")
    edit(field,"            if tx['kind'] not in ('transfer', 'sponsor_account'):", """
            if tx['kind']=='compute' and tx['payload']['action'] in ORDINARY:
                event=job_row(tx,dict(ids=[txid],settlements=[settlement],certificate=block['certificate']),0,height)
                job=advanced.state['compute']['jobs'][event['job']]
                if self.owner in [job[k] for k in ('sponsor','worker','reviewer','arbiter')]:
                    self.recent.append(event)
                if self.selected==txid:
                    self.found=event
                continue
            if tx['kind'] not in ('transfer', 'sponsor_account'):""")
    edit(field,"('send','grant','identify')","('send','grant','identify','quote_job','sign_job','reconcile_work')")
    edit(field,'activity=list(self.recent), found=self.found,',"""activity=list(self.recent), found=self.found,
                    enabled=bool(self.current.compute_config()),jobs=self.current.state.get('compute',{}).get('jobs',{}),""")
    app=root/'phone.js'
    ui=shared('phone.js')
    edit(app,'const dictionary={',ui[ui.index('const dictionary={'):ui.index(' balance:[')])
    edit(app,"const events=$('events');", "renderJobs()\n const events=$('events');")
    edit(app,"l.textContent=grant?", "l.textContent=p.kind==='job'?t(p.action)+' · '+p.job:grant?")
    edit(app,"r.textContent=(incoming?", "r.textContent=p.kind==='job'?'#'+p.height+' ›':(incoming?")
    edit(app,"$('sum').textContent=p.amount", "$('sum').textContent=p.kind==='job'?t(p.action):p.amount")
    edit(app,"+p.to+' · '", "+(p.job||p.to)+' · '")
    edit(app,"$('confirmed').textContent=", "$('confirmed').textContent='TEST · '+short(cfg.pins.chain)+' · '+")
    edit(app,"$('cost').textContent=", "$('previewTo').textContent=dest?tr('To ','À ')+dest:''\n $('cost').textContent=")
    edit(app,"boot().catch", (here/'jobs.js').read_text()+'\nboot().catch')
    index=root/'index.html'
    edit(index,'<p id="cost">','<p id="previewTo"></p><p id="cost">')
    edit(index,'</nav>', '<button id="fund" data-i="job_commission" disabled></button></nav>')
    edit(index,'<section id="history"',(here/'jobs.html').read_text()+'\n<section id="history"')
    with (root/'phone.css').open('a') as f:
        f.write((here/'jobs.css').read_text())
    return {p.relative_to(root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
             for p in sorted(root.rglob('*')) if p.is_file()}


if __name__=='__main__':
    print(json.dumps(build(sys.argv[1]),indent=2))

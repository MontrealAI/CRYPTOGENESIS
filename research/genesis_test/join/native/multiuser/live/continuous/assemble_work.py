"""Apply the participant receipt fixes to the exact previously qualified client."""
import hashlib
import json
from pathlib import Path
import sys
from assemble_room import HERE,assemble,update


def build(kit,site):
    assemble(kit,site)
    if (site/'build.json').read_bytes()!=(HERE/'evidence/client.json').read_bytes():
        raise ValueError('Wrong parent build')
    client=site/'client'
    def edit(name,before,after):
        path=client/name
        path.write_text(update(path.read_text(),before,after))

    # Read only the Job that this specific certified event touched. An unrelated
    # transaction must never inherit the fixture Job's state.
    edit('field.py',".get('jobs',{}).get(WORK)))",
         ".get('jobs',{}).get(terms.get('job'))))")
    edit('port.py','if tx["kind"] != "transfer":\n            raise ValueError("This transaction is not a payment")',
         '''if tx["kind"] not in ("transfer","sponsor_account"):
            raise ValueError("Expected a payment or a grant")''')
    edit('port.py','to=tx["payload"]["to"], sender=tx["actor"], fee=tx["payload"]["fee"],',
         '''kind=tx["kind"], to=tx["payload"]["account" if tx["kind"]=="sponsor_account" else "to"],
            sender=tx["actor"], fee=tx["payload"]["fee"],''')
    p='phone.js'
    edit(p,"document.createElement(grant?'div':'button')","document.createElement('button')")
    edit(p,"+(grant?'':'  ›')","+'  ›'")
    edit(p,"if(!grant){b.disabled=busy;","{b.disabled=busy;")
    edit(p," const payments=view.activity.filter(p=>p.kind==='transfer').reverse()\n $('verify').disabled=busy||!payments.length",
         " $('verify').disabled=busy||!view.activity.length")
    edit(p,"view.activity.filter(x=>x.kind==='transfer').at(-1)","view.activity.at(-1)")
    edit(p,"details:['Payment proof','Preuve de paiement']","details:['Receipt details','Détails du reçu']")
    edit(p,"if(stored){source=stored.mode||'existing';await open()}","if(stored){source='existing';await open()}")
    edit(p,"'Finalized · 100 TEST received','Finalisé · 100 TEST reçus'",
         "'Finalized · 100 TEST received. Select Verify for your receipt.','Finalisé · 100 TEST reçus. Sélectionnez Vérifier pour voir votre reçu.'")
    edit(p,"'Get 100 TEST, send a payment and verify the receipt. TEST has no monetary value.','Obtenez 100 TEST, envoyez un paiement et vérifiez le reçu. Les TEST sont sans valeur monétaire.'",
         "'Get TEST → Send → Verify. TEST has no monetary value.','Obtenir des TEST → Envoyer → Vérifier. TEST sans valeur monétaire.'")
    edit('room.js'," if(f.closed!==false", " if(f.online===1||f.online===2)return 'quorum'\n if(f.closed!==false")
    edit('watch.js',"'The signing session has ended.','La séance de signature est terminée.'",
         "'Signing is paused.','La signature est suspendue.'")
    edit('watch.js',"+t(' · Fee ',' · Frais ')+e.fee+' TEST'",
         "+(e.amount?' · '+e.amount+' TEST':'')+t(' · Fee ',' · Frais ')+e.fee+' TEST'")
    sums={str(p.relative_to(client)):hashlib.sha256(p.read_bytes()).hexdigest()
          for p in sorted(client.rglob('*')) if p.is_file()}
    (site/'build.json').write_text(json.dumps(sums,sort_keys=True,indent=2)+'\n')
    print('Participant client',hashlib.sha256((site/'build.json').read_bytes()).hexdigest())


if __name__=='__main__':
    build(*map(Path,sys.argv[1:]))

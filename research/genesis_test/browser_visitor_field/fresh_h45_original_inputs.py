"""Read original private inputs in memory. Never create a chain or a signer."""
from io import BytesIO
from zipfile import ZipFile
from fresh_h45_history import PORT,cid
from fresh_h45_provider import SEATS,H3,GENESIS,digest
from fresh_h45_link import need,fingerprint
from fresh_h45_expected import original
from fresh_h45_preflight_inputs import REVIEW,WAL_SOURCE
from fresh_h45_receipts import check_floor
from payment_boot_delivery import decode
from h3_payment_readback import certified_funded_floor

OUTER='44b14ba8a63199061d5b52e00ad8832c764762f3ef48bfe290117fd830e8de90'
INDEX='fc57f47d19bffc0fb217196ad21b574f19bb63789bd8515066a60a3066d95712'
OLD='eacce35b32961837cdca14478c5c9578ddbdef5f2ceda2de641c0e4e399da1d6'
CURRENT='a06a42ccebf2c7fdde0c5756e757975e762928b6ae0b46373ef15fc7f091fa9e'
PROOF='c7612ab13cc96ca72b7f1eac4ef283f886ed94958b76d7767dd1ab56ee4d5565'


def load(path,index,wal,devices,backend):
    need(fingerprint(index)==INDEX and fingerprint(wal)==WAL_SOURCE)
    with ZipFile(path) as outer:
        need(outer.namelist().count('return-browser-inputs.zip')==1
             and outer.getinfo('return-browser-inputs.zip').file_size<128<<20)
        inner=outer.read('return-browser-inputs.zip')
    with ZipFile(BytesIO(inner)) as z:
        data=z.read('OUTER-CHECKSUMS')
        need(fingerprint(data)==OUTER and len(set(z.namelist()))==len(z.namelist()))
        hashes={}
        for row in data.decode('ascii').splitlines():
            tag,name=row.split(maxsplit=1)
            need(name not in hashes)
            hashes[name]=tag
        def read(name):
            need(name in hashes and z.getinfo(name).file_size<=32<<20)
            raw=z.read(name)
            need(fingerprint(raw)==hashes[name])
            return raw
        source=read('closed/runtime/port.py')
        prior=read('old-history/pins.json')
        latest=read('historical-proof/pins.json')
        need(fingerprint(source)==PORT and fingerprint(prior)==OLD and fingerprint(latest)==CURRENT)
        prior,latest=decode(prior),decode(latest)
        proof={name:read('native-keyfree/'+name) for name in (
            'SHA256SUMS','proof-pins.json','review.zip','public-profile.json',
            'seal-1.json','seal-2.json','seal-3.json','witnessed-3.json')}
        proof['wal.py']=wal
        need(fingerprint(proof['review.zip'])==REVIEW and fingerprint(proof['proof-pins.json'].strip())==PROOF)
        with ZipFile(BytesIO(proof['review.zip'])) as r:
            roster=decode(r.read('public-role-policies.json'))
        need(set(roster)==set(SEATS)|{'witness-1','witness-2','witness-3','sponsor'})
        checkpoints={}
        for name in hashes:
            if not name.startswith('old-history/objects/'):continue
            raw=read(name)
            need(name=='old-history/objects/'+cid(raw))
            doc=decode(raw)
            if type(doc) is dict and set(doc)=={'approvals','schema','statement'}:
                height=doc['statement']['height']
                need(height in (1,2) and height not in checkpoints)
                checkpoints[height]=doc
        need(set(checkpoints)=={1,2})
    seals=[proof[f'seal-{i}.json'] for i in (1,2,3)]
    funded=certified_funded_floor(proof['public-profile.json'],seals,proof['witnessed-3.json'],
                                  decode(proof['proof-pins.json']),backend)
    head=check_floor(funded)
    old=prior['walletFloor']
    floor=latest['walletFloor']
    need(old['height']==2 and prior['readerPins']==latest['readerPins']
         and digest(checkpoints[1])==prior['readerPins']['head'] and digest(checkpoints[2])==old['head']
         and floor['height']==3 and floor['tip']==H3 and floor['chain']==head.chain_id
         and floor['head']==digest(funded['retained']) and digest(head.genesis)==GENESIS)
    expected,tag=original(funded,index,INDEX,proof['review.zip'],devices)
    archive=dict(original=[decode(b) for b in seals],archived=[checkpoints[1],checkpoints[2]],
                 prior=prior,browser_source=source)
    gate_inputs=dict(proof_bytes=proof,proof_manifest_sha=fingerprint(proof['SHA256SUMS']),
                     seat_index_bytes=index,seat_index_sha=INDEX)
    return dict(funded=funded,backend=backend,expected=expected,expected_pin=tag,
                roster=roster,archive=archive,gate_inputs=gate_inputs),floor

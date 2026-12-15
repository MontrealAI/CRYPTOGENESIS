"""Read-only cross-check of privately authenticated TEST commissioning inputs."""
from pathlib import Path
import re
import sys
import time
from discovery import validate
from engine import codec, data, digest, history, keyless, read, require, scope, sha
from gatewayd import APP, WORKER, EDGE, origin

SOURCE='f1451c5747db481977bc0b1bf2aac89130108ad7'
WHEEL='ddc362a25a0e2c180ce6591ddffa03506b5bedab456c450f81e862fdd58aaaff'
WALLET='3952ae202a7b5c5b3455bec469293e5531d732ce382ae17ad25ac94f75344aaa'
ASSETS={'app.js','fr.html','index.html','style.css','trust.json','verify-payment.html'}
ROLES = 'seat1 seat2 seat3 seat4 incoming newcomer1 newcomer2 shutdown desktop cellular payer recipient gateway1 gateway2 witness'.split()


def commitment(value):
    require(isinstance(value,str) and re.fullmatch('[0-9a-f]{64}',value) and int(value,16),'missing commitment')


def overlap(rows):
    require(set(rows)==set(ROLES),'incomplete roster')
    for row in rows.values():
        require(set(row)=={'from','until','operator','acceptance'} and type(row['from']) is int
                and type(row['until']) is int and 0<row['from']<row['until'],'bad reservation')
        commitment(row['operator'])
        commitment(row['acceptance'])
    for group in (ROLES[:5],ROLES[5:7],['gateway1','gateway2']):
        require(len({rows[k]['operator'] for k in group})==len(group),'shared operator')
    require(all(rows[k]['operator']!=rows['witness']['operator'] for k in ROLES[:-1]),'shared witness')
    start=max(row['from'] for row in rows.values())
    end=min(row['until'] for row in rows.values())
    require(max(start,time.time())<end,'no remaining overlap')
    return start,end


def preflight(folder,expected):
    keyless()
    raw=data(folder/'window.json')
    require(sha(raw)==expected,'unconfirmed window')
    window=codec.loads(raw)
    require(set(window)=={'schema','roster','network','binding','payments','witness_path','infrastructure','decision',
                          'incremental_cents','overage'} and window['schema']=='omega-test-window-v1','unexpected scope')
    require(type(window['incremental_cents']) is int and window['incremental_cents']==0 and
            window['overage'] is False,'cost exposure')
    for k in ('infrastructure','witness_path','decision'):
        commitment(window[k])
    start,end=overlap(window['roster'])
    def pinned(name):
        body=data(folder/(name+'.json'))
        require(sha(body)==window[name],'unconfirmed file')
        return codec.loads(body)
    n=validate(pinned('network'))
    require(n['decision']==window['decision'] and n['expires']>=end,'discovery scope')
    a,b=pinned('binding'),pinned('payments')
    require(a['schema']=='community-test-2' and 'payments_only' not in a and
            a['worker']==WORKER and a['edge']==EDGE and a['assets']['app.js']==APP,'wallet build')
    require(a['source']==SOURCE and a['wheel']==WHEEL and a['wallet_source']==WALLET and
            set(a['assets'])==ASSETS and type(a['grants_per_day']) is int and
            1<=a['grants_per_day']<=10000,'wrong TEST software or grant configuration')
    for value in [a['issuer'],*a['assets'].values()]:
        commitment(value)
    require(all(a[k]==n[k] for k in ('chain','profile','first')),'wallet pins')
    require(codec.canonical(b)==codec.canonical(dict(a,gateway=a['alternate'],alternate=None,
            issuer=None,payments_only=True,grants_per_day=0)),'backup mismatch')
    require(len({origin(a[k]) for k in ('origin','gateway','alternate')})==3,'shared hostname')
    records=window['roster']
    require(all(item['operator']!=records['witness']['operator'] for item in n['paths']),'shared publication')
    profile=read(folder/'profile.json')
    require(scope(profile,n['profile']).chain_id==n['chain'],'wrong chain')
    require(digest(dict(profile=profile,first=read(folder/'1.json')))==a['assets']['trust.json'],
            'mismatched wallet trust file')
    previous=None
    for h,pin in ((1,n['first']),(n['floor_height'],n['floor_sha256'])):
        cp=read(folder/f'{h}.json')
        require(digest(cp)==pin and cp['statement']['height']==h and cp['statement']['issued_at']<=time.time(),
                'wrong numbered checkpoint')
        previous,_=history.authenticate(profile['witness_policy'],profile['witness_pin'],cp,
            at_unix=cp['statement']['issued_at'],minimum_height=h,previous=previous)
    return dict(scope='offline-inputs-only',start=start,end=end,floor=n['floor_height'],field_pass=False)


if __name__=='__main__':
    try:
        folder,pin=sys.argv[1:]
        print(codec.canonical(preflight(Path(folder),pin)).decode())
    except (OSError,ValueError,TypeError,KeyError,AttributeError,OverflowError,IndexError):
        sys.exit('HOLD · check private commitments, overlap, paired bindings and numbered pins')

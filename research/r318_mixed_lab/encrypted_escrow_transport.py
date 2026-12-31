"""Research-only authenticated encrypted entropy-share transport; no PVSS or production claim."""
from pathlib import Path
from tempfile import TemporaryDirectory
from copy import deepcopy
from itertools import combinations
import subprocess,secrets,base64,json,hashlib,hmac
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.exceptions import InvalidTag
from cryptogenesis import crypto,wallet,codec,ledger as L
from registry_escrow_recovery_lab import share_set,share_pin,commitment,recover_value,WITNESSES,FIELD
DOMAIN=b'R318/research/share-transport/1\0'
def b64(b):return base64.b64encode(b).decode('ascii')
def dec(s,n=None):
    b=base64.b64decode(s,validate=True)
    if b64(b)!=s or n is not None and len(b)!=n:raise ValueError('encoding')
    return b
def need(v,msg):
    if not v:raise ValueError(msg)
def cli(*a):return subprocess.check_output(['openssl',*map(str,a)],stderr=subprocess.DEVNULL)
def public(ks):return {a:k.public_key for a,k in ks.items()}
def signatures(c,keys,kind,obj):return wallet.sign_message(c,keys,DOMAIN+kind+codec.canonical(obj))
def verify(c,p,s,kind,obj):
    need(set(p)==set(s) and len(p)==2,'exact dual-family authority')
    need(all(c.verify(a,p[a],s[a],DOMAIN+kind+codec.canonical(obj)) for a in p),'signature')
def keygen(d,role,c,keys,chain):
    priv=d/(role+'.key');pub=d/(role+'.pub')
    cli('genpkey','-algorithm','ML-KEM-768','-out',priv)
    cli('pkey','-in',priv,'-pubout','-outform','DER','-out',pub)
    body=dict(schema=1,chain=chain,holder=role,algorithm='ML-KEM-768',public_der=b64(pub.read_bytes()))
    return priv,body,signatures(c,keys,b'key\0',body)
def derive(ss,h):
    # Bind key, identities and original share hash; the AEAD also binds the complete header.
    return HKDF(algorithm=hashes.SHA256(),length=32,salt=hashlib.sha256(DOMAIN+codec.canonical(h)).digest(),info=DOMAIN+b'aead\0').derive(ss)
def pack(d,c,keys,header,share,public_der):
    with TemporaryDirectory(dir=d) as temp:
        q=Path(temp);p=q/'pub';p.write_bytes(dec(public_der))
        ct=q/'ct';ss=q/'ss'
        cli('pkeyutl','-encap','-pubin','-keyform','DER','-inkey',p,'-out',ct,'-secret',ss)
        kem=ct.read_bytes();secret=ss.read_bytes();need(len(kem)==1088 and len(secret)==32,'ML-KEM-768 lengths')
    header=dict(header,kem_ciphertext=b64(kem))
    nonce=secrets.token_bytes(12)
    body=dict(header=header,nonce=b64(nonce),ciphertext=b64(AESGCM(derive(secret,header)).encrypt(nonce,bytes.fromhex(share),DOMAIN+codec.canonical(header))))
    return dict(body=body,signatures=signatures(c,keys,b'packet\0',body))
def unpack(d,c,sender_public,expected,packet,priv,replay):
    b=packet['body'];h=b['header']
    verify(c,sender_public,packet['signatures'],b'packet\0',b)
    need({k:v for k,v in h.items() if k!='kem_ciphertext'}==expected,'context binding')
    replay_id=hashlib.sha256(DOMAIN+codec.canonical(expected)).digest()
    need(replay_id not in replay,'duplicate committed share context')
    with TemporaryDirectory(dir=d) as temp:
        q=Path(temp);ct=q/'ct';ss=q/'ss';ct.write_bytes(dec(h['kem_ciphertext'],1088))
        cli('pkeyutl','-decap','-inkey',priv,'-in',ct,'-secret',ss)
        secret=ss.read_bytes();need(len(secret)==32,'secret length')
    val=AESGCM(derive(secret,h)).decrypt(dec(b['nonce'],12),dec(b['ciphertext'],82),DOMAIN+codec.canonical(h)).hex()
    need(share_pin(h['chain'],h['parent'],h['epoch'],h['contributor'],h['holder'],val)==h['share_hash'],'original share commitment')
    replay.add(replay_id);return val
def resign(c,keys,p):p['signatures']=signatures(c,keys,b'packet\0',p['body']);return p
def flip(s):
    x=bytearray(dec(s));x[len(x)//2]^=1;return b64(bytes(x))
def main():
    c=crypto.OpenSSLCrypto();chain='synthetic-entropy-transport-test-'+secrets.token_hex(16);parent=hashlib.sha256(chain.encode()).hexdigest()
    keys={w:wallet.new_keys(c,L.PQ_ONLY_ALGORITHMS) for w in WITNESSES}
    refusals=[];public_count=0;envelopes=0;valid=0;wire_sizes=[];results=[]
    def reject(name,fn):
        try:fn()
        except (ValueError,InvalidTag,subprocess.CalledProcessError):refusals.append(name)
        else:raise AssertionError(name)
    with TemporaryDirectory(prefix='share-transport-test-') as tmp:
        d=Path(tmp);km={w:keygen(d,w,c,keys[w],chain) for w in WITNESSES}
        for w,(pr,obj,s) in km.items():
            verify(c,public(keys[w]),s,b'key\0',obj);public_count+=2
            altered=deepcopy(obj);altered['public_der']=km[next(x for x in WITNESSES if x!=w)][1]['public_der']
            reject('unapproved KEM identity substitution',lambda:verify(c,public(keys[w]),s,b'key\0',altered))
        for ep in range(1,4):
            for dealer in WITNESSES:
                original=secrets.token_hex(32);shares=share_set(original);decoded={}
                for holder,val in shares.items():
                    pr,oud,holderproof=km[holder]
                    verify(c,public(keys[holder]),holderproof,b'key\0',oud)
                    h=dict(schema=1,chain=chain,parent=parent,epoch=ep,contributor=dealer,holder=holder,recipient_key=hashlib.sha256(dec(oud['public_der'])).hexdigest(),share_hash=share_pin(chain,parent,ep,dealer,holder,val))
                    packet=pack(d,c,keys[dealer],h,val,oud['public_der']);envelopes+=1;wire_sizes.append(len(codec.canonical(packet)))
                    cache=set();decoded[holder]=unpack(d,c,public(keys[dealer]),h,packet,pr,cache);valid+=1
                    reject('replayed exact committed share',lambda:unpack(d,c,public(keys[dealer]),h,packet,pr,cache))
                    wrong=next(x for x in WITNESSES if x!=holder)
                    reject('wrong receiver private key',lambda:unpack(d,c,public(keys[dealer]),h,packet,km[wrong][0],set()))
                    reject('stale epoch',lambda:unpack(d,c,public(keys[dealer]),dict(h,epoch=ep+1),packet,pr,set()))
                    for field in ('nonce','ciphertext'):
                        p=deepcopy(packet);p['body'][field]=flip(p['body'][field])
                        reject('network altered '+field,lambda:unpack(d,c,public(keys[dealer]),h,p,pr,set()))
                        resign(c,keys[dealer],p)
                        reject('authorized malformed '+field,lambda:unpack(d,c,public(keys[dealer]),h,p,pr,set()))
                    p=deepcopy(packet);p['body']['header']['kem_ciphertext']=flip(p['body']['header']['kem_ciphertext']);resign(c,keys[dealer],p)
                    reject('authorized malformed KEM ciphertext',lambda:unpack(d,c,public(keys[dealer]),h,p,pr,set()))
                    for alg in list(packet['signatures']):
                        p=deepcopy(packet);p['signatures'][alg]=flip(p['signatures'][alg])
                        reject('one-bit native signature mutation',lambda:unpack(d,c,public(keys[dealer]),h,p,pr,set()))
                    changed=pack(d,c,keys[dealer],h,format((int(val,16)+1)%FIELD,'0132x'),oud['public_der'])
                    reject('authenticated but wrong precommitted share',lambda:unpack(d,c,public(keys[dealer]),h,changed,pr,set()))
                for pair in combinations(decoded,2):
                    need(recover_value({w:decoded[w] for w in pair})==original,'recovered original')
                results.append(dict(epoch=ep,dealer=dealer,pairs=3))
        # A valid encrypted share is not a dealer-consistency proof.
        original=secrets.token_hex(32);shares=share_set(original);who=WITNESSES[0];shares[who]=format((int(shares[who],16)+1)%FIELD,'0132x')
        bad=0
        for pair in combinations(shares,2):
            try:rec=recover_value({w:shares[w] for w in pair});good=(commitment(chain,parent,4,who,rec)==commitment(chain,parent,4,who,original))
            except ValueError:good=False
            bad+=not good
        need(bad==2,'inconsistent sharing counterexample')
    from collections import Counter
    report=dict(scope='local common-admin encrypted transfer fixture, not PVSS, independent custody, production or deployment; no claim of universal cryptographic security',epochs=3,dealers=3,valid_authenticated_share_envelopes=valid,original_recovery_pairs=sum(r['pairs']for r in results),native_key_enrollment_signatures=public_count,mutations_refused=len(refusals),refusal_classes=dict(Counter(refusals)),wire_bytes_min=min(wire_sizes),wire_bytes_max=max(wire_sizes),inconsistent_share_pairs=bad,no_signing_or_encryption_key_retained=True)
    print(json.dumps(report,indent=2))
if __name__=='__main__':main()

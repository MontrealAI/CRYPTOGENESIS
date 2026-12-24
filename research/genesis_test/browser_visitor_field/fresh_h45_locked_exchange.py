"""Single-use, non-signing handshake before the existing H45 renewal stream.

The Mac pins the full packet from independently checked provider and disk
evidence. Ubuntu must receive its digest independently of the gateway.
Only fixed public proof fields may travel on the owner connection.
"""
from secrets import token_hex
from fresh_h45_link import need,fingerprint,MAX
from fresh_h45_relay import encode,parse
import re
import fresh_h45_frames as frames

SCHEMA="community-00001-h45-locked/1"


def check(value):
    need(type(value) is str and re.fullmatch('[0-9a-f]{64}',value))


def request(packet,pin,nonce,stop):
    check(pin)
    check(nonce)
    need(type(stop) is int and packet['plan']['stop']['at']==stop and
         set(packet)-{'checkpoint'}=={'plan','decision','rows','manifest','assets'} and
         fingerprint(encode(packet))==pin)
    raw=encode(dict(schema=SCHEMA,packet=packet,nonce=nonce))
    need(len(raw)<=frames.LIMIT)
    return raw


def response(raw):
    return encode(dict(schema=SCHEMA,locked=True,request=fingerprint(raw)))


def controller(stream,packet,pin):
    raw=request(packet,pin,token_hex(32),stream.window.stop)
    frames.send(stream,raw)
    reply=stream.read(512)
    need(reply==response(raw))
    stream.window.left()
    return fingerprint(reply)


def relay(control,peer,run,decision):
    need(control.window.stop==peer.window.stop)
    raw=frames.read(control)
    data=parse(raw)
    packet=data['packet']
    need(packet['plan']['run']==run and fingerprint(encode(packet['decision']))==decision
         and request(packet,fingerprint(encode(packet)),data['nonce'],peer.window.stop)==raw)
    frames.send(peer,raw)
    reply=peer.read(512)
    need(reply==response(raw))
    control.write(reply)


def receive(peer,pin,channel,funded,ttl,clock):
    """Run only after verifying server TLS and the independent channel binding."""
    from fresh_h45_binding import bind_active
    from fresh_h45_provider import digest
    from fresh_h45_receipts import check_floor,scope
    from base64 import b64decode
    check(pin)
    check(channel)
    raw=frames.read(peer)
    data=parse(raw)
    packet=data['packet']
    need(request(packet,pin,data['nonce'],peer.window.stop)==raw)
    plan,decision,rows=(packet[k] for k in ('plan','decision','rows'))
    bind_active(plan,decision,digest(decision),rows,int(clock()))
    if 'checkpoint' in packet:
        from fresh_h45_checkpoint import authenticate
        from cryptogenesis.crypto import OpenSSLCrypto
        need(funded.get('expected_checkpoint')==decision['retained'])
        anchor=authenticate(funded,packet['checkpoint'],decision['retained'],OpenSSLCrypto())
        funded.update(retained=packet['checkpoint'],anchor=anchor)
        del funded['expected_checkpoint']
    need('expected_checkpoint' not in funded)
    head=check_floor(funded)
    need(plan['owner_channel']==channel and plan['sponsor_scope']==digest(scope(funded,ttl))
         and decision['retained']==digest(funded['retained']))
    manifest=b64decode(packet['manifest'],validate=True)
    need(fingerprint(manifest)==plan['gateway_build'] and 0<len(manifest)<=16384)
    page=parse(manifest)
    p=page['profile']
    floor=p['walletFloor']
    need(page['schema']=='omega-private-field-public-1' and page['guidedEndsAt']==peer.window.stop
         and p['genesisSha256']==plan['genesis'] and p['recipient']=='alice'
         and p['sponsorTTLBlocks']==ttl and floor['height']==head.height==3
         and floor['chain']==head.chain_id and floor['tip']==head.tip
         and floor['head']==decision['retained'])
    files=page['files']
    need(len(files)==22 and set(files)==set(packet['assets'])
         and {'index.html','fr.html','entrance.mjs','verify.js','wallet.mjs'}<=set(files))
    assets={k:b64decode(v,validate=True) for k,v in packet['assets'].items()}
    need(all(v and fingerprint(v)==files[k] for k,v in assets.items()))
    peer.window.left()
    peer.write(response(raw))
    return plan,decision,rows,manifest,assets,fingerprint(response(raw))


def pack(plan,decision,rows,manifest,assets,checkpoint=None):
    from base64 import b64encode
    need(fingerprint(manifest)==plan['gateway_build'])
    files=parse(manifest)['files']
    need(len(files)==22 and set(files)==set(assets)
         and all(fingerprint(v)==files[k] for k,v in assets.items()))
    packet=dict(plan=plan,decision=decision,rows=rows,
                manifest=b64encode(manifest).decode('ascii'),
                assets={k:b64encode(v).decode('ascii') for k,v in assets.items()})
    if checkpoint is not None:
        need(fingerprint(encode(checkpoint))==decision['retained'])
        packet['checkpoint']=checkpoint
    pin=fingerprint(encode(packet))
    request(packet,pin,'0'*64,plan['stop']['at'])
    return packet,pin

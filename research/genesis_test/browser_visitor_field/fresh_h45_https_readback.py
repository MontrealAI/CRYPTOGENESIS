"""Ordered, read-only HTTPS verification from the admitted controller network.
Only /session is posted. Keep the ephemeral entry code in local custody.
"""
from http.client import HTTPSConnection
from ipaddress import IPv4Address
import re,ssl,time
from fresh_h45_link import need,fingerprint
from fresh_h45_relay import encode,parse
from fresh_h45_publication import index,read,pin


def request(host,leaf,window,route,limit,*,login=None,cookie=None):
    context=ssl.create_default_context()
    context.minimum_version=ssl.TLSVersion.TLSv1_2
    conn=HTTPSConnection(host,443,timeout=min(8,window.left()),context=context)
    try:
        conn.connect()
        need(fingerprint(conn.sock.getpeercert(binary_form=True))==leaf)
        need(ssl.cert_time_to_seconds(conn.sock.getpeercert()['notAfter'])>window.stop)
        headers={'Accept-Encoding':'identity','Cache-Control':'no-cache'}
        if login is not None:
            need(route=='/session' and cookie is None and re.fullmatch('[A-Za-z0-9_-]{43}',login))
            headers.update({'Content-Type':'application/json','Origin':'https://'+host})
            conn.request('POST',route,encode(dict(code=login)),headers)
        else:
            if cookie is not None:headers['Cookie']=cookie
            conn.request('GET',route,headers=headers)
        res=conn.getresponse()
        need(res.status==200 and not res.getheader('Transfer-Encoding')
             and not res.getheader('Content-Encoding'))
        lengths=res.headers.get_all('Content-Length')
        need(lengths and len(lengths)==1 and lengths[0].isdigit() and 0<int(lengths[0])<=limit)
        raw=res.read(limit+1)
        need(len(raw)==int(lengths[0]))
        window.left()
        if login is None:return raw
        value,=res.headers.get_all('Set-Cookie') or []
        tag,*flags=value.split('; ')
        need(raw==b'{}' and re.fullmatch('omega_private=[0-9a-f]{64}',tag)
             and {'Secure','HttpOnly','SameSite=Strict','Path=/'}<=set(flags))
        return tag
    finally:
        conn.close()


class Readback:
    def __init__(self,page,output,window,host,leaf,entry):
        ip=IPv4Address(host)
        need(str(ip)==host and ip.is_global and not ip.is_multicast and pin(leaf)
             and page.profile['origin']=='https://'+host and window.stop==page.stop)
        self.page,self.output,self.window=page,output,window
        self.host,self.leaf,self.entry=host,leaf,entry
        self.height=3
        self.receipts=[]

    def __call__(self,build,snapshot,stop):
        height,self.height=self.height,None
        need(height in (3,4,5) and self.window.stop==stop and pin(build) and pin(snapshot))
        raw=read(self.page.output/'renewed'/'build.json',16384)
        need(fingerprint(raw)==build)
        doc=parse(raw)
        profile=doc['profile']
        need(profile['origin']=='https://'+self.host and pin(profile['room'])
             and profile['room']==self.page.profile['room'] and doc['guidedEndsAt']==stop)
        proof=self.output/('proof-'+str(height))
        files=index(read(proof/'SHA256SUMS',131072),snapshot)
        body=read(proof/'pins.json',1048576)
        need(fingerprint(body)==files['pins.json'])
        pins=parse(body)
        need(pins['height']==height and pins['fresh'] is True and pins['walletFloor']==profile['walletFloor']
             and pins['readerPins']==profile['readerPins'] and pins['witnessIssuedAt']<=time.time()<pins['witnessValidUntil'])
        def get(path,cap,**kw):return request(self.host,self.leaf,self.window,path,cap,**kw)
        cookie=get('/session',256,login=self.entry())
        if height==3:
            need(len(doc['files'])==22 and {'index.html','fr.html','verify.js'}<=doc['files'].keys())
            for name,h in doc['files'].items():
                need(re.fullmatch(r'[a-zA-Z0-9._/-]+',name) and all(
                    part not in ('','.','..') for part in name.split('/')))
                need(fingerprint(get('/'+name,12<<20,cookie=cookie))==h)
        feed='/feed/'+profile['room']
        need(fingerprint(get(feed,16384,cookie=cookie))==files['feed.json'])
        for name,h in files.items():
            if name.startswith('objects/'):
                need(fingerprint(get('/ipfs/'+name[8:]+'?format=raw',1048576,cookie=cookie))==h)
        need(fingerprint(get(feed,16384,cookie=cookie))==files['feed.json'])
        self.window.left()
        need(time.time()<pins['witnessValidUntil'])
        self.receipts.append(dict(height=height,build=build,snapshot=snapshot,
                                  objects=len(files)-2,observed=int(time.time())))
        self.height=height+1
        return True



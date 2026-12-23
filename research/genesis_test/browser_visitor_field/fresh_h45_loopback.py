"""Private operator replay of the signed H3 publication. No AWS start, wallet or signer.
Run only inside the authenticated native runtime with the original private data.
The temporary certificate and synthetic origin are restricted to loopback.
"""
from fresh_h45_window import original,GENESIS,h,need,Page,Path,read,encode,parse,time,secrets,subprocess


def exercise(w,data,expected_snapshot):
    from unittest import TestCase
    from fresh_h45_history import publish
    from fresh_h45_provider import digest
    import ssl,threading,tempfile,shutil
    from http.server import ThreadingHTTPServer
    from unittest.mock import patch
    from fresh_h45_link import Window
    from fresh_h45_https import socket_edge
    from fresh_h45_https_readback import Readback
    from fresh_h45_publication import index
    from fresh_h45_external import check
    from http.client import HTTPSConnection
    p=w/"desk/proof-3"
    snap=h((p/"SHA256SUMS").read_bytes())
    need(snap==expected_snapshot)
    paths=data["paths"]
    inputs,floor=original(paths,data["transport"])
    source=Path(paths["source"])
    need(all(h((source/n).read_bytes())==v for n,v in data["pins"].items()))
    f=inputs["funded"]
    host="1.1.1.1"  # Name check only. All connections use the local server address.
    stop=int(time.time())+180
    room=secrets.token_hex(32)
    profile=dict(walletFloor=floor,readerPins=inputs["archive"]["prior"]["readerPins"],genesisSha256=GENESIS,sponsorTTLBlocks=1,room=room,recipient="alice",origin="https://"+host)
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp).resolve()
        page=Page(source,Path(paths["inputs"]),d,profile,f["grant_account"],stop)
        page.initial_assets()
        meta=read(p/"pins.json")
        cp,=[read(i) for i in (p/"objects").iterdir() if h(i.read_bytes())==meta["walletFloor"]["head"]]
        params=dict(new_seals=[],checkpoints=[],retained_pin=digest(f["retained"]),ttl=1,**inputs["archive"])
        restored=publish(f,renewed=cp,out=d/"restored",stop=stop,**params)
        need(restored["snapshot"]==snap and restored["activation"] is False)
        for n in index((p/"SHA256SUMS").read_bytes(),snap):
            need((p/n).read_bytes()==(d/"restored"/n).read_bytes())
        for bundle,end in [(cp,cp["statement"]["valid_until"]+1),(dict(cp,approvals={}),stop)]:
            with TestCase().assertRaises(ValueError):
                publish(f,renewed=bundle,out=d/"invalid",stop=end,**params)
            need(not (d/"invalid").exists())
        actual,_=page.renewed(meta,dict(stop=dict(at=stop),gateway_build=h(page.raw)))
        frame=encode(dict(run="a"*64,stop=stop,height=3,build=h(actual),nonce=secrets.token_hex(32),snapshot=snap,manifest=(p/"SHA256SUMS").read_text(),pins=meta))
        check(frame,"a"*64,stop,3,h(actual))
        print("READBACK FRAME",len(frame))
        ns=dict(__name__="loop")
        exec(compile(socket_edge((source/"gateway.py").read_bytes(),f["grant_account"]),"gateway.py","exec"),ns)
        proof=d/"proofs"
        shutil.copytree(p,proof/"snapshots"/snap)
        (proof/"current.json").write_bytes(encode(dict(snapshot=snap)))
        box=d/"mailbox"
        box.mkdir(mode=0o700)
        (box/"status").mkdir(mode=0o700)
        code=secrets.token_urlsafe(32)
        app=ns["App"](dict(scope=secrets.token_hex(32),accessDigest=h(code.encode()),cookieKey=secrets.token_hex(32),expires=stop-10,build=str(d/"renewed"),buildSha256=h(actual),proofs=str(proof),mailbox=str(box)))
        need(app.snapshot()[1]==3)
        crt=d/"test.pem"
        key=d/"test.key"
        subprocess.run(["/usr/bin/openssl","req","-x509","-newkey","ec","-pkeyopt","ec_paramgen_curve:P-256","-nodes","-days","1","-subj","/CN=isolated-test","-addext","subjectAltName=IP:"+host,"-out",str(crt),"-keyout",str(key)],check=True,stderr=subprocess.DEVNULL)
        tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        tls.load_cert_chain(crt,key)
        leaf=h(ssl.PEM_cert_to_DER_cert(crt.read_text()))
        with ThreadingHTTPServer(("127.0.0.1",0),ns["handler"](app)) as server:
            server.socket=tls.wrap_socket(server.socket,server_side=True)
            thread=threading.Thread(target=server.serve_forever,daemon=True)
            thread.start()
            def loop(*args,**kw):
                obj=HTTPSConnection(*args,**kw)
                obj._context.load_verify_locations(cafile=str(crt))
                old=obj._create_connection
                obj._create_connection=lambda address,*a,**k:old(server.server_address,*a,**k)
                return obj
            try:
                with patch("fresh_h45_https_readback.HTTPSConnection",loop):
                    for cert,value in [("0"*64,code),(leaf,secrets.token_urlsafe(32))]:
                        bad=Readback(page,p.parent,Window(stop,lambda:True),host,cert,lambda:value)
                        with TestCase().assertRaises(ValueError):
                            bad(h(actual),snap,stop)
                        need(bad.receipts==[])
                    task=Readback(page,p.parent,Window(stop,lambda:True),host,leaf,lambda:code)
                    need(task(h(actual),snap,stop))
                    print("LOCAL TLS PASS",len(parse(actual)["files"]),task.receipts[0]["objects"])
            finally:
                server.shutdown()
                thread.join()


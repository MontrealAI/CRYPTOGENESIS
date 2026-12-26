"""Single live gateway challenge on the pinned TLS channel. No HTTP or signing."""
import secrets,socket,ssl,sys,time,ipaddress
from pathlib import Path
from fresh_h45_link import binding,receive_owner,Window,need,fingerprint


def serve(private,source,run,client,stop,cert,key):
    need(0<stop-time.time()<=1200 and ipaddress.IPv4Address(source).is_global
         and ipaddress.IPv4Address(private).is_private)
    pem=Path(cert).read_text().split('-----END CERTIFICATE-----')[0]+'-----END CERTIFICATE-----'
    pin=fingerprint(ssl.PEM_cert_to_DER_cert(pem))
    channel=binding(run,client,pin,stop)
    window=Window(stop,lambda:True)
    with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as listener:
        listener.bind((private,443))
        listener.listen(2)
        print('LOCKED LISTEN',pin,flush=True)
        peer=receive_owner(listener,source,cert,key,run,client,pin,window)
        try:
            challenge=secrets.token_bytes(32)
            peer.write(challenge)
            reply=peer.read(64)
            need(reply==fingerprint(challenge+channel.encode()).encode())
            receipt=fingerprint(reply+challenge)
            peer.write(receipt.encode())
            need(peer.read(64)==receipt.encode())
            print('LOCKED RECEIPT',receipt,flush=True)
        finally:
            peer.close()


if __name__=='__main__':
    private,source,run,client,stop,cert,key=sys.argv[1:]
    serve(private,source,run,client,int(stop),cert,key)

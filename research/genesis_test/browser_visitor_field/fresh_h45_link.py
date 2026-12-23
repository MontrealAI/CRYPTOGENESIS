"""One private, bounded H45 owner stream before Safari takes the 443 listener.
Use only within an authenticated provider window. The first handshake accepts
a public certificate that matches the separately recorded owner digest. It
confers no authority. The second requires possession via mutual TLS. No vault
or signing code. No remote commands. The caller owns the socket and closeout.
"""
import hashlib
import ipaddress
import os
import re
import socket
import ssl
import stat
import time
from pathlib import Path

MAX=3<<20
LABEL="community-h45-owner/1"


def need(x):
    if not x:
        raise ValueError("H45 channel mismatch")


def fingerprint(b):
    return hashlib.sha256(b).hexdigest()


def binding(run,client,server,stop):
    import json
    need(all(type(x) is str and re.fullmatch("[0-9a-f]{64}",x) for x in (run,client,server))
         and len({run,client,server})==3 and type(stop) is int and stop>0)
    return fingerprint(json.dumps(dict(schema=LABEL,run=run,owner=client,leaf=server,stop=stop),
                                  sort_keys=True,separators=(",",":")).encode())


class Window:
    def __init__(self,stop,confirm):
        self.stop,self.confirm=stop,confirm
        self.limit=time.monotonic()+stop-time.time()
        self.left()

    def left(self):
        need(self.confirm() is True)
        remaining=min(self.stop-time.time(),self.limit-time.monotonic())
        need(remaining>0)
        return remaining


class Stream:
    def __init__(self,sock,window):
        self.sock,self.window=sock,window

    def read(self,cap=MAX):
        def take(n):
            data=bytearray()
            while len(data)<n:
                self.sock.settimeout(self.window.left())
                piece=self.sock.recv(min(65536,n-len(data)))
                need(piece)
                data.extend(piece)
            return bytes(data)
        n=int.from_bytes(take(4),"big")
        need(0<n<=cap<=MAX)
        result=take(n)
        self.window.left()
        return result

    def write(self,raw):
        need(type(raw) is bytes and 0<len(raw)<=MAX)
        self.sock.settimeout(self.window.left())
        self.sock.sendall(len(raw).to_bytes(4,"big")+raw)
        self.window.left()

    def close(self):
        self.sock.close()


def settings(ctx):
    ctx.minimum_version=ssl.TLSVersion.TLSv1_3
    ctx.set_alpn_protocols([LABEL])
    ctx.options|=ssl.OP_NO_TICKET
    return ctx


def keep_owner_route(sock):
    """Keep the Linux TCP route active while the owner reviews a prompt.

    No application frames, changes to the STOP deadline or automatic reconnect.
    Local Unix-domain streams have no network route to maintain.
    """
    if sock.family == socket.AF_UNIX:
        return
    need(sock.family in (socket.AF_INET, socket.AF_INET6))
    sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_KEEPIDLE, 30)
    sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_KEEPINTVL, 15)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)


def handshake(sock,ctx,window,*,host=None,peer=None):
    try:
        keep_owner_route(sock)
        sock.settimeout(min(10,window.left()))
        sock=ctx.wrap_socket(sock,server_side=host is None,server_hostname=host)
        need(sock.selected_alpn_protocol()==LABEL and not sock.session_reused)
        if peer is not None:
            need(ctx.verify_mode==ssl.CERT_REQUIRED and fingerprint(sock.getpeercert(True))==peer)
            need(ssl.cert_time_to_seconds(sock.getpeercert()["notAfter"])>window.stop)
        return Stream(sock,window)
    except BaseException:
        sock.close()
        raise


def receive_owner(listener,source,cert,key,run,client,server,window):
    """Accept on the existing private listener only. Failure terminates the attempt."""
    tag=binding(run,client,server,window.stop).encode()
    need(listener.getsockname()[1]==443)
    def accept(der=None):
        ctx=settings(ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER))
        ctx.num_tickets=0
        ctx.load_cert_chain(cert,key)
        if der is not None:
            need(fingerprint(der)==client)
            ctx.load_verify_locations(cadata=der)
            ctx.verify_mode=ssl.CERT_REQUIRED
        listener.settimeout(window.left())
        s,addr=listener.accept()
        if addr[0]!=source:
            s.close()
            raise ValueError("unexpected route")
        return handshake(s,ctx,window,peer=client if der is not None else None)
    first=accept()
    try:
        der=first.read(8192)
        need(fingerprint(der)==client)
        first.write(tag)
    finally:
        first.close()
    second=accept(der)
    try:
        need(second.read(64)==tag)
        second.write(tag)
        return second
    except BaseException:
        second.close()
        raise


def owner_connect(folder,ip,run,client,server,window):
    addr=ipaddress.IPv4Address(ip)
    need(str(addr)==ip and addr.is_global and not addr.is_multicast)
    folder=Path(folder)
    need(folder.is_absolute() and folder.resolve(strict=True)==folder)
    for p in [folder,folder/"local.key",folder/"local.crt",folder/"local.der"]:
        st=p.lstat()
        need(st.st_uid==os.getuid() and not st.st_mode&0o077 and
             (stat.S_ISDIR(st.st_mode) if p==folder else
              stat.S_ISREG(st.st_mode) and st.st_nlink==1 and 0<st.st_size<=8192))
    der=(folder/"local.der").read_bytes()
    need(fingerprint(der)==client and ssl.PEM_cert_to_DER_cert((folder/"local.crt").read_text())==der)
    tag=binding(run,client,server,window.stop).encode()
    def connect(mutual):
        ctx=settings(ssl.create_default_context(ssl.Purpose.SERVER_AUTH))
        need(ctx.verify_mode==ssl.CERT_REQUIRED and ctx.check_hostname)
        if mutual:
            ctx.load_cert_chain(folder/"local.crt",folder/"local.key")
        sock=socket.create_connection((ip,443),timeout=min(window.left(),10))
        return handshake(sock,ctx,window,host=ip,peer=server)
    first=connect(False)
    try:
        first.write(der)
        need(first.read(64)==tag)
    finally:
        first.close()
    second=connect(True)
    try:
        second.write(tag)
        need(second.read(64)==tag)
        return second
    except BaseException:
        second.close()
        raise

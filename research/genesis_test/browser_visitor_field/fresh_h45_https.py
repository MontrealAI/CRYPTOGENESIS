"""Offline rendering for the approved private IPv4 HTTPS listener.
The guest supervisor supplies an already bound systemd socket. The wallet
service never receives bind capabilities. No socket or unit is opened here.
"""
from ipaddress import IPv4Address
from hashlib import sha256
import re
from fresh_h45_edge import source
from payment_edge_h3 import _exact


def socket_edge(base,excluded):
    text=source(base,excluded).decode()
    text=_exact(text,"        super().__init__(address,request_handler)",'''        require(os.environ.get("LISTEN_PID")==str(os.getpid())
                and os.environ.get("LISTEN_FDS")=="1" and address[1]==443)
        inherited=socket.socket(fileno=3)
        inherited.set_inheritable(False)
        require(inherited.family==socket.AF_INET and inherited.type==socket.SOCK_STREAM
                and inherited.getsockname()==address and inherited.getsockopt(socket.SOL_SOCKET,socket.SO_ACCEPTCONN)==1)
        super().__init__(address,request_handler,bind_and_activate=False)
        self.socket.close()
        self.socket=inherited
        self.server_name,self.server_port=address''')
    compile(text,"<private-443>","exec")
    return text.encode()


def units(run,private,mac,cellular,now,expires,stop,edge,edge_sha):
    def ip(v):
        a=IPv4Address(v)
        if not a.is_global or a.is_multicast or str(a)!=v:
            raise ValueError("private route address invalid")
        return a
    if not (re.fullmatch("[a-f0-9]{64}",run) and str(IPv4Address(private))==private
            and any(IPv4Address(private) in net for net in PRIVATE)
            and ip(mac) and (cellular is None or ip(mac)!=ip(cellular)) and type(now) is type(expires) is type(stop) is int
            and now<expires and expires+8<=stop and stop-now<=3600
            and sha256(edge).hexdigest()==edge_sha):
        raise ValueError("wrong run, route, time or measured edge")
    root="/run/omega-00001-visitor/"+run
    name="omega-h45-"+run
    sources=mac+"/32"+("" if cellular is None else " "+cellular+"/32")
    policy=f"""IPAddressDeny=any
IPAddressAllow={sources}
"""
    socket=f"""[Unit]
Description=Private Community TEST HTTPS
StopWhenUnneeded=no
[Socket]
ListenStream={private}:443
Accept=no
Service={name}.service
{policy}"""
    service=f"""[Unit]
Description=Private Community TEST wallet
BindsTo={name}.socket
After={name}.socket
[Service]
Type=exec
User=sovereign-edge
Group=sovereign-edge
ExecStart=/usr/bin/python3 -ISB {root}/gateway.py serve --authorized-private-test --config {root}/runtime.json --bind {private} --port 443 --cert {root}/tls/fullchain.pem --key {root}/tls/key.pem
UMask=0077
NoNewPrivileges=yes
CapabilityBoundingSet=
ProtectSystem=strict
ProtectHome=yes
PrivateDevices=yes
PrivateTmp=yes
ProtectClock=yes
ProtectKernelTunables=yes
ProtectKernelModules=yes
ProtectKernelLogs=yes
ProtectControlGroups=yes
RestrictAddressFamilies=AF_INET AF_UNIX
RestrictSUIDSGID=yes
RestrictNamespaces=yes
LockPersonality=yes
ReadWritePaths={root}/mailbox
LimitCORE=0
StandardOutput=null
StandardError=null
RuntimeMaxSec={expires-now}s
TimeoutStopSec=8s
Restart=no
{policy}"""
    # Bound the socket independently, including the period before first contact.
    timer=f"""[Unit]
Description=Private listener absolute cutoff
[Timer]
OnCalendar=@{expires}
AccuracySec=1s
Unit={name}-close.service
"""
    close=f"""[Unit]
Description=Close private listener and service
[Service]
Type=oneshot
ExecStart=/usr/bin/systemctl --no-block stop {name}.socket {name}.service
"""
    return {name+suffix:data.encode() for suffix,data in
            ((".socket",socket),(".service",service),("-close.timer",timer),("-close.service",close))}

from ipaddress import IPv4Network
PRIVATE=tuple(map(IPv4Network,("10.0.0.0/8","172.16.0.0/12","192.168.0.0/16")))

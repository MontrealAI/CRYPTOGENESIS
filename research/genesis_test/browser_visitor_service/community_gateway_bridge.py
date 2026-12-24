"""Dedicated owner relay on the existing TLS listener before public HTTP.
No custody imports, secret input prompts, file writes or operator command parser.
"""
from hashlib import sha256
from threading import Thread,Event
import json
import socket
import ssl
from fresh_h45_link import MAX,Window,need,receive_owner,handshake,settings

ARCHIVE="33966e1c51fc96cabf6ee652e569b4d40635ff90909d5002c209f0cd1bb56865"


def receive(listener,source,cert,key,run,client,server,window):
    # While the public rule is present, unrelated traffic cannot consume the
    # single enrolled owner's connection attempt. Never log remote addresses.
    class OwnerOnly:
        def getsockname(self):return listener.getsockname()
        def settimeout(self,t):listener.settimeout(t)
        def accept(self):
            while True:
                listener.settimeout(window.left())
                conn,addr=listener.accept()
                if addr[0]==source:return conn,addr
                conn.close()
    return receive_owner(OwnerOnly(),source,cert,key,run,client,server,window)


def forward_watch(owner,controller):
    owner.write(controller.read(65536))
    while True:
        challenge=owner.read(64)
        need(len(challenge)==64)
        controller.write(challenge)
        owner.write(controller.read(65536))


def forward_settlement(owner,controller,run,stop):
    raw=controller.read(512)
    info=json.loads(raw)
    size=info["length"]
    need(type(size) is int and 0<size<8<<20 and info==dict(
        schema="community-h5-bootstrap/1",run=run,stop=stop,length=size,sha256=ARCHIVE))
    owner.write(raw)
    archive=sha256()
    receipt=sha256(raw)
    while size:
        n=min(size,1<<20)
        chunk=controller.read(n)
        need(len(chunk)==n)
        archive.update(chunk)
        receipt.update(chunk)
        owner.write(chunk)
        size-=n
    need(archive.hexdigest()==ARCHIVE)
    ack=owner.read(64)
    need(ack==receipt.hexdigest().encode())
    controller.write(ack)
    # Initial durable seat measurements have no acknowledgement of their own.
    owner.write(controller.read(MAX))
    while True:
        owner.write(controller.read(MAX))
        controller.write(owner.read(MAX))


def gateway(listener,source,cert,key,run,client,server,stop,watch,settlement,
            enabled,ready,serve_public):
    failed=Event()
    def protected():
        return not failed.is_set() and enabled() is True
    window=Window(stop,protected)
    def worker(fn,channel,controller,*args):
        try:
            fn(channel,controller,*args)
        finally:
            failed.set()
            channel.close()
            controller.close()
    def pair(fn,controller,*args):
        stream=receive(listener,source,cert,key,run,client,server,window)
        Thread(target=worker,args=(fn,stream,controller,*args),daemon=True).start()
    try:
        pair(forward_watch,watch)
        pair(forward_settlement,settlement,run,stop)
        while not ready.wait(.2):
            window.left()
        window.left()
        serve_public(listener,protected,stop)
    finally:
        failed.set()
        listener.close()

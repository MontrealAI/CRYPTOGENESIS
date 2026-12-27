"""Mutual TLS owner channel and handoff of the original socket to the edge.

The private controller supplies a verified, pinned SSH binary stream. This
code accepts no shell commands, file paths or arbitrary operations from it.
The original listener remains open. No new IP rule or TCP port is required.
"""
import os
import socket
from fresh_h45_link import binding,receive_owner,need,fingerprint


def inherited(address):
    need(os.environ.get("LISTEN_PID")==str(os.getpid()) and os.environ.get("LISTEN_FDS")=="1")
    listener=socket.fromfd(3,socket.AF_INET,socket.SOCK_STREAM)
    try:
        need(listener.getsockname()==(address,443) and listener.getsockopt(socket.SOL_SOCKET,socket.SO_ACCEPTCONN)==1)
        return listener
    except BaseException:
        listener.close()
        raise


def owner_first(listener,mac,cert,key,run,client,server,window,channel_pin):
    need(binding(run,client,server,window.stop)==channel_pin)
    previous=listener.gettimeout()
    try:
        peer=receive_owner(listener,mac,cert,key,run,client,server,window)
    finally:
        listener.settimeout(previous)
    try:
        need(not peer.sock.get_inheritable() and peer.sock.fileno()!=listener.fileno()
             and peer.sock.getsockname()==listener.getsockname())
        window.left()
        return peer
    except BaseException:
        peer.close()
        raise


class OrderedBridge:
    """Four request/response pairs. A partial exchange irreversibly halts this stream."""
    def __init__(self,stream,run,decision,stop):
        self.stream=stream
        self.run,self.decision,self.stop=run,decision,stop
        need(stream.window.stop==stop)
        self.cursor=0

    def exchange(self,raw,stop):
        from fresh_h45_exchange import parse,context,encode
        i=self.cursor
        self.cursor=None
        try:
            need(type(i) is int and 0<=i<4 and stop==self.stop)
            packet=parse(raw)
            tag=context(self.run,self.decision,self.stop,i,packet["context"]["challenge"])
            need(set(packet)=={"context","ref","payload"} and encode(packet["context"])==encode(tag))
            self.stream.write(raw)
            reply=self.stream.read()
            response=parse(reply)
            need(set(response)=={"context","request","result"} and
                 encode(response["context"])==encode(tag) and response["request"]==fingerprint(raw))
            self.cursor=i+1
            return reply
        except BaseException:
            self.stream.close()
            raise


def attended(peer,answer):
    """The Ubuntu caller constructs answer only after local verification."""
    try:
        for _ in range(4):
            peer.write(answer(peer.read()))
    finally:
        peer.close()

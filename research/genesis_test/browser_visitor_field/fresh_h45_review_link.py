"""Prebound local socketpair only. Never serve this on a network.
The reviewer is started separately with authenticated operator inputs.
The desk receives the record over one descriptor and its pin over another.
"""
import socket,time
from secrets import token_hex
from fresh_h45_link import Window,Stream,need,fingerprint
from fresh_h45_relay import parse,encode
from fresh_h45_decisions import Decisions
from fresh_h45_publication import pin


def pair(data_fd,pin_fd,stop):
    need(data_fd!=pin_fd)
    window=Window(stop,lambda:True)
    channels=[]
    for fd in (data_fd,pin_fd):
        sock=socket.socket(fileno=fd)
        sock.set_inheritable(False)
        need(sock.family==socket.AF_UNIX and sock.type==socket.SOCK_STREAM)
        channels.append(Stream(sock,window))
    return channels


class Desk(Decisions):
    def __init__(self,transport,known,data_fd,pin_fd,stop):
        self.data,self.pins=pair(data_fd,pin_fd,stop)
        self.proof=None
        super().__init__(transport,known,self.read,time.time)

    def evidence(self,prior,rows,renewed,rebuilt):
        need(self.phase=='renewed' and self.proof is None and 0<len(rebuilt)<=16384)
        self.proof=encode(dict(prior=prior,rows=rows,renewed=renewed,manifest=parse(rebuilt)))

    def read(self,phase,run,stop):
        need(stop==self.data.window.stop and (phase=='initial')==(self.proof is None))
        request=encode(dict(phase=phase,run=run,stop=stop,nonce=token_hex(32)))
        self.data.write(request)
        if self.proof is not None:self.data.write(self.proof)
        raw=self.data.read(8192)
        receipt=parse(self.pins.read(512))
        need(receipt==dict(request=fingerprint(request),pin=fingerprint(raw)))
        return raw,receipt['pin']

    def close(self):
        self.data.close()
        self.pins.close()


def serve(review,initial,backend,owner_read,*,data_fd,pin_fd,run,stop):
    data,pins=pair(data_fd,pin_fd,stop)
    try:
        need(review.scope['run']==run and initial['route']['template']['stop']['at']==stop)
        for phase in ('initial','renewed'):
            request=data.read(512)
            nonce=parse(request)['nonce']
            need(pin(nonce) and request==encode(dict(phase=phase,run=run,stop=stop,nonce=nonce)))
            if phase=='initial':
                raw,tag=review.initial(**initial)
            else:
                proof=parse(data.read())
                need(set(proof)=={'prior','rows','renewed','manifest'})
                # Independent owner packet and reconstruction pins never come from the desk.
                prior,owner=owner_read(run,stop)
                need(pin(prior) and pin(owner))
                raw,tag=review.renewed(proof['prior'],prior,proof['rows'],proof['renewed'],
                                        backend,encode(proof['manifest']),owner)
            need(fingerprint(raw)==tag)
            data.write(raw)
            pins.write(encode(dict(request=fingerprint(request),pin=tag)))
    finally:
        data.close()
        pins.close()

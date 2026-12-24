"""Short-lived operational evidence only. No validator, witness or sponsor keys.
Use a dedicated authenticated channel separate from the settlement pipe.
"""
from threading import Event, Lock, Thread
from time import time,monotonic
from secrets import token_hex
from community_h5_policy import check,pin
from community_owner_pipe import encode,parse

FAMILIES=("ml-dsa-65","slh-dsa-sha2-128f")


def summary(e):
    stop,cleanup=e["stop"],e["cleanup"]
    check(stop["armed"] is True and cleanup["armed"] is True and
          len(set(stop["targets"]))==len(stop["targets"])==5 and
          stop["at"]==cleanup["at"])
    return dict(schema="public-00001-controls/1",run=e["run"],stop=stop["at"],
                plan=e["plan"],controls=pin([stop,cleanup]))


class ControllerWatch:
    def __init__(self,backend,read_live):
        self.backend=backend
        self.keys={n:backend.generate(n) for n in FAMILIES}
        self.read_live=read_live
        self.bound=summary(read_live())
        self.descriptor=dict(bound=self.bound,keys={n:k.public_key for n,k in self.keys.items()})

    def answer(self,stream):
        nonce=stream.read(64)
        check(len(nonce)==64)
        e=self.read_live()
        check(summary(e)==self.bound and e["observed_at"]<self.bound["stop"])
        message=dict(bound=self.bound,observed=e["observed_at"],challenge=nonce.decode("ascii"))
        raw=encode(message)
        signatures={n:self.backend.sign(self.keys[n],raw) for n in FAMILIES}
        stream.write(encode(dict(message=message,signatures=signatures)))


class OwnerWatch:
    def __init__(self,backend,descriptor,independent_pin,stream):
        check(pin(descriptor)==independent_pin and set(descriptor)=={"keys","bound"})
        self.keys,self.bound=descriptor["keys"],descriptor["bound"]
        check(set(self.keys)==set(FAMILIES) and self.bound["schema"]=="public-00001-controls/1")
        self.backend,self.stream=backend,stream
        self.lock=Lock()
        self.failed=Event()
        self.last=None

    def update(self):
        check(not self.failed.is_set())
        nonce=token_hex(32)
        begin=int(time())
        tick=monotonic()
        try:
            self.stream.write(nonce.encode())
            packet=parse(self.stream.read(65536))
            check(set(packet)=={"message","signatures"} and set(packet["signatures"])==set(FAMILIES))
            m=packet["message"]
            check(m==dict(bound=self.bound,observed=m["observed"],challenge=nonce))
            for n in FAMILIES:
                check(self.backend.verify(n,self.keys[n],packet["signatures"][n],encode(m)))
            now=int(time())
            check(type(m["observed"]) is int and begin-2<=m["observed"]<=now+2 and
                  begin<=now<self.bound["stop"] and monotonic()-tick<60)
            with self.lock:
                self.last=(begin,tick)
        except BaseException:
            self.failed.set()
            raise

    def start(self):
        self.update()
        def loop():
            while not self.failed.wait(15):
                try:self.update()
                except BaseException:
                    self.failed.set()
                    return
        Thread(target=loop,daemon=True).start()

    def __call__(self,run,stop):
        with self.lock:
            if self.failed.is_set() or self.last is None:
                return False
            wall,tick=self.last
            return (run==self.bound["run"] and stop==self.bound["stop"] and
                    wall<=time()<min(stop,wall+60) and 0<=monotonic()-tick<60)


def controller_watch(aws,plan,plan_pin,backend,pipe,failed):
    """The controller holds only ephemeral operational keys. Return the pin separately."""
    from community_public_guard import live
    watch=ControllerWatch(backend,lambda:live(aws,plan,plan_pin))
    def loop():
        try:
            pipe.write(encode(watch.descriptor))
            while not failed.is_set():
                watch.answer(pipe)
        finally:
            failed.set()
            pipe.close()
    Thread(target=loop,daemon=True).start()
    return pin(watch.descriptor)


def bind_owner(stage,endpoint,run,stop,independent_pin):
    """Start before unlocking, inside the measured no-swap custody process."""
    import os
    from cryptogenesis.crypto import OpenSSLCrypto
    from fresh_h45_link import Window,owner_connect,binding
    check(binding(run,endpoint["client"],endpoint["server"],stop)==endpoint["binding"])
    clock=Window(stop,lambda:not os.path.lexists(stage/"STOP"))
    channel=owner_connect(stage/"owner-link",endpoint["ip"],run,endpoint["client"],
                          endpoint["server"],clock)
    try:
        descriptor=parse(channel.read(65536))
        watch=OwnerWatch(OpenSSLCrypto(),descriptor,independent_pin,channel)
        watch.start()
        check(watch(run,stop))
        return watch
    except BaseException:
        channel.close()
        raise


def relay_watch(owner,controller):
    """Dedicated gateway process. Forward only descriptor, challenge and evidence."""
    try:
        owner.write(controller.read(65536))
        while True:
            nonce=owner.read(64)
            check(len(nonce)==64)
            controller.write(nonce)
            owner.write(controller.read(65536))
    finally:
        owner.close()
        controller.close()

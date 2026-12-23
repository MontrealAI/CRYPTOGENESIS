"""Private inherited socket for the authenticated Scheduler parent. The child
can check existing controls or request their prebound closeout. No arbitrary
AWS calls, target arguments, credentials, starts, or rule additions.
"""
import select,socket,time
from secrets import token_hex
from fresh_h45_link import Stream,Window,need
from fresh_h45_relay import parse,encode
from payment_provider_stop_readback import digest


class Parent:
    def __init__(self,timers,scope_pin,backups,backup_pin):
        need(digest(timers.s)==scope_pin and digest(backups)==backup_pin)
        self.timers,self.backups=timers,backups
        self.run=timers.s['run']
        self.pins=dict(scope=scope_pin,backups=backup_pin)
        self.state='armed'
        self.index=0

    def close(self):
        need(self.state in ('armed','live'))
        self.state='uncertain'
        result=self.timers.stop_and_reconcile(self.run)
        self.state='closed'
        return result

    def dispatch(self,packet):
        cmd=packet['op']
        nonce=packet['challenge']
        need(type(nonce) is str and len(nonce)==64 and set(nonce)<=set('0123456789abcdef'))
        need(packet==dict(self.pins,op=cmd,run=self.run,index=self.index,challenge=nonce)
             and type(packet['index']) is int and digest(self.timers.s)==self.pins['scope'])
        self.index+=1
        if cmd=='handoff':
            need(self.state=='armed')
            result=self.timers.handoff(self.backups,self.pins['backups'])
            self.state='live'
        elif cmd=='live':
            need(self.state in ('armed','live'))
            result=self.timers.live()
        elif cmd=='stop':
            result=self.close()
        else:
            need(cmd=='closed' and self.state=='closed')
            result=self.timers.ensure_closed(self.run)
        return dict(request=digest(packet),result=result)

    def serve(self,stream):
        try:
            while stream.window.left()>0:
                if not select.select([stream.sock],[],[],min(1,stream.window.left()))[0]:
                    continue
                if not stream.sock.recv(1,socket.MSG_PEEK):break
                stream.write(encode(self.dispatch(parse(stream.read(1024)))))
        finally:
            try:
                if self.state in ('armed','live'):self.close()
            finally:stream.close()


class RemoteTimers:
    def __init__(self,fd,scope,scope_pin,backup_pin,deadline):
        need(digest(scope)==scope_pin)
        self.s=scope
        self.pins=dict(scope=scope_pin,backups=backup_pin)
        self.index=0
        sock=socket.socket(fileno=fd)
        sock.set_inheritable(False)
        need(sock.family==socket.AF_UNIX and sock.type==socket.SOCK_STREAM)
        self.stream=Stream(sock,Window(deadline,lambda:True))

    def call(self,op):
        packet=dict(self.pins,op=op,run=self.s['run'],index=self.index,challenge=token_hex(32))
        self.index+=1
        self.stream.write(encode(packet))
        response=parse(self.stream.read(16384))
        need(response['request']==digest(packet))
        return response['result']

    def live(self):return self.call('live')

    def handoff(self,backups,backup_pin):
        need(digest(backups)==backup_pin==self.pins['backups'])
        return self.call('handoff')

    def stop_and_reconcile(self,run):
        need(run==self.s['run'])
        return self.call('stop')

    def ensure_closed(self,run):
        need(run==self.s['run'])
        return self.call('closed')


def supervise(aws,scope,scope_pin,backups,backup_pin,configs,deadline,launch):
    """The launcher passes only the two descriptors to its isolated child.
    The caller retains outer STOP responsibility even on construction failure.
    """
    import threading
    from fresh_h45_closeout import Closeout
    from fresh_h45_timer_handoff import Timers
    from fresh_h45_sdk_pipe import supervise as supervise_reads
    def client(service):return aws.client(service,region_name='us-east-2')
    closeout=Closeout(client('ec2'),client('sts'),scope,scope_pin)
    timers=Timers(closeout,client('scheduler'),time.time)
    parent=Parent(timers,scope_pin,backups,backup_pin)
    a,b=socket.socketpair()
    with a,b:
        stream=Stream(a,Window(deadline,lambda:True))
        failures=[]
        def serve():
            try:parent.serve(stream)
            except BaseException:failures.append(True)
        def start(observer):
            try:return launch(observer,b.fileno())
            finally:b.close()
        worker=threading.Thread(target=serve,daemon=True)
        worker.start()
        try:supervise_reads(aws,configs,deadline,start)
        finally:
            b.close()
            worker.join(timeout=max(1,deadline-time.time()+10))
            need(not worker.is_alive() and not failures and parent.state=='closed')
            timers.ensure_closed(scope['run'])

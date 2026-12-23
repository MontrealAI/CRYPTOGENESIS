"""Authenticated parent of the reviewer and desk. No SDK in native children.
Pass launchers that start the two measured programs with close_fds and only
the descriptors supplied here. Keep startup and the independent STOP external.
"""
import socket,threading,time
from fresh_h45_cloud import digest
from fresh_h45_link import need
from fresh_h45_sdk_pipe import supervise as watch
from fresh_h45_timer_pipe import supervise as protected


def allowed(scope,backups):
    cfg=scope['cloud']
    spec=scope['controls']
    need(digest(spec)==scope['controls_pin'] and spec['group']==cfg['schedule_group']
         and sorted(spec['hosts'])==sorted(cfg['hosts']) and len(scope['addresses'])==1)
    names=[spec['stop']['name']]+[r['name'] for r in spec['cleanup']]
    combined=names+[j['Name'] for j in backups]
    need(len(combined)==len(set(combined))>len(names)==4)
    def configs(*groups):
        values=[dict(cfg,schedules=g) for g in groups]
        return {digest(row):row for row in values}
    return configs(combined,names),configs(names,[])


def run(aws,scope,scope_pin,backups,backup_pin,deadline,review_launch,desk_launch,
        *,closeout,closeout_pin):
    need(digest(scope)==scope_pin and digest(backups)==backup_pin)
    need(digest(closeout)==closeout_pin and
         all(closeout[k]==scope[k] for k in
             ('run','addresses','baseline','baseline_pin','controls','controls_pin'))
         and closeout['gateway']==scope['cloud']['gateway_group']
         and closeout['endpoint']==scope['cloud']['endpoint_group'])
    review_cfg,desk_cfg=allowed(scope,backups)
    stop=scope['controls']['stop']['at']
    need(time.time()<stop<deadline<scope['cloud']['expires'])
    data,peer=socket.socketpair()
    pins,other=socket.socketpair()
    with data,peer,pins,other:
        errors=[]
        def reviewer(fd):
            try:return review_launch(fd,peer.fileno(),other.fileno())
            finally:
                peer.close()
                other.close()
        def observe():
            try:watch(aws,review_cfg,stop,reviewer)
            except BaseException:errors.append(True)
            finally:
                peer.close()
                other.close()
        thread=threading.Thread(target=observe,daemon=True)
        def desk(fd,timer):
            thread.start()
            try:return desk_launch(fd,timer,data.fileno(),pins.fileno())
            finally:
                data.close()
                pins.close()
        try:
            protected(aws,closeout,closeout_pin,backups,backup_pin,desk_cfg,deadline,desk)
        finally:
            data.close()
            pins.close()
            if thread.ident is not None:
                thread.join(timeout=max(3,stop-time.time()+3))
                need(not thread.is_alive() and not errors)


def review_child(fd,data,pins,*,stop,backend,owner_read,initial,review_args):
    from fresh_h45_review import Review
    from fresh_h45_review_link import serve
    from fresh_h45_sdk_pipe import Observer
    provider=Observer(fd,stop)
    try:
        side=Review(provider=provider,clock=time.time,**review_args)
        serve(side,initial,backend,owner_read,data_fd=data,pin_fd=pins,
              run=side.scope['run'],stop=stop)
    finally:provider.close()


def desk_child(fd,timer,data,pin_fd,*,deadline,closeout,closeout_pin,**kwargs):
    from fresh_h45_sdk_pipe import Observer
    from fresh_h45_review_link import Desk
    from fresh_h45_timer_pipe import RemoteTimers
    from fresh_h45_desk import execute
    provider=Observer(fd,deadline)
    timers=RemoteTimers(timer,closeout,closeout_pin,kwargs['backup_pin'],deadline)
    try:
        decisions=Desk(kwargs['transport'],kwargs['known_hosts'],data,pin_fd,kwargs['plan']['stop']['at'])
        try:return execute(timers=timers,provider=provider,transport_decision=decisions,**kwargs)
        finally:decisions.close()
    finally:
        timers.stream.close()
        provider.close()

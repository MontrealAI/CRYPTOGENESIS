# Participant worker extension. Preserve the original checkpoint and history CIDs.
standing_dispatch=dispatch


def authorize_current(reader,bundle,now):
    base=reader.anchor
    prior=getattr(reader,'lease_anchor',None)
    if prior is not None and prior['height']>base['height']:
        raise ValueError('History regression')
    anchor,_=history.authenticate(reader.wp,reader.pin,bundle,at_unix=now,
        minimum_height=reader.current.height,previous=base,backend=c)
    if prior is not None:
        history._check_previous(anchor,prior)
    if (anchor['height']!=reader.current.height or anchor['block_id']!=reader.current.tip
            or anchor['state_root']!=reader.current.state_commitment()):
        raise ValueError('Renewal is for another tip')
    reader.lease_anchor=anchor
    reader.detached=bundle
    return bundle['statement']['valid_until']


def current_only(self):
    authorize_current(self,self.detached,int(time.time()))


Reader._fresh=current_only


def dispatch(op,*args):
    if op=='commit_job_text' and isinstance(actor,Reader):
        kind,text=args
        if kind not in ('spec','evidence','verdict') or type(text)!=str or not 0<len(text)<=2048:
            raise ValueError('Invalid Job field')
        return dual('join-job-text-1',[kind,text])
    if op=='renew_room' and isinstance(actor,Reader):
        return authorize_current(actor,args[0],int(time.time()))
    if op=='sync_current' and isinstance(actor,Reader):
        parts,pins,prior,bundle=args
        actor.detached=bundle
        return standing_dispatch('sync_wallet',parts,pins,prior)
    return standing_dispatch(op,*args)

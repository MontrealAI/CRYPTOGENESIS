"""Prepare and audit a governed TEST replacement. Never vote or import keys."""
from contextlib import closing, redirect_stdout
from io import StringIO
from types import SimpleNamespace
import os
import fcntl

from engine import Node, codec, connect, data, digest, private, read, require, sha, wallet
import discovery
import enrollment


def check_target(directory,root,home):
    private(directory.parent)
    require(directory.is_absolute() and directory.resolve()==directory and
            not directory.is_relative_to(root) and not directory.is_relative_to(home)
            and not root.is_relative_to(directory) and not home.is_relative_to(directory),
            'dedicated custody directory required')


def guided(a):
    # No action accepts a key, peer, transaction or path from the browser.
    import control as ctl
    folder=a.directory
    check_target(folder,ctl.ROOT,ctl.HOME)
    config=discovery.configured()
    require(config and data(ctl.HOME/'network')==digest(config).encode(),'commissioned observer required')
    with closing(connect(ctl.BASE)) as db:
        db.execute('PRAGMA query_only=ON')
        db.execute('BEGIN')
        node=Node.load(db)
        # A newer network head requires observer catch-up before any action.
        discovery.sync(db,node,config,{})
        node.authenticate(node.head,archived=False)
        return step(node,folder,a.step,a.confirmation)


def step(node,folder,action,confirmation):
    require(not node.identity['archive'] and 'discovery' in node.identity,'observer only')
    if action=='prepare':
        with redirect_stdout(StringIO()):
            enrollment.keys(folder)
        wallet.write_json(folder/'binding.json',dict(schema='omega.move.test.v1',
            discovery=node.identity['discovery'],policy=digest(read(folder/'policy-public.json')),
            height=node.chain.height,block=node.chain.tip))
    private(folder)
    fd=os.open(folder,os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        return inspect(node,folder,action,confirmation)
    finally:
        os.close(fd)


def inspect(node,folder,action,confirmation):
    binding=read(folder/'binding.json')
    policy=digest(read(folder/'policy-public.json'))
    height=binding['height']
    row=node.db.execute('SELECT cp FROM blocks WHERE height=?',(height,)).fetchone()
    require(row and binding==dict(schema='omega.move.test.v1',policy=policy,
            discovery=node.identity['discovery'],height=height,
            block=codec.loads(row[0])['statement']['block_id']),'different preparation')
    result=dict(checkpoint=digest(node.head),policy=policy,prepared=height,phase='prepared')
    path=folder/'proposal.json'
    lock=folder/'request.json'
    if not path.exists():
        require(action!='prove' and not lock.exists(),'missing request')
        return result
    raw=data(path)
    request=codec.loads(raw)
    body=request['body']
    payload=body['payload']
    require(policy==digest(payload['policy']),'wrong replacement policy')
    pin=sha(raw)
    if lock.exists():
        require(read(lock)==dict(request=pin),'conflicting request')
    result.update(incoming=payload['incoming'],outgoing=payload['outgoing'],proposal=pin)
    move=node.moves.get(payload['incoming'])
    if move:
        require(action=='inspect' and move['request']==digest(request) and move['authorized']>height
                and payload['outgoing'] in node.chain.state['retired_validators']
                and digest(node.chain.state['validators'][payload['incoming']])==policy,'different cutover')
        return dict(result,phase='counted' if move['first_vote'] else 'active',**move)
    args=SimpleNamespace(directory=folder,proposal=path,proposal_sha=pin,floor=node.floor())
    enrollment.review(args,node)
    dest=folder/('possession-'+pin+'.json')
    if action=='prove':
        require(confirmation==pin and not dest.exists(),'confirm exact proposal once')
        if not lock.exists():
            wallet.write_json(lock,dict(request=pin))
        with redirect_stdout(StringIO()):
            enrollment.prove(args,node)
    if dest.exists():
        proof=read(dest)
        from cryptogenesis import ledger
        require(proof['request']==pin and lock.exists(),'unknown proof')
        node.chain.prepare_block([ledger.envelope(body,proof=proof['proof'],approvals=request['approvals'])])
        result['phase']='awaiting'
    else:
        result['phase']='review'
    return result

"""Local operator controls only. No URLs, commands or paths accepted from the browser."""
import json
import os
from pathlib import Path
import socket
import stat
import struct
import sys
import time

CONTROL=Path('/run/omega-gateway/control')


def request(action='status',state=None,approval=None):
    message={'action':action}
    if action=='enable':
        if not (approval and state and state.get('writer') and state.get('stage')=='following'
                and state['archive'] is False and time.time()<state['expires']
                and 0<=time.time()-state['updated']<45):
            raise ValueError('fresh TEST observer required')
        message.update(approval=approval,chain=state['chain'],first=state['first'],checkpoint=state['checkpoint'])
    info=CONTROL.lstat()
    with socket.socket(socket.AF_UNIX,socket.SOCK_SEQPACKET) as s:
        s.settimeout(35 if action=='enable' else 2)
        s.connect(str(CONTROL))
        _,uid,_=struct.unpack('3i',s.getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED,12))
        if not stat.S_ISSOCK(info.st_mode) or uid!=info.st_uid or uid in (0,os.getuid()):
            raise ValueError('wrong service identity')
        s.sendall(json.dumps(message).encode())
        return json.loads(s.recv(2048))


def status():
    try:
        return request()
    except (OSError,ValueError):
        return dict(state='unavailable')


if __name__=='__main__':
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    import control
    args=sys.argv[1:]
    if args==['status']:
        result=status()
    elif args==['disable']:
        result=request('disable')
    elif len(args)==2 and args[0]=='enable':
        state=control.read(control.HOME/'status.json')
        state['writer']=control.running()
        result=request('enable',state,args[1])
    else:
        sys.exit('gateway status | enable APPROVAL_SHA256 | disable')
    print(json.dumps(result))

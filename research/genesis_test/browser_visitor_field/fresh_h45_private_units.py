"""Render the owner-first service only. No systemd operations."""
from fresh_h45_https import units
from fresh_h45_link import binding,need,fingerprint
from fresh_h45_relay import encode
from fresh_h45_supervisor import ROOT
import re


def render(*,client,server,channel,prior,**kw):
    run=kw['run']
    need(binding(run,client,server,kw['stop'])==channel and re.fullmatch('[0-9a-f]{64}',prior))
    conf=encode(dict(run=run,private=kw['private'],mac=kw['mac'],client=client,
                     server=server,channel=channel,prior=prior,stop=kw['stop'],
                     expires=kw['expires'],edge=kw['edge_sha']))
    files=units(**kw)
    name='omega-h45-'+run
    key=name+'.service'
    text=files[key].decode()
    start=[line for line in text.splitlines() if line.startswith('ExecStart=')]
    need(len(start)==1 and '/gateway.py serve ' in start[0])
    text=text.replace(start[0],f'ExecStart=/usr/bin/python3 -ISB {ROOT/run}/fresh_h45_supervisor.py {run} {fingerprint(conf)}')
    # Prevent socket activation from starting another ceremony on disconnect.
    text=text.replace('[Unit]\n','[Unit]\nStartLimitIntervalSec=infinity\nStartLimitBurst=1\n')
    need('/gateway.py' not in text and text.count('ExecStart=')==1)
    text=text.replace('[Service]\n','[Service]\nRuntimeDirectory=omega-h45-private-'+run+'\nRuntimeDirectoryMode=0700\nRuntimeDirectoryPreserve=no\n'.replace('\\\n','\n'))
    files[key]=text.encode()
    return files,conf

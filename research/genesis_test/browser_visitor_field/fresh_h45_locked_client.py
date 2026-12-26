"""Attended Ubuntu transport check only. No vault, wallet or signing interface.
Receive all run parameters separately from the authenticated controller.
"""
import time
from fresh_h45_link import Window,owner_connect,binding,fingerprint,need


def check(folder,ip,run,client,server,stop):
    need(time.time()<stop-90 and stop<=time.time()+1200)
    channel=binding(run,client,server,stop)
    peer=owner_connect(folder,ip,run,client,server,Window(stop,lambda:True))
    try:
        challenge=peer.read(32)
        need(len(challenge)==32)
        reply=fingerprint(challenge+channel.encode()).encode()
        peer.write(reply)
        receipt=peer.read(64)
        need(receipt==fingerprint(reply+challenge).encode())
        peer.write(receipt)
        return receipt.decode('ascii')
    finally:
        peer.close()

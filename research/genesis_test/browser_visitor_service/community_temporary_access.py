"""Bounded companion for the first active controller without on-demand EIC refresh.
No permanent key, role, network change or host launch. Stop with the active controller.
"""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import os,time,json
from community_public_guard import live
from fresh_h45_cloud import digest,need

def maintain(aws,path,refresh):
    plan=json.loads((path/"active.json").read_bytes())
    initial=json.loads((path/"readback.json").read_bytes())
    need(digest(plan)==initial["plan"])
    pid=int((path/"pid").read_text())
    proc=Path("/proc")/str(pid)
    stamp=proc.stat().st_ino
    def active():
        return (time.time()<plan["stop"]-60 and proc.exists() and proc.stat().st_ino==stamp
                and not (path/"STOP").exists())
    while active() and not (path/"public-restore-claimed.json").exists():time.sleep(1)
    while active():
        start=time.monotonic()
        current=live(aws,plan,initial["plan"])
        need(current["stop"]==initial["stop"] and current["cleanup"]==initial["cleanup"])
        if not active():return
        with ThreadPoolExecutor(4) as pool:list(pool.map(refresh,sorted(plan["seats"])))
        print("SEAT ACCESS REFRESHED",int(time.time()),flush=True)
        while active() and time.monotonic()<start+40:time.sleep(1)

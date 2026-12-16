"""Optional Linux memory sampling of the isolated TEST signer process and descendants."""
from pathlib import Path
import sys
import time


def identity(path):
    # Account for parentheses and spaces inside comm. Only retain PPID and start time.
    fields=(path/'stat').read_bytes().rsplit(b')',1)[1].split()
    return int(fields[1]),int(fields[19])


def measure(pid,started,proc=Path('/proc')):
    children={}
    stamps={}
    for entry in proc.iterdir():
        if not entry.name.isdecimal():
            continue
        try:
            parent,start=identity(entry)
        except (FileNotFoundError,ProcessLookupError,PermissionError):
            continue
        children.setdefault(parent,[]).append(int(entry.name))
        stamps[int(entry.name)]=start
    if stamps.get(pid)!=started:
        return None
    pending=[pid]
    seen=set()
    total=0
    while pending:
        target=pending.pop()
        if target in seen:
            continue
        seen.add(target)
        pending.extend(children.get(target,()))
        path=proc/str(target)
        try:
            if identity(path)[1]!=stamps[target]:
                continue
            stats=(path/'smaps_rollup').read_text()
        except (FileNotFoundError,ProcessLookupError):
            continue
        total+=int(next(line for line in stats.splitlines() if line.startswith('Pss:')).split()[1])
    return len(seen),total


def record(pid):
    started=identity(Path('/proc')/str(pid))[1]
    while True:
        result=measure(pid,started)
        if result is None:
            break
        print(int(time.time()),*result,flush=True)
        time.sleep(2)


if __name__=='__main__':
    record(int(sys.argv[1]))

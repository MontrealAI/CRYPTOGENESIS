"""Local resolver for the combined TEST runner with only lo in its network namespace."""
import argparse
import asyncio
import os
from pathlib import Path
import socket
import sys

HERE = Path(__file__).resolve().parent


class LocalLoop(asyncio.SelectorEventLoop):
    async def getaddrinfo(self, host, port, *, family=0, type=0, proto=0, flags=0):
        # AI_ADDRCONFIG can reject even localhost in a loopback-only namespace.
        # Retain the original URL, TLS hostname check, HTTP Host and origin checks.
        if host == 'localhost' and port == 8765 and family == socket.AF_INET and type == socket.SOCK_STREAM:
            host = '127.0.0.1'
            flags = (flags & ~socket.AI_ADDRCONFIG) | socket.AI_NUMERICHOST
        return await super().getaddrinfo(host, port, family=family, type=type,
                                         proto=proto, flags=flags)


if __name__=='__main__':
    os.umask(0o077)
    if (not sys.flags.isolated or not sys.dont_write_bytecode or not __debug__ or
            os.geteuid()==0 or os.listdir('/sys/class/net')!=['lo']):
        raise SystemExit('Disposable isolated loopback TEST worker only')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fresh-lab',required=True,action='store_true')
    for key in ('root','fronts','web','app','kit'):
        parser.add_argument(key,type=Path)
    args = parser.parse_args()
    sys.path.insert(0,str(HERE.parent/'integrated'))
    from reboot_trial import test
    with asyncio.Runner(loop_factory=LocalLoop) as runner:
        runner.run(test(args.root,args.fronts,args.web,args.app,args.kit))

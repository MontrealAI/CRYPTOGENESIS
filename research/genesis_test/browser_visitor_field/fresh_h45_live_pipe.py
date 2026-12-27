"""Authenticated, read-only two-runtime observation. No signing or EC2 writes.
Use from a verified controller directory with its four SDK pipe companions.
The controller must authenticate the stock runtime and inventory separately.
"""
import sys,time,json,subprocess,secrets
from pathlib import Path


def run():
    root=Path(__file__).resolve().parent
    sys.path.insert(0,str(root))
    from fresh_h45_sdk_pipe import Observer,supervise,digest
    from fresh_h45_cloud import need
    mode,argument,deadline,pin,baseline=sys.argv[1:]
    stop=int(deadline)
    cfg=json.loads((root/'inventory.json').read_bytes())
    need(digest(cfg)==pin and cfg['schedules']==[] and stop<cfg['expires'])
    if mode=='child':
        need(sys.flags.isolated and sys.flags.no_site and 'boto3' not in sys.modules)
        channel=Observer(int(argument),stop)
        try:
            challenge=secrets.token_hex(32)
            raw=channel.read(cfg,pin,challenge,time.time)
            need(digest(raw['rules'])==baseline and not raw['schedules']
                 and all(h['state']=='stopped' for h in raw['hosts'].values()))
            print(json.dumps(dict(status='idle-observed',time=raw['observed_at'],
                  hosts=len(raw['hosts']),schedules=0,receipt=digest(raw)),sort_keys=True))
        finally:
            channel.close()
        return
    need(mode=='parent')
    import boto3
    abi,stock=map(Path,json.loads(argument))
    lib=stock/'candidate/lib'
    def launch(fd):
        return subprocess.Popen([str(abi/'ld-linux-x86-64.so.2'),'--library-path',
            f'{abi}:{lib}:{stock}/python/lib',str(stock/'python/bin/python3.12'),
            '-ISB',str(root/Path(__file__).name),'child',str(fd),deadline,pin,baseline],
            pass_fds=(fd,),stdin=subprocess.DEVNULL,env={'PATH':'/usr/bin:/bin',
            'CRYPTOGENESIS_BUNDLED_LIBCRYPTO':str(lib/'libcrypto.so.3'),
            'CRYPTOGENESIS_LIBSODIUM':str(lib/'libsodium.so.23')})
    supervise(boto3,{pin:cfg},stop,launch)


if __name__=='__main__':
    run()

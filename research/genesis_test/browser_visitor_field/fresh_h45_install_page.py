"""Install exactly the independently reconstructed renewal delta.
Uses a dedicated pinned conduit before the gateway compares the manifest.
No client-supplied paths. The initial immutable tree must already be staged.
"""
import os,stat
from fresh_h45_link import need,fingerprint
from fresh_h45_relay import parse,encode
from fresh_h45_reconstruct import rebuild
from fresh_h45_publication import read,write,protected,pin,receive,Publisher,SettlementEdge

CHANGED={'verify.js','index.html','fr.html'}


def install_page(root,initial,actual,stop):
    protected(root)
    need(root.resolve(strict=True)==root and pin(root.name) and pin(initial))
    source=root/'initial'
    protected(source)
    old=read(source/'build.json',16384)
    need(fingerprint(old)==initial)
    doc=parse(old)
    files=doc['files']
    need(len(files)==22 and CHANGED<=files.keys())
    data={}
    for name in files:
        p=source/name
        need(p.is_relative_to(source) and '..' not in p.parts and str(p.relative_to(source))==name)
        data[name]=read(p,12<<20)
    head=parse(actual)['profile']['walletFloor']['head']
    plan=dict(gateway_build=initial,stop=dict(at=stop))
    need(rebuild(old,plan,data,doc['profile']['walletFloor']['head'],head)==actual)
    return data


def guest(stream,root,initial):
    try:
        stop=stream.window.stop
        need(stream.read(64)==root.name.encode())
        actual=stream.read(16384)
        data=install_page(root,initial,actual,stop)
        conf=root/'runtime.json'
        st=conf.lstat()
        need(st.st_uid==0 and stat.S_IMODE(st.st_mode)==0o440)
        cfg=parse(read(conf,16384))
        need(cfg['buildSha256']==initial and cfg['build']==str(root/'public')
             and cfg['expires']<=stop)
        for name in sorted(CHANGED):
            data[name]=stream.read(3<<20)
        folder=root/'.pending'
        folder.mkdir(mode=0o700)
        for name,h in parse(actual)['files'].items():
            need(fingerprint(data[name])==h)
            path=folder/name
            path.parent.mkdir(parents=True,exist_ok=True)
            write(path,data[name])
            need(fingerprint(read(path,12<<20))==h)
        write(folder/'build.json',actual)
        for path in folder.rglob('*'):
            if path.is_dir():path.chmod(0o755)
        folder.chmod(0o755)
        build=fingerprint(actual)
        tmp=root/'.config'
        write(tmp,encode(dict(cfg,buildSha256=build)),0o400)
        os.chown(tmp,0,st.st_gid)
        tmp.chmod(0o440)
        stream.window.left()
        need(not (root/'public').exists())
        folder.rename(root/'public')
        os.replace(tmp,conf)
        need(read(root/'public/build.json',16384)==actual and parse(read(conf,16384))==dict(cfg,buildSha256=build))
        stream.write(build.encode())
    except BaseException:
        stream.close()
        raise
    receive(stream,root)


def controller(page,plan,stream,output,verify_https,shutdown):
    def deploy(actual,assets,stop):
        need(stop==stream.window.stop)
        stream.write(plan['run'].encode())
        stream.write(actual)
        for name in sorted(CHANGED):stream.write(assets[name])
        return stream.read(64).decode('ascii')
    return SettlementEdge(page,plan,Publisher(stream,plan['run'],output),deploy,verify_https,shutdown)

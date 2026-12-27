"""Single disposable TEST job. No guest key material may be logged or exported."""
import hashlib,json,os,secrets,shutil,subprocess,sys
from pathlib import Path
def check(ok,label):
    if not ok:
        raise SystemExit('HOLD '+label)
def boot(stage,stage_dir,media,pin):
    print('Starting '+stage,flush=True)
    r=stage_dir/stage
    r.mkdir(mode=0o700)
    shutil.copyfile('image/base',r/'root')
    (r/'phase').write_text(stage)
    (r/'pin').write_text(pin)
    (r/'unlock').write_bytes((stage_dir/'key').read_bytes())
    with (r/'root').open('ab') as stream:
        subprocess.run(['cpio','-o','-H','newc','--owner=0:0'],cwd=r,stdout=stream,
                       input=b'phase\npin\nunlock\n',check=True)
    cmd=['qemu-system-x86_64','-nodefaults','-no-reboot','-display','none','-serial','stdio',
         '-machine','accel=kvm','-cpu','host','-smp','2','-m','3584','-nic','none',
         '-device','virtio-rng-pci','-kernel','image/kernel','-initrd',str(r/'root'),
         '-drive',f'file={media},format=raw,if=virtio'+(',readonly=on' if pin else ''),
         '-append','console=ttyS0 panic=2 quiet loglevel=3 rdinit=/init']
    result=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=360)
    shutil.rmtree(r)
    lines=result.stdout.decode('utf8','replace').splitlines()
    for row in lines[-65:]:
        print('  '+row[:900],flush=True)
    check(result.returncode==0 and 'Guest shutdown complete' in lines,'power off')
    records=[json.loads(s[9:]) for s in lines if s.startswith('GUEST_OK ')]
    check(len(records)==1 and records[0]['stage']==stage,'guest result')
    if stage=='second':
        settlements=[json.loads(x) for x in lines if x.startswith('{"height":')]
        check(len(settlements)==1,'settlement record')
        s=settlements[0]
        check(s['height']==2 and s['confirmed_pending']==records[0]['waiting'] and s['atoms']==10**18
              and s['renewals']>0 and s['external_resubmissions']==0 and s['journals']==10,'pending payment')
    return records[0]

def main():
    os.umask(0o077)
    check(os.geteuid()!=0 and os.access('/dev/kvm',os.R_OK|os.W_OK),'KVM user')
    stage,root=sys.argv[1:]
    ram=Path(root).resolve(strict=True)
    check(ram.parent==Path('/dev/shm') and ram.name.startswith('test-rc7-') and ram.is_dir()
          and ram.stat().st_uid==os.getuid() and ram.stat().st_mode & 0o077==0,'temporary controller')
    media=ram/'sealed.img'
    if stage=='first':
        check(not list(ram.iterdir()),'fresh source')
        with media.open('xb') as f:
            f.truncate(32*1024*1024)
        (ram/'key').write_text(secrets.token_hex(32))
        a=boot('first',ram,media,'')
        # Only a clean power-off creates the transition record.
        with (ram/'stopped').open('x') as f:
            json.dump(a,f)
        return
    check(stage=='second' and not (ram/'first').exists(),'cold takeover')
    (ram/'claimed').touch(exist_ok=False)
    a=json.loads((ram/'stopped').read_bytes())
    with media.open('rb') as f:
        size=int.from_bytes(f.read(8),'big')
        check(0<size<=30000000 and hashlib.sha256(f.read(size)).hexdigest()==a['pin'],'external pin')
    b=boot('second',ram,media,a['pin'])
    check(a['boot']!=b['boot'] and {k:v for k,v in a.items() if k not in ('stage','boot')}==
          {k:v for k,v in b.items() if k not in ('stage','boot')},'boot identity and state')
    print('PASS two cold Linux boots, original offline, same H1, one original pending settlement, zero resubmissions')
    print('TEST only. One hypervisor and volatile recovery controller. No operational custody or live authority.')
if __name__=='__main__':
    main()

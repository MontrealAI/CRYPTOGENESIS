import sys,subprocess
def isolated(role,home,name,mode):
    py='/usr/bin/python3.13'
    cmd=['unshare','-Urnmupf','--kill-child','--mount-proc','bwrap','--unshare-uts','--unshare-pid','--die-with-parent','--hostname','test-'+name.lower(),
        '--ro-bind','/usr','/usr','--symlink','usr/bin','/bin','--symlink','usr/lib','/lib','--symlink','usr/lib64','/lib64',
        '--ro-bind','/etc/ld.so.cache','/etc/ld.so.cache',
        '--proc','/proc','--dev','/dev','--tmpfs','/tmp','--ro-bind',str(role),'/code','--bind',str(home),'/data','--chdir','/data','--',py,'-IBS','-c',
        'import sys,runpy;sys.path.insert(0,"/code");runpy.run_module("necessity.host",run_name="__main__")',name,mode]
    return subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,env={'PATH':'/usr/bin:/bin','CRYPTOGENESIS_BUNDLED_LIBCRYPTO':'/usr/lib/x86_64-linux-gnu/libcrypto.so.3','LC_ALL':'C','CRYPTOGENESIS_LIBSODIUM':'/usr/lib/x86_64-linux-gnu/libsodium.so.23'})

"""Offline full duplex crossing and loss test. No host access."""
import socket,time,threading
from community_multiplex import channels
a,b=socket.socketpair()
stop=int(time.time())+120
def open_end(s):
    f=s.makefile("rwb",buffering=0)
    return f,channels(f,f,stop,lambda:True)
fa,x=open_end(a)
fb,y=open_end(b)
done=[]
def echo(i):
    for _ in range(8):y[i].write(y[i].read())
def check(i):
    for j in range(8):
        data=bytes([i,j])*[32,1048576,524288][i]
        x[i].write(data)
        assert x[i].read()==data
    done.append(i)
threads=[threading.Thread(target=f,args=(i,)) for f in (echo,check) for i in range(3)]
for t in threads:t.start()
for t in threads:t.join()
assert sorted(done)==[0,1,2]
a.shutdown(socket.SHUT_RDWR)
for s in (*x,*y):
    try:s.read(1)
    except (OSError,ValueError):pass
    else:raise AssertionError("missing EOF")
print("PASS: three streams, 24 exchanges, loss propagated")

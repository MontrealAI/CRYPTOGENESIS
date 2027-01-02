import sqlite3 as sql,itertools,tempfile,sys,subprocess,os,zipfile,csv,json,io
from pathlib import Path
assert __debug__
def con(p):
 c=sql.connect('file:'+str(p)+'?mode=rw',uri=True,isolation_level=None,timeout=15)
 c.execute('pragma synchronous=FULL')
 return c
def transact(c,event,cut=-1):
 def stop(i):
  if cut==i:os._exit(77)
 stop(0);c.execute('begin immediate');stop(1)
 e,scope=c.execute('select * from office').fetchone()
 if event=='switch':
  c.execute('update office set epoch=2');c.commit();return 'fenced'
 if int(event)!=e:c.rollback();return 'obsolete'
 if c.execute('select count(*) from paid').fetchone()[0]:c.rollback();return 'known'
 c.execute('insert into paid values(?,?)',(scope,e));stop(2)
 for i in range(7):
  assert c.execute('update obligation set done=1 where i=? and done=0',(i,)).rowcount==1
  stop(3+i)
 assert c.execute('update balance set amount=amount-1 where id=1 and amount>=1').rowcount==1;stop(10)
 c.execute('update balance set amount=amount+1 where id=2');stop(11)
 c.commit();stop(12);return 'paid'
if len(sys.argv)>1:
 print(transact(con(sys.argv[1]),sys.argv[2],int(sys.argv[3])));sys.exit()
batch={'native': ['fixture-native', [14, 14, 44, 16], [14, 13, 45, 16], ['19/0', '19/1', '19/2', '19/3', '19/4', '19/5', '19/6']], 'reserve': ['fixture-reserve', [14, 14, 44, 16], [14, 13, 45, 16], ['19/0', '19/1', '19/2', '19/3', '19/4', '19/5', '19/6']]}
def setup(p,m):
 key,b,a,ids=batch[m]
 assert len(set(ids))==7
 c=sql.connect(p,isolation_level=None)
 c.executescript('create table office(epoch,scope);create table paid(id primary key,e);create table obligation(i primary key,claim unique,done);create table balance(id primary key,amount);')
 c.execute('insert into office values(1,?)',(key,));c.executemany('insert into balance values(?,?)',enumerate(b));c.executemany('insert into obligation values(?,?,0)',enumerate(ids))
 return c
def verify(c,m):
 assert c.execute('select count(*) from paid').fetchone()==(1,)
 assert c.execute('select sum(done) from obligation').fetchone()==(7,)
 assert [x[0] for x in c.execute('select amount from balance order by id')]==batch[m][2]
 return c.execute('select e from paid').fetchone()[0]
rows=[]
for m in batch:
 for seq in sorted(set(itertools.permutations('11S22'))):
  c=setup(':memory:',m);result=[]
  for x in seq:result.append(transact(c,'switch' if x=='S' else x))
  if c.execute('select count(*) from paid').fetchone()[0]==0:result.append(transact(c,'2'))
  assert verify(c,m)==(1 if seq.index('1')<seq.index('S') else 2)
  rows.append([m,''.join(seq),' '.join(result),verify(c,m)]);c.close()
 for k in range(13):
  with tempfile.TemporaryDirectory() as t:
   p=Path(t)/'db';setup(p,m).close()
   cmd=[sys.executable,'-B',__file__,str(p)]
   assert subprocess.run(cmd+['1',str(k)]).returncode==77
   c=con(p);assert c.execute('select count(*) from paid').fetchone()==(int(k==12),)
   transact(c,'switch')
   jobs=[subprocess.Popen(cmd+[e,'-1'],stdout=subprocess.PIPE) for e in '11222']
   res=sorted(q.communicate()[0].decode().strip() for q in jobs)
   assert all(q.returncode==0 for q in jobs) and res.count('obsolete')==2
   assert verify(c,m)==(1 if k==12 else 2)
   rows.append([m,'exit'+str(k),' '.join(res),verify(c,m)]);c.close()
with open('receiver.csv','w') as f:
 w=csv.writer(f);w.writerow('mode schedule result paid_by_epoch'.split());w.writerows(rows)
# Explicit impossibility control. No authoritative status or idempotent receiver.
with open('unknown.csv','w') as f:
 w=csv.writer(f);w.writerow('prior retry total'.split())
 for x,y in itertools.product(range(2),repeat=2):w.writerow([x,y,x+y])
 assert not any(all(x+y==1 for x in range(2)) for y in range(2))

import itertools as it,csv,json,zipfile,io
from pathlib import Path
assert __debug__
def save(f,h,rows):
 with open(f+'.csv','w') as out:
  w=csv.writer(out);w.writerow(h.split());w.writerows(rows)
sets=[{j for j in range(4) if i>>j&1} for i in range(16)]
quorums=[s for s in sets if len(s)==3]
# A four-member old roster can either retain live authority or use a previously
# completed 3/4 irrevocable release. Silence is never a release.
cases=[]
for closed,old,new,live,mandate,clear in it.product(range(16),range(16),range(16),[0,1],[0,1],[0,1]):
 a,b,c=map(lambda x:sets[x],(closed,old,new))
 sealed=any(q<=a for q in quorums)
 old_live=any(q<=b-a for q in quorums)
 successor=bool(sealed and any(q<=c for q in quorums) and live and mandate and clear)
 assert not(old_live and successor)
 assert successor==(len(a)>=3 and len(c)>=3 and live==mandate==clear==1)
 cases.append([closed,old,new,live,mandate,clear,int(old_live),int(successor),int(not(old_live or successor))])
save('handoff','sealed old_online new_online current authorized outcome_clear old_quorum successor neither',cases)
# Independent read/write domains, with t lost and f incorrect disclosures.
# symmetric quorum must also intersect another quorum beyond f.
front=[]
for t,f in it.product(range(4),range(3)):
 for n in range(1,14):
  for q in range(1,n+1):
   if q<=n-t and 2*q>n+f:
    front.append([t,f,n,q,2*q-n]);break
  else:continue
  break
 assert n==2*t+f+1
save('frontier','absent faulty_among_responses minimum_n quorum overlap',front)
# loss sets on storage and marker plane. Require both read thresholds. No independence assumption.
r=[]
for masks in it.product(range(16),repeat=2):
 a,b=[sets[i] for i in masks]
 r.append([*masks,len(a),len(b),int(len(a)<=1 and len(b)<=1)])
save('loss','store_loss mark_loss stores_lost marks_lost can_continue',r)
# equal visible state for never-paid and erased post-payment worlds.
r=[]
for n in range(19,47):
 for action in ('retry','skip','wait'):
  for prior in [0,1]:
   r.append([n,action,prior,'same',prior+int(action=='retry'),int(action=='wait')])
save('erasure','slot action prior_effect observation resulting_effect open',r)
# counts of logical journal payload for every continuation. Excludes SQLite and transport.

import json,numpy as np
base=json.load(open('FAULT-DOMAIN-COMMITTEE-RESULT.json'));rng=np.random.default_rng(584909)
out=[]
for groups,n in [(100,20),(100,128),(1000,20),(1000,128)]:
 r=next(x for x in base['rows'] if x['groups']==groups and x['committee']==n)
 # For equal groups, exact multivariate hypergeometric distribution.
 counts=rng.multivariate_hypergeometric(np.full(groups,1000000//groups,dtype=int),n,size=6000)
 seen=(counts>0).sum(axis=1).mean();cum=np.cumsum(np.sort(counts,axis=1)[:,::-1],axis=1)
 s=(cum>=r['safety_overlap']).argmax(axis=1)+1;l=(cum>=r['withhold_block']).argmax(axis=1)+1
 assert abs(seen-r['exact_expected_distinct_groups'])<.15
 assert abs(s.mean()-r['mean_min_owners_conflict_exposure'])<.15 and abs(l.mean()-r['mean_min_owners_block'])<.15
 out.append(dict(groups=groups,committee=n,trials=6000,unique_mean=float(seen),min_s_mean=float(s.mean()),min_l_mean=float(l.mean())))
print(json.dumps(dict(scope='independent NumPy multivariate hypergeometric method with fresh seed',rows=out),indent=2))

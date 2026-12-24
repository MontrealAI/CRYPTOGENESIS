from community_protections import specification,backups,verify,request,controls,digest
from copy import deepcopy

def test_public_schedules():
    hosts={"i-%08d"%i:{} for i in range(5)}
    cfg=dict(account="000000000000",hosts=hosts,gateway=next(iter(hosts)),
             gateway_group="sg-11111111",endpoint_group="sg-22222222",schedule_group="demo")
    role="arn:aws:iam::000000000000:role/demo-stop"
    stop=1800000000
    for certificate,ids in [(True,{}),(False,dict(web="sgr-12345678",out="sgr-12345679",**{"in":"sgr-12345670"}))]:
        spec=specification(cfg,"a"*64,role,stop,ids)
        jobs=[request(spec,r) for r in [spec["stop"],*spec["cleanup"]]]+backups(cfg,spec,certificate)
        for job in jobs:
            job["Arn"]="arn:aws:scheduler:us-east-2:000000000000:schedule/demo/"+job["Name"]
        primary=verify(cfg,spec,jobs,certificate,stop-3500)
        if not certificate:
            assert len(jobs)==7 and controls(spec,digest(spec),primary,stop-3500)["stop"]["armed"]
        for i in range(len(jobs)):
            mutated=deepcopy(jobs)
            mutated[i]["Target"]["Input"]="{}"
            for rows in [mutated,jobs[:i]+jobs[i+1:]]:
                try:verify(cfg,spec,rows,certificate,stop-3500)
                except ValueError:continue
                raise AssertionError("incorrect schedule accepted")

if __name__=="__main__":
    test_public_schedules()

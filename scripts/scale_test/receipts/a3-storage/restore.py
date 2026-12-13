"""Reconstruct only the sealed #184 attempt 3 adverse archive. No dispatch."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
import grouped_history as history
import read_producer_250 as read
from route_timing import events, at, span
from ladder_index import digest

INDEX="022e142335776467784495d3f7536f08f000004b79ab684dc77b10af6bee3723"
ROUTE="4cff4c248476e77cec876f6719070891bc034ffc46263ecfafc3f2785971c60c"
LOG="4fdf06f38de1e5cf092c8e52e120baa281b47627b3036ce037c05a6008fde234"


def verify(folder,restore=False):
    snapshot = read.route_stage.prior.read(folder/"snapshot.json")
    result,receipt = read.catalog(snapshot,folder)
    assert result["pins"]==dict(index=INDEX,route_pin=ROUTE,subsets=None)
    assert result["producer_log_sha256"]==LOG and result["conclusion"]=="failure"
    assert result["campaign"]=="failure" and not result["qualification_credit"]
    jobs = read.lc.unique(snapshot["jobs"],"name")
    assert jobs["replay"]["conclusion"]=="skipped" and jobs["replay"]["id"]==150914284882
    p = events((folder/"producer.log").read_text(encoding="utf-8-sig"))
    command = at(p,'bash scripts/scale_test/installed.sh "stage-$N"')
    seal = at(p,'index="$(python -IB scripts/scale_test/ladder_index.py',start=command)
    begin = at(p,"##[group]Run ",stop=command,last=True)
    index = at(p,"##[group]Run ",stop=seal,last=True)
    pack = at(p,"route_event=pack-begin ",start=index)
    upload = at(p,"route_event=pack-end ",start=pack)
    sent = at(p,"Artifact stage-",start=upload)
    position = upload
    for row in result["objects"]:
        position = at(p,"SHA256 digest of uploaded artifact is "+row["sha256"],start=position,stop=sent)
        assert p[position][1].endswith(row["sha256"])
    result.update(replay_job=jobs["replay"]["id"],replay="skipped",clean_replay_sha256=None,
        host_zip=read.HOST_ZIP,route_zip=digest(folder/"stage.zip"),group_pin=receipt["pin"],
        group_manifest=receipt["plan"]["manifest"], files=receipt["stream"]["files"],
        parts=receipt["stream"]["parts"],scope="interrupted 250 a3 only",
        producer_intervals_s=dict(command=span(p,begin,index),seal=span(p,index,pack),
            pack=history.operation_s(p,pack,upload),segment_inside_pack=receipt["segment_ns"]/1e9,
            group_inside_pack=receipt["group_ns"]/1e9,upload_through_catalog=span(p,upload,sent),
            cleanup=span(p,sent,len(p)-1)),device_bytes=None,producer_staging_peak=None)
    if restore:
        disk = dict(free_bytes=read.route_meter.free(folder))
        fit = read.route_budget.transfer_fit(disk,"restore",result["wire_bytes"],result["stream_bytes"])
        assert not fit["missing_bytes"],fit
        with TemporaryDirectory(dir=folder) as tmp:
            read.route_stage.restore(folder/"groups",Path(tmp)/"parts",folder/"public",receipt,INDEX)
    return result


if __name__=="__main__":
    if not __debug__ or not sys.flags.isolated or sys.argv[2:] not in ([],["--restore"]):
        raise RuntimeError("use isolated Python with assertions and an evidence directory [--restore]")
    print(json.dumps(verify(Path(sys.argv[1]),len(sys.argv)==3),indent=2,sort_keys=True))

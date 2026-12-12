"""Read-only timing of the pinned #184 upload/download and verified 250 handoff."""
import argparse
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import legacy_cutover as lc
import route_budget
from legacy_cutover import require

UPLOAD = "##[group]Run actions/upload-artifact@330a01c490aca151604b8cf639adc76d48f6c5d4"
DOWNLOAD = "##[group]Run actions/download-artifact@634f93cb2916e3fdff6788551b99b062d0335ce0"
ANSI = re.compile(r"\x1b\[[0-9;]*m")


def events(log):
    result = []
    for line in log.lstrip("\ufeff").splitlines():
        ts, _, body = line.partition(" ")
        if ts.endswith("Z") and "T" in ts:
            result.append((datetime.fromisoformat(ts).timestamp(), ANSI.sub("", body)))
    require(result, "no timestamped records")
    return result


def at(lines, prefix, *, start=0, stop=None, last=False):
    candidates = [i for i in range(start, len(lines) if stop is None else stop) if lines[i][1].startswith(prefix)]
    require(candidates, "missing action event " + prefix)
    return candidates[-1] if last else candidates[0]


def span(rows, i, j):
    delta = rows[j][0] - rows[i][0]
    require(i < j and delta > 0, "missing time interval")
    return round(delta, 6)


def transfer(producer, verifier, artifact):
    """Do not sum overlapping compression, streaming and decompression phases."""
    name, key, size, digest = (artifact[k] for k in ("name","id","size_in_bytes","digest"))
    require(type(key) is int and key > 0 and type(size) is int and size > 0
            and re.fullmatch("sha256:[a-f0-9]{64}",digest), "invalid artifact")
    pin = digest.split(":")[1]
    uploaded = at(producer, f"Artifact {name} has been successfully uploaded! Final size is {size} bytes. "
                            f"Artifact ID is {key}")
    require(producer[uploaded][1].endswith(f"Artifact ID is {key}"), "ambiguous upload ID")
    launch = at(producer, UPLOAD, stop=uploaded, last=True)
    begin = at(producer, "Beginning upload of artifact content", start=launch, stop=uploaded)
    end = at(producer, "Finished uploading artifact content", start=begin, stop=uploaded)
    at(producer, "SHA256 digest of uploaded artifact zip is "+pin, start=end, stop=uploaded)
    target = at(verifier, f"- {name} (ID: {key}, Size: {size}, Expected Digest: {digest})")
    fetch = at(verifier, DOWNLOAD, stop=target, last=True)
    stream = at(verifier, "Starting download of artifact to:", start=target)
    done = at(verifier, "Download artifact has finished successfully", start=stream)
    at(verifier, "SHA256 digest of downloaded artifact is "+pin, start=stream, stop=done)
    require(not any(msg.startswith(DOWNLOAD) for _,msg in verifier[target+1:done]), "download crossed actions")
    return dict(artifact_id=key, archive_bytes=size, archive_sha256=pin,
                zip_and_upload_action_s=span(producer,launch,uploaded),
                upload_stream_with_zip_s=span(producer,begin,end),
                download_and_unpack_action_s=span(verifier,fetch,done),
                download_stream_with_unpack_s=span(verifier,stream,done),
                separate_zip_s=None, separate_unpack_s=None), (launch,uploaded,fetch,done)


def stage250(producer, verifier, artifact, prior):
    p, v = events(producer), events(verifier)
    timing,(up,up_end,down,down_end) = transfer(p,v,artifact)
    command = at(p,'bash scripts/scale_test/installed.sh "stage-$N"')
    start = at(p,"##[group]Run ",stop=command,last=True)
    seal_cmd = at(p,'index="$(python -IB scripts/scale_test/ladder_index.py',start=command,stop=up)
    seal = at(p,"##[group]Run ",stop=seal_cmd,last=True)
    ps = at(p,"Current runner version:")
    vs = at(v,"Current runner version:")
    verify = at(v,"##[group]Run ",start=down_end)
    result = at(v,UPLOAD,start=verify)
    tail = at(v,"Finalizing artifact upload",start=result)
    first = lambda log: max(t for t,_ in log)
    stop_times = {int(m[1]) for _,body in p if (m:=re.fullmatch(r"\s*SCALE_STOP_AT: (\d+)",body))}
    require(len(stop_times) == 1,"missing or ambiguous producer deadline")
    deadline, = stop_times
    base = deadline - 335*60
    require(p[ps][0]-1 <= base <= p[start][0] < deadline, "wrong controller clock")
    runtime = prior["elapsed_s"]
    command_s = span(p,start,seal)
    require(0 < runtime <= command_s, "profile elapsed exceeds command time")
    # These are time spans observed in the job log. Setup before the first
    # timestamp and teardown after the last are not observable here.
    timing.update(
        producer_setup_to_campaign_s=span(p,ps,start),
        timer_start_offset_s=round(base-p[ps][0],6),
        campaign_command_budget_s=round(deadline-p[start][0],6),
        post_timer_margin_upper_s=round(p[ps][0]+359*60-deadline,6),
        campaign_command_s=command_s, profiled_elapsed_s=runtime,
        command_outside_profile_s=round(command_s-runtime,6),
        inventory_seal_s=span(p,seal,up),
        producer_tail_s=round(first(p)-p[up_end][0],6),
        producer_observed_s=round(first(p)-p[ps][0],6),
        verifier_setup_s=span(v,vs,down),
        replay_and_verify_s=span(v,verify,result),
        verifier_result_and_cleanup_s=round(first(v)-v[result][0],6),
        verifier_observed_s=round(first(v)-v[vs][0],6))
    require(tail > result and timing["producer_tail_s"] >= 0 and
            timing["verifier_result_and_cleanup_s"] > 0, "incomplete job logs")
    return timing


def measured(snapshot, folder):
    # This recomputes the boundary and consumes the complete original ZIP.
    # Never derive timings from a pasted PASS, an unrelated job or a host plan.
    state = lc.boundary(snapshot,folder,review_only=True)
    art = lc.passed250(snapshot)[lc.STAGE]
    raw = [(folder/name).read_bytes() for name in ("producer.log","replay.log")]
    time = stage250(*(v.decode("utf-8-sig") for v in raw),art,state["prior"])
    with ZipFile(folder/"stage.zip") as z:
        payload = sum(i.file_size for i in z.infolist())
        profile = json.loads(z.read("stage-250/profile-summary.json"))
        counts = json.loads(z.read("stage-250/native/public-retention.json"))["checkpoints"]
        files = sum(not i.is_dir() for i in z.infolist())
    require(payload == state["prior"]["selected_bytes"]+state["prior"]["subset_transport_bytes"]+
            len(index_bytes(folder/"stage.zip")), "public footprint differs from inventory")
    previous = dict(route_budget.exact.FIRST, inventory_pin=state["inventory_sha256"],
                    verified_pin=state["verified_sha256"])
    objects = [dict(id=art["id"],bytes=art["size_in_bytes"],sha256=art["digest"].split(":")[1])]
    return dict(previous=previous,control=route_budget.CONTROL,objects=objects,route_pin=None,
                timing=time, unpacked_public_bytes=payload, public_files=files,
                peak_profiled_workspace_bytes=profile["peak_sampled_workspace_growth_bytes"],
                observed_manifests=sum(row[1] for row in counts),
                producer_log_sha256=sha256(raw[0]).hexdigest(),replay_log_sha256=sha256(raw[1]).hexdigest(),
                launch_authorized=False)


def index_bytes(path):
    with ZipFile(path) as z:
        return z.read("inventory.json")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot",type=Path)
    parser.add_argument("--evidence",type=Path,required=True)
    args=parser.parse_args()
    print(json.dumps(measured(json.loads(args.snapshot.read_bytes()),args.evidence),sort_keys=True,indent=2))

"""Read one Actions job epoch in a dedicated, isolated step with actions:read."""
from http.client import HTTPSConnection, HTTPException
import json
import os
from pathlib import Path
import re
import signal
import sys
from time import sleep, time

sys.path.insert(0,str(Path(__file__).resolve().parent))
import route_budget as budget

REPO = "MontrealAI/CRYPTOGENESIS"
FIELDS = ("id","name","run_id","run_attempt","head_sha","status","labels","started_at")


def need(test):
    if not test:
        raise ValueError("invalid or unavailable Actions job clock")


def binding(role):
    run = os.environ["GITHUB_RUN_ID"]
    sha = os.environ["GITHUB_SHA"]
    need(role in ("produce","replay") and os.environ["GITHUB_JOB"] == role
         and os.environ["GITHUB_REPOSITORY"] == REPO and os.environ["GITHUB_RUN_ATTEMPT"] == "1"
         and re.fullmatch("[1-9][0-9]*",run) and re.fullmatch("[0-9a-f]{40}",sha))
    return int(run),sha


def validate(record, role):
    run,sha = binding(role)
    need(set(record) == set(FIELDS) and type(record["id"]) is int and record["id"] > 0
         and type(record["run_id"]) is int and type(record["run_attempt"]) is int
         and type(record["labels"]) is list and record["labels"] == ["ubuntu-24.04"]
         and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z",record["started_at"]))
    started = budget.job_start([record],run,sha,role)
    # Reject a clock ahead of this machine. Local time can never supply a start.
    need(0 < started <= time())
    return started


def read_clock(role):
    """Recheck the producer or reader binding after all prior work on this VM."""
    return validate(json.loads(os.environ["TEST_ATTEMPT_CLOCK"]),role)


def fetch(role, grant):
    run,sha = binding(role)
    need(grant and not any(c.isspace() for c in grant))
    path = f"/repos/{REPO}/actions/runs/{run}/attempts/1/jobs?per_page=100"
    for i in range(2):
        conn = HTTPSConnection("api.github.com",timeout=8)
        try:
            conn.request("GET",path,headers={"User-Agent":"docket-184-test-clock",
                "Accept":"application/vnd.github+json","Authorization":"Bearer "+grant})
            with conn.getresponse() as response:
                if response.status == 200:
                    obj = json.load(response)
                    jobs = obj["jobs"]
                    need(type(jobs) is list and obj["total_count"] == len(jobs))
                    budget.job_start(jobs,run,sha,role)
                    job, = [j for j in jobs if j["name"] == role]
                    record = {k:job[k] for k in FIELDS}
                    need(type(record["labels"]) is list and "ubuntu-24.04" in record["labels"])
                    record["labels"] = ["ubuntu-24.04"]  # expose only the checked runner label
                    validate(record,role)
                    return record
                # Never follow redirects, retry rate limits, or switch to anonymous.
                if response.status not in (500,502,503,504):
                    raise ValueError(f"Actions clock HTTP {response.status}")
        except (HTTPException,OSError):
            pass
        finally:
            conn.close()
        if not i:
            sleep(1)
    raise ValueError("Actions job clock unavailable")


class Deadline(BaseException):
    pass


def expire(*_):
    raise Deadline()


def main(role):
    # This process receives the existing job-scoped grant for the read only.
    # No grant or API response body goes into step outputs, plans or child processes.
    signal.signal(signal.SIGALRM,expire)
    signal.alarm(20)
    try:
        record = fetch(role,os.environ.pop("TEST_CLOCK_GRANT",""))
    except Deadline:
        raise SystemExit("Actions job clock deadline exceeded")
    except ValueError as error:
        reason = str(error)
        raise SystemExit(reason if re.fullmatch(r"Actions clock HTTP [0-9]{3}",reason)
                         else "Actions job clock refused") from None
    except Exception:
        raise SystemExit("Actions job clock unavailable") from None
    finally:
        signal.alarm(0)
    with open(os.environ["GITHUB_OUTPUT"],"a") as stream:
        print("record="+json.dumps(record,separators=(",",":"),sort_keys=True),file=stream)
    print(f"Bound {role} job {record['id']} to original start {record['started_at']}")


if __name__ == "__main__":
    if not sys.flags.isolated or not sys.flags.no_site or not __debug__:
        raise SystemExit("isolated no-site interpreter required")
    main(sys.argv[1])

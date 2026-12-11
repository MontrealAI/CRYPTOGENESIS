"""Synthetic GitHub job records for tests that exercise the production roster verifier."""

from qualification import testnet_prerelease as delivery


def qualification_records(*, successor=False):
    runs = {}
    for run_id, name in enumerate(delivery.JOBS, 1):
        url = f"https://github.com/{delivery.REPO}/actions/runs/{run_id}"
        records = []
        for number, job in enumerate(delivery.main_jobs(name, successor=successor), 1):
            job_id = 100 * run_id + number
            conclusion = "skipped" if delivery.main_job_passes(name, job, "skipped", successor=successor) else "success"
            records.append({"id": job_id, "name": job, "url": f"{url}/job/{job_id}", "attempt": 1,
                            "conclusion": conclusion})
        runs[name] = {"id": run_id, "attempt": 1, "url": url, "jobs": records}
    return runs

"""Synthetic GitHub job records for tests that exercise the production roster verifier."""

from qualification import testnet_prerelease as delivery


def qualification_records():
    runs = {}
    for run_id, (name, jobs) in enumerate(delivery.JOBS.items(), 1):
        url = f"https://github.com/{delivery.REPO}/actions/runs/{run_id}"
        records = []
        for number, job in enumerate(jobs, 1):
            job_id = 100 * run_id + number
            conclusion = "skipped" if job in delivery.SKIPPABLE_MAIN_JOBS.get(name, ()) else "success"
            records.append({"id": job_id, "name": job, "url": f"{url}/job/{job_id}", "attempt": 1,
                            "conclusion": conclusion})
        runs[name] = {"id": run_id, "attempt": 1, "url": url, "jobs": records}
    return runs

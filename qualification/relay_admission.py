"""Unsigned, cohort-wide admission against GitHub's observed REST core allowance."""

import json
import math
import time
from urllib.request import build_opener

from cryptogenesis import codec
from qualification import artifact_relay


def request_budget(phases, inventory):
    """Bound nominal primary requests from the coordinator's last ready observation."""
    members = len(phases["register"])
    # Two governance receivers (v0 and the returner), one result receiver. The
    # holdout receives the two retirement phases later, so all members still count.
    receivers = {"governance": 2, "result": 1}
    calls = [(len(senders), receivers.get(phase, members)) for phase, senders in phases.items()]
    # Every other member may still need all ready ZIPs. Every member, including
    # the coordinator, authenticates the remote common marker before signing.
    calls.extend(((members, members - 1), (1, members)))
    projected = inventory + 1 + sum(len(senders) for senders in phases.values())
    pages = min(10, 1 + projected // 100)  # Same paging and exact-name rules as receive().
    lists = sum((1 if senders == 1 else pages) * readers for senders, readers in calls)
    archives = sum(senders * readers for senders, readers in calls)
    reserve = 2 * lists + members  # Two additional polls per receive and one ZIP retry per role.
    return {"archive_requests": archives, "list_requests": lists, "retry_reserve": reserve,
            "projected_pages": pages, "required": archives + lists + reserve}


def _capacity(headers, payload, wall_clock):
    try:
        count = json.loads(payload)["total_count"]
    except (KeyError, TypeError, ValueError):
        raise ValueError("GitHub returned invalid run artifact inventory") from None
    if type(count) is not int or count < 0:
        raise ValueError("GitHub returned invalid run artifact inventory")
    observed = int(wall_clock())
    limit, remaining, reset = (artifact_relay._integer(headers, "X-RateLimit-" + key)
                              for key in ("Limit", "Remaining", "Reset"))
    if (headers.get("X-RateLimit-Resource") != "core" or None in (limit, remaining, reset)
            or not 0 <= remaining <= limit or reset <= observed):
        raise artifact_relay.Pending("missing current GitHub core allowance")
    return {"resource": "core", "inventory": count, "limit": limit, "remaining": remaining, "reset": reset, "observed": observed}


def wait_for_capacity(repo, run, phases, token, timeout, cooldown_file, *, opener=None,
                      clock=time.monotonic, wall_clock=time.time, sleep=time.sleep):
    """Only the existing coordinator calls this, following authenticated provider headers."""
    if not token:
        raise ValueError("cohort admission requires the workflow token used for the artifact relay")
    api = artifact_relay.api_root(repo, run)
    deadline = clock() + timeout
    client = artifact_relay.RelayRequests(opener or build_opener(artifact_relay.NoRedirects()), token,
                                         deadline, clock, wall_clock, cooldown_file)
    while clock() < deadline:
        try:
            # One unfiltered item gives the actual total and rate headers for the same
            # endpoint/resource used by the relay. The signed storage URL is never logged.
            raw, headers = client.get(f"{api}/runs/{run}/artifacts?per_page=1", codec.MAX_BYTES)
            capacity = _capacity(headers, raw, wall_clock)
            budget = request_budget(phases, capacity["inventory"])
            print(f"unsigned cohort relay admission: {capacity}, request budget={budget}", flush=True)
            if capacity["limit"] < budget["required"]:
                raise ValueError("provider window limit is below this cohort's calculated request headroom")
            if capacity["remaining"] >= budget["required"]:
                return capacity
            # Nonzero allowance still cannot sustain this cohort. Other jobs may use it.
            client.pause(max(1, capacity["reset"] + 1 - wall_clock()))
        except artifact_relay.Pending as exc:
            client.retries[str(exc)] += 1
        delay = max(60, math.ceil(client.cooldown()))
        sleep(min(delay, max(0, deadline - clock())))
    raise TimeoutError(f"unsigned cohort relay admission deadline; {client.diagnostics()}")


def marker(session, source, phases, cutoff, capacity):
    return {"coordinator": "v0", "session": session, "source": source, "roles": list(phases["register"]),
            "admission_until": cutoff, "capacity": capacity, "budget": request_budget(phases, capacity["inventory"])}


def verify_marker(value, session, source, phases, cutoff, *, wall_clock=time.time):
    capacity = value.get("capacity") if type(value) is dict else None
    keys = {"inventory", "observed", "reset", "limit", "remaining"}
    if (type(capacity) is not dict or set(capacity) != keys | {"resource"} or capacity["resource"] != "core"
            or any(type(capacity[k]) is not int or capacity[k] < 0 for k in keys) or not capacity["observed"] < capacity["reset"]
            or not 0 <= capacity["remaining"] <= capacity["limit"]):
        raise ValueError("invalid cohort relay admission capacity")
    expected = marker(session, source, phases, cutoff, capacity)
    if codec.canonical(value) != codec.canonical(expected) or capacity["remaining"] < expected["budget"]["required"]:
        raise ValueError("cohort admission marker differs from the expected source, attempt, roles or headroom")
    # A stale observation must never start fresh clocks.
    # The platform controls the hosted VMs' real-time clocks; allow one second for rounding.
    now = wall_clock()
    if now >= cutoff or capacity["observed"] >= cutoff:
        raise TimeoutError("earliest cohort member's unsigned admission budget expired")
    age = now - capacity["observed"]
    if not -1 <= age < artifact_relay.PHASE_TIMEOUT:
        raise ValueError("stale or future cohort admission observation")

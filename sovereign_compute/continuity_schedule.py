"""Exact small-window scheduling for quorum and service continuity handoffs."""

from collections import defaultdict
from functools import lru_cache
from itertools import combinations


def inputs(document):
    if type(document) is not dict or set(document) != {"groups", "windows", "tasks"}:
        raise ValueError("supply groups, observed windows and eligible tasks")
    groups, windows, tasks = (document[name] for name in ("groups", "windows", "tasks"))
    if any(type(table) is not list for table in (groups, windows, tasks)):
        raise ValueError("continuity inputs must be lists")
    if not 1 <= len(tasks) <= 14 or not 1 <= len(windows) <= 24 or not 1 <= len(groups) <= 16:
        raise ValueError("workload exceeds the exact local solver's admitted envelope")
    participants = set()
    for group in groups:
        if type(group) is not dict or set(group) != {"members", "minimum"}:
            raise ValueError("invalid continuity group")
        members = group["members"]
        if (type(members) is not list or len(members) > 64 or not all(type(id) is str and 1 <= len(id) <= 64 for id in members)
                or len(set(members)) != len(members)):
            raise ValueError("use exact unique continuity identities")
        if type(group["minimum"]) is not int or not 0 < group["minimum"] <= len(members):
            raise ValueError("invalid continuity floor")
        participants.update(members)
    for window in windows:
        if type(window) is not list or not set(window) <= participants or len(window) != len(set(window)):
            raise ValueError("invalid observed outages")
    names = []
    for task in tasks:
        if type(task) is not dict or set(task) != {"id", "eligible"} or task["id"] not in participants:
            raise ValueError("task requires an enrolled continuity identity")
        allowed = task["eligible"]
        if (type(allowed) is not list or not allowed or len(set(allowed)) != len(allowed)
                or any(type(index) is not int or not 0 <= index < len(windows) for index in allowed)):
            raise ValueError("task requires exact eligible windows")
        names.append(task["id"])
    if len(set(names)) != len(names):
        raise ValueError("task identities must be distinct")
    return groups, windows, sorted(tasks, key=lambda task: task["id"])


def solve(document):
    """Return the earliest complete safe plan or precise infeasibility."""
    groups, windows, tasks = inputs(document)
    horizon = len(windows)
    # Factor group constraints by window so repeated states reuse exact admissibility.
    masks = defaultdict(list)
    for offset, down in enumerate(windows):
        absent = set(down)
        choices = [(i, task["id"]) for i, task in enumerate(tasks) if offset in task["eligible"] and task["id"] not in absent]
        for size in range(len(choices) + 1):
            for batch in combinations(choices, size):
                offline = absent | {name for _, name in batch}
                if all(sum(member not in offline for member in group["members"]) >= group["minimum"] for group in groups):
                    masks[offset].append((sum(1 << j for j, _ in batch), tuple(name for _, name in batch)))

    @lru_cache(maxsize=None)
    def schedule(window, remaining):
        if not remaining:
            return ()
        if window == horizon:
            return None
        best = None
        for mask, tasks in masks[window]:
            if mask & remaining != mask:
                continue
            tail = schedule(window + 1, remaining ^ mask)
            if tail is None:
                continue
            plan = (tasks,) + tail
            if best is None or (len(plan), plan) < (len(best), best):
                best = plan
        return best

    plan = schedule(0, (1 << len(tasks)) - 1)
    return None if plan is None else [list(batch) for batch in plan]

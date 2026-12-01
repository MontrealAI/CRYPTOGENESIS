"""Authorize an entire finite disclosure slate, including interval differencing."""

from .aggregate import digest, positions


def enroll(anchor, slate):
    count = anchor["count"]
    positions(count, slate)
    roots = list(range(count + 1))

    def root(index):
        while roots[index] != index:
            index = roots[index]
        return index

    for start, end in slate:
        roots[root(start)] = root(end)
    if any(root(i) == root(i + 1) for i in range(count)):
        raise ValueError("approved query slate would reconstruct an individual row by differencing")
    return {"anchor_sha256": digest(anchor), "slate": slate}


def authorize(anchor, policy, queries):
    if type(policy) is not dict or set(policy) != {"anchor_sha256", "slate"}:
        raise ValueError("missing independently approved disclosure slate")
    if policy != enroll(anchor, policy["slate"]):
        raise ValueError("disclosure slate is bound to a different anchor")
    positions(anchor["count"], queries)
    if any(interval not in policy["slate"] for interval in queries):
        raise ValueError("interval is outside the approved disclosure slate")

"""Route reviewed source signals to dependent, certified policy records."""

from .threat_graph import CERTIFIED_HISTORY, affected


def scope(graph, dependencies):
    unknown = set(dependencies) - graph.nodes.keys()
    if unknown:
        raise ValueError("review refers to an unknown graph dependency")
    downstream = affected(graph.nodes, dependencies)
    return {
        "enrollments_for_review": sorted(role for role, policy in graph.enrollments.items()
                                         if downstream.intersection(policy["credentials"])),
        "active_signature_suites_for_review": sorted(algorithm for algorithm in graph.authorized_algorithms
                                                     if f"algorithm:{algorithm}" in downstream),
        "historical_assurance_for_review": CERTIFIED_HISTORY in downstream,
    }

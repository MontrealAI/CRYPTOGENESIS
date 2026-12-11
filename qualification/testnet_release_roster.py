"""Enrolled main-push job identities for the immutable valueless RC."""

JOBS = {
    "assurance-routing": (
        "routing",
    ),
    "assurance-sodium-compatibility": (
        "compatibility",
    ),
    "civilization-genesis": (
        "Reconstruct funded sale, science, accounting and reinvestment",
    ),
    "civilization-population-atlas": ("atlas",),
    "frontier-capture": (
        "certify",
        "replay (ubuntu-24.04)",
        "replay (ubuntu-24.04-arm)",
    ),
    "host-ceremony": (
        "Admit exact cross-host source",
        "Four validators and three witnesses / 4 validators / v0",
        "Four validators and three witnesses / 4 validators / v1",
        "Four validators and three witnesses / 4 validators / v2",
        "Four validators and three witnesses / 4 validators / v3",
        "Four validators and three witnesses / 4 validators / w0",
        "Four validators and three witnesses / 4 validators / w1",
        "Four validators and three witnesses / 4 validators / w2",
        "Seven validators and three witnesses / 7 validators / v0",
        "Seven validators and three witnesses / 7 validators / v1",
        "Seven validators and three witnesses / 7 validators / v2",
        "Seven validators and three witnesses / 7 validators / v3",
        "Seven validators and three witnesses / 7 validators / v4",
        "Seven validators and three witnesses / 7 validators / v5",
        "Seven validators and three witnesses / 7 validators / v6",
        "Seven validators and three witnesses / 7 validators / w0",
        "Seven validators and three witnesses / 7 validators / w1",
        "Seven validators and three witnesses / 7 validators / w2",
    ),
    "native-arm-reserves": (
        "native-arm64 (faest)",
        "native-arm64 (sqisign)",
    ),
    "omega-assets": (
        "certify",
        "replay (ubuntu-24.04)",
        "replay (ubuntu-24.04-arm)",
        "wallet-wheel",
    ),
    "ordinary-job-archive-research": ("certify", "cold-replay"),
    "portable-institutional-pilot": ("qualify",),
    "sponsor-bound-frontier-capture": (
        "certify",
        "replay (ubuntu-24.04)",
        "replay (ubuntu-24.04-arm)",
        "populated",
        "replay-populated",
    ),
    "qualification": (
        "Standard native rounds and recovery (4)",
        "Standard native rounds and recovery (7)",
        "comet / Native ML-DSA-65 ordering and ledger replay (4)",
        "comet / Native ML-DSA-65 ordering and ledger replay (7)",
        "image",
        "pq-research",
        "qualify",
        "tests",
    ),
    "sovereign-compute-research": (
        "produce",
        "replay (ubuntu-24.04)",
        "replay (ubuntu-24.04-arm)",
    ),
    "sovereign-economic-genesis": (
        "certify",
        "replay (ubuntu-24.04)",
        "replay (ubuntu-24.04-arm)",
        "wallet-wheel",
    ),
    "sovereign-explorer": ("validate", "publishing-source", "deploy", "verify-deployment"),
    "sovereign-native-compute": (
        "live",
        "replay (ubuntu-24.04)",
        "replay (ubuntu-24.04-arm)",
    ),
    "sovereign-omega": (
        "certify",
        "replay (ubuntu-24.04)",
        "replay (ubuntu-24.04-arm)",
    ),
    "sovereign-superiority-research": ("research",),
    "stellar-genesis-formal": ("independent-solvers",),
    "stellar-scale": (
        "Native account writer and cold recovery",
        "Valueless successor SS-01", "Valueless successor SS-02", "Valueless successor SS-03",
        "Valueless successor SS-04", "Valueless successor SS-05", "Valueless successor SS-06",
        "Valueless successor SS-07", "register", "attest",
    ),
    "stellar-state-waves": ("compact-and-small-wheel", "optional-full-native-history"),
    "testnet-lifecycle": (
        "evolution",
        "qualify",
        "replay",
    ),
    "universal-programmability": (
        "certify",
        "Populated governed Prague transition and witnessed recovery",
        "replay (ubuntu-24.04)",
        "replay (ubuntu-24.04-arm)",
    ),
    "wallet-macos": (
        "macos-wallet",
    ),
    "wallet-windows": (
        "windows-wallet",
    ),
}

# Both jobs remain enrolled and their actual conclusions remain visible.
# The full history is dispatch-only. Pages deployment can be skipped in legacy
# mode only when the workflow's required verify-deployment job succeeds.
SKIPPABLE_MAIN_JOBS = {
    "sovereign-explorer": {"deploy"},
    "stellar-state-waves": {"optional-full-native-history"},
}


CANDIDATE_READER_JOB = "candidate-reader-source-review"


def main_job_passes(workflow, job, conclusion, *, successor):
    if successor and workflow == "stellar-state-waves" and job == CANDIDATE_READER_JOB:
        # This job is required on the candidate PR. GitHub lists it on main,
        # with a skipped conclusion because there is no pull request context.
        return conclusion == "skipped"
    return conclusion == "success" or conclusion == "skipped" and job in SKIPPABLE_MAIN_JOBS.get(workflow, ())

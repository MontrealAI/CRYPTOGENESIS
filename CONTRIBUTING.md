# Contributing to CRYPTOGENESIS Ω

The objective is verifiable cryptographic resilience. Useful contributions
include stronger protocol arguments, counterexamples, reproducible experiments,
implementation fixes, migration mechanisms, independent reviews, and clearer
English or French documentation. A well-supported failure or a baseline that
wins is valuable evidence.

## Development

Use Python 3.12+ and OpenSSL 3.5+ on Linux or macOS. Work on a branch from the
current `main` and use a new local research directory:

```bash
python -m cryptogenesis doctor
python -m unittest discover -v
python -m cryptogenesis demo --directory runs/contribution
python -m cryptogenesis verify runs/contribution/public/ledger.jsonl
```

The runtime uses the Python standard library and installed OpenSSL executable.
Prefer a small change with a concrete justification over a new dependency or
architectural rewrite. Contributions do not require a paid model API or access
to a particular GPU.

## What a pull request should explain

1. The problem, who is affected, and the security or operational consequence.
2. The change and why a simpler or incumbent alternative is insufficient,
   when relevant.
3. Assumptions preserved or changed, including migration and compatibility.
4. Commands actually run, observed results, and remaining limits.
5. A targeted regression test for a meaningful failure or a reproducible
   experiment for a claimed improvement.

Do not claim tests were run when they were not. Do not present illustrative
measurements, a simulated forgery oracle, or an advisory research decision as
independently established security. If an experiment fails, retain the
observation instead of deleting the case or relaxing its criterion.

## Protocol and cryptographic changes

Read the [protocol](docs/PROTOCOL.md) and [security scope](SECURITY.md). Address
signed-message binding, strict parsing, algorithm/key identity, distinct-family
counting, replay and downgrade resistance, atomic transitions, genesis and
checkpoint trust, quorum and vote durability, and unavailable-key behavior.

Adding a primitive is a separate cryptographic-review task. Changing a parameter
set or rotating a key does not create an independent family. Never add a
fallback that accepts an unverified signature because a library is missing or
verification fails. Keep simulation backends confined to tests and the isolated
laboratory.

For performance or research improvements, declare the workload, capable
baseline, acceptance conditions, and costs before collecting the comparison.
Use the [research journal](docs/RESEARCH.md) to retain proposals and observations.
Published claims should reference complete reproducible artifacts and identify
who independently checked them. The journal itself does not perform that check.

## Files to publish

Publish source, public fixtures, documentation, and reviewed public evidence.
Keep generated run directories, wallets, control credentials, temporary signing
files, and local databases out of commits. Use fresh disposable test keys, and
check the staged diff before pushing.

Update both READMEs when user-facing capabilities or limits change. Keep
commands aligned with `python -m cryptogenesis --help` and relevant subcommand
help. An unimplemented capability belongs in the roadmap, not in verified
behavior.

For sensitive findings, follow [SECURITY.md](SECURITY.md) before opening a public
issue or pull request containing exploit details.

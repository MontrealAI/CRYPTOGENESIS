# Four optional scheduling orders · R3.11 TEST

This separate opt-in instrument neither extends the original two-order grant
nor reopens its history. It uses a fresh disposable origin and the installed
R3.11 wheel. No commissioning, transfers outside this fixture, real services,
autonomous upgrades or future purchase rights follow.

## Comparison fixed before observation

Minimize total weighted tardiness on one machine. Every job is ready at zero.
Service profiles (duration, weight) are (2, 7), (4, 5) and (7, 3). Six jobs
start the queue. Each subsequent purchase adds two jobs, including new due
dates drawn from its certified parent digest. A digest makes the exercise
reproducible. Neither unpredictability nor customer demand is inferred.

Use the same jobs, exact objective, one serial worker and at most 2^n distinct
solution states for each method. Count candidate last-job transitions across
the four orders. Require equal optimal loss, a valid schedule for each
order, and strictly fewer aggregate transitions than each exact control
before recording a reduction. Report states visited, cache hits and pair
checks separately. Any speed claim requires separate end-to-end measurements.
A solver comparison excludes approval, settlement and validation overhead.
No TEST award depends on beating a control.

* Ordinary exact subset DP retains the previous table and uses bit iteration.
* The grouped control reuses states and orders equal-duration, equal-weight
  jobs by deadline, even if their due dates differ.
* Cold dominance uses the candidate rule from scratch for each order.
* The candidate combines dominance and reuse. A prior subset is reused only
  if the exact same labeled jobs remain together in a feasible prefix.
* A forward labeled subset recurrence verifies the optimum independently.
  Two conventional insertion-descent starts provide a dispatch alternative.
  A stress queue gives longer jobs higher weights, removing dominance.
  Record the adverse result even if timing or structural comparisons fail.

If job i is no longer, no less important and due no later than j, put i
first. Exchanging an inverted pair ends the earlier job no later, advances
or preserves the middle jobs, and leaves the pair's final completion time
unchanged. The weighted loss saved on i covers the increase on j. Exact
ties use label order. A linear extension exists because this componentwise
order is acyclic. Successive swaps reduce inversions relative to a fixed
linear extension. The argument does not cover release dates or setup times.

This is established scheduling logic. It tests the value of preserving
results versus changing a search rule. A better kernel cannot establish
recursive intelligence improvement, an economic return or field readiness.

## Independent checks

The second reader audits **only** the pinned, signed history's scheduling
and monetary record. It imports neither planner nor ledger. It reconstructs
back-links, checks the terminal hash, solves each shortest path through
unfinished jobs, and counts edges by scanning legal subsets. Authentication
of signatures, policies, state roots and recorded negative probes remains
the native replay's responsibility. Never accept a trust pin from an
untrusted copy of the record.

For sensitivity, use the separate 32-series deterministic test below.
Its 128 batches use the same profiles and due-date distribution.
Count all wins, ties and losses for each exact method as well as loss gaps
against the insertion heuristic. These synthetic controls receive no TEST.
The controls do not estimate field demand or the value of a dispatcher.

## Run privately

Use a clean Python 3.12 installation, OpenSSL 3.5 and the exact R3.11
wheel from [the original procedure](R311.md). Use absolute paths, a new
site directory and a nonexistent output directory. The wheel SHA-256 is
`10fead5fb067548ef495c5041e7c2b41ce64d572beaade9f56c63d383cdcedb4`.
The native instrument also binds the original Q17 runner, this extension
and both solver modules. No prior history needs to be re-signed or edited.

```sh
umask 077
s="$PWD/research/restoration_trial"
(cd "$s" && python -B -m unittest test_rise_series)
python -B "$s/test_rise_series.py" --sensitivity
printf '%s  %s\n' 10fead5fb067548ef495c5041e7c2b41ce64d572beaade9f56c63d383cdcedb4 "$wheel" | sha256sum -c -
mkdir "$site"
python -I -m zipfile -e "$wheel" "$site"
export PYTHONPATH="$site:$s"
python -BP "$s/q20_series.py" run "$wheel" "$dest"
```

Keep the printed origin and tip separately. To verify a received record,
skip the run step and use independently trusted values.

```sh
python -BP "$s/q20_series.py" replay "$wheel" "$dest" "$origin" "$tip"
python -IB "$s/audit_series.py" "$dest" "$origin" "$tip"
```

## Read the accounts

Blocks 1 through 15 are the existing Q17 setup, including the separate
12 TEST reserve payment. At 16, 18, 20, 22 and 24 each customer, worker
and provider signs one fixed-price agreement with the existing class C
test roles. The customer cancels at 19, before performance. All holds
are released and the first 5 TEST net remains available. The next order
requires fresh consent. No withdrawal creates a debt.

At 17, 21, 23 and 25 the agent and three reviewer fixtures certify one
exact result. Delivery, acceptance and payment are atomic. Each customer
payment is 10 TEST. Each worker package costs 5 TEST. The first covers
one setup, two execution, one recovery and one exit unit. Later work
replaces setup with one additional execution unit. Each package includes
the comparisons, failed attempts, storage and repeat computation. Review,
transaction fees and external purchases are zero in the fixture. There is
no measured cost of real labor, equipment or market acquisition.

Each paid follow-on reserves 5 TEST of already settled provider proceeds.
The same 15 TEST of working capital is included in the 20 TEST total
costs. Each released reservation contributes zero revenue. Four paid
results yield 40 TEST gross and 20 TEST net. The origin starts and ends
with 300 valueless TEST. No additional work is authorized.

Native replay checks every receipt and exercises missing assent, wrong
loss, canceled work, spending held funds, missing review, exhausted
authority and four repeated payments. The negative probes are local
observations outside certified history. All actors and validators share
one operator. This demonstrates a distinct verification method, while
administrative independence and commercial value remain unproved.

The solver timings are local medians in nanoseconds across six rotated
orders, one row per order followed by one stress row. They include schedule
reconstruction. They exclude consensus, repeated verification, end-to-end
replay and settlement. The trial rebuilds caches from certified inputs
during verification. Only one sequential solver pass is counted in the
structural comparison. The full result remains visible if ordinary reuse,
dispatch or cold dominance matches or beats the candidate.

"""Offline checks of narrow, redacted record invariants from #193.

The caller supplies an independently retained digest of the exact review packet.
The packet contains public aliases and commitments only. A consistent declaration
cannot prove a real event, legal right, independent control, consent or custody.
Never changes any ledger, release decision, #351 gate or operational status.
"""
import hashlib
import json
import re
from pathlib import Path
import sys

CHECKS = {}


def rule(section):
    def register(fn):
        if section in CHECKS:
            raise RuntimeError('duplicate rule')
        CHECKS[section] = fn
        return fn
    return register


def require(ok):
    if not ok:
        raise ValueError('inconsistent review record')


def integer(value):
    require(type(value) is int and value >= 0)
    return value


def label(value):
    require(type(value) is str and value and value.strip() == value)
    return value


def pin(value):
    require(re.fullmatch('[0-9a-f]{64}', label(value)) and value != '0'*64)
    return value


def names(values, empty=False):
    require(type(values) is list and (empty or values))
    members = {label(v) for v in values}
    require(len(values) == len(members))
    return members


def fields(value, keys):
    require(type(value) is dict and set(value) == set(keys.split()))


def amounts(records):
    require(type(records) is dict and records)
    return sum(integer(n) for k, n in records.items() if label(k))


def window(start, observed, end):
    require(integer(start) <= integer(observed) < integer(end))


@rule('1.1')
def scope(adopters, affected, permitted, acts):
    require(names(affected) <= names(adopters) and names(acts) <= names(permitted))


@rule('1.2')
def origin(original, history, current):
    require(type(history) is list and history)
    for generation, entry in enumerate(history, 1):
        fields(entry, 'generation holder accession')
        require(integer(entry['generation']) == generation)
        label(entry['holder'])
        pin(entry['accession'])
    require(len({entry['accession'] for entry in history}) == len(history))
    require(history[0]['holder'] == original and history[-1]['holder'] == current)


@rule('1.3')
def commitments(before, after, owners_before, owners_after):
    # Track continuing commitments for this sample. Separately settled items
    # belong in the reconciliation, not in this invariant set.
    require(names(before) <= names(after))
    require(names(owners_before) == names(owners_after))


@rule('2.1')
def hierarchy(levels, requested):
    require(type(levels) is list and levels)
    permitted = names(levels[0])
    for layer in levels[1:]:
        narrower = names(layer)
        require(narrower <= permitted)
        permitted = narrower
    require(names(requested) <= permitted)


@rule('2.2')
def predecessor(previous, reference, covered, act):
    for record in (previous, reference):
        fields(record, 'holder generation state rule')
        label(record['holder'])
        require(integer(record['generation']) > 0)
        pin(record['state'])
        pin(record['rule'])
    require(previous == reference and label(act) in names(covered))


@rule('3.3')
def forward(original, history, remedy, authority, transfers):
    # In this financial example the correction moves existing units only.
    require(type(original) is list and type(history) is list)
    require(original and history[:-1] == original and history[-1] == pin(remedy))
    require(pin(authority) != remedy)
    require(len({pin(h) for h in history}) == len(history))
    require(type(transfers) is dict and transfers and all(
        type(v) is int and v and label(k) for k, v in transfers.items()))
    require(sum(transfers.values()) == 0)


@rule('5.3')
def privacy(necessary, collected, public, protected, start, retained_until, lawful_end, disclosures):
    require(names(collected) <= names(necessary))
    require(not names(public, True) & names(protected))
    require(integer(start) < integer(retained_until) <= integer(lawful_end))
    require(type(disclosures) is list)
    for entry in disclosures:
        fields(entry, 'at purpose authorization')
        window(start, entry['at'], retained_until)
        pin(entry['authorization'])
        label(entry['purpose'])


@rule('5.4')
def separate_rights(requested, token, consents):
    require(type(consents) is dict and names(requested) == set(consents))
    require(all(pin(proof) != pin(token) for proof in consents.values()))


@rule('6.4')
def external(provider, reconciler, observed, confirmed, status):
    require(label(provider) != label(reconciler))
    require(status in ('hold', 'consistent'))
    if pin(observed) != pin(confirmed):
        require(status == 'hold')


@rule('10.1')
def intake(open_route, confidential_route, reporters, public_aliases, suspended, reason):
    require(label(open_route) != label(confidential_route))
    require(not names(reporters) & names(public_aliases, True))
    require(type(suspended) is bool)
    if suspended:
        pin(reason)
    else:
        require(reason is None)


@rule('11.1')
def estates(office, reserve, institution, corporation, personal):
    entries = [names(group) for group in (office, reserve, institution, corporation, personal)]
    require(sum(map(len, entries)) == len(set.union(*entries)))


@rule('11.2')
def proceeds(collected, distributions, entitlements):
    require(amounts(distributions) <= integer(collected))
    require(amounts(entitlements) <= collected)
    require(all(k in entitlements and v <= entitlements[k] for k, v in distributions.items()))


@rule('11.3')
def contributor(preexisting, granted, uses, acceptance, effective, start, termination, terms):
    names(preexisting, True)
    require(names(uses) <= names(granted))
    window(effective, start, termination)
    require(pin(terms) == pin(acceptance))


@rule('14.1')
def resources(available, obligations, recovery_floor):
    require(amounts(obligations) + integer(recovery_floor) <= integer(available))


@rule('14.2')
def stewardship(opening, collected, costs, valuation_change, realized, closing):
    require(type(valuation_change) is int and type(realized) is int)
    require(realized == integer(collected) - amounts(costs))
    require(integer(closing) == integer(opening) + realized + valuation_change)


@rule('14.3')
def succession(original_team, recovery_team, required, available, corrections, observed):
    require(not names(original_team) & names(recovery_team))
    missing = names(required) - names(available, True)
    require(type(corrections) is dict and set(corrections) == missing)
    integer(observed)
    for assignment in corrections.values():
        fields(assignment, 'owner review resources')
        label(assignment['owner'])
        require(integer(assignment['review']) > observed)
        require(integer(assignment['resources']) > 0)


@rule('14.4')
def prudence(chosen, alternatives, mandate, impacts):
    options = names(alternatives)
    require(len(options) > 1 and label(chosen) in options & names(mandate))
    require(type(impacts) is dict and set(impacts) == options)
    for assessment in impacts.values():
        pin(assessment)


@rule('15.1')
def delegation(principal, root, cap, permissions, start, end, revoked_at, actions):
    # Ordered parent links prevent cycles. Every descendant consumes the same
    # original budget. Revocation of the root applies to all descendants.
    label(principal)
    actors = {label(root): names(permissions)}
    require(type(actions) is list and actions)
    limit = integer(end) if revoked_at is None else min(integer(end), integer(revoked_at))
    spent = 0
    prior = integer(start)
    for a in actions:
        fields(a, 'agent parent at charge uses')
        window(prior, a['at'], limit)
        agent = label(a['agent'])
        parent = label(a['parent'])
        require(parent in actors and agent not in actors)
        actors[agent] = names(a['uses'])
        require(actors[agent] <= actors[parent])
        prior = a['at']
        spent += integer(a['charge'])
    require(spent <= integer(cap))


@rule('15.2')
def improvement(producer, reviewer, training, held_out, frozen, evaluated, trials, preserved):
    require(label(producer) != label(reviewer))
    require(not names(training) & names(held_out))
    require(integer(frozen) < integer(evaluated))
    fields(trials, 'regression safety shutdown recovery')
    require({pin(v) for v in trials.values()} <= names(preserved))


@rule('15.4')
def consents(required, decisions):
    require(type(decisions) is list)
    records = set()
    acts = set()
    for d in decisions:
        fields(d, 'action terms displayed receipt decision')
        require(pin(d['displayed']) == pin(d['terms']))
        require(d['decision'] in ('accept','refuse'))
        acts.add(label(d['action']))
        records.add(pin(d['receipt']))
    require(acts == names(required) and len(records) == len(acts) == len(decisions))


@rule('17.2')
def compatibility(before, after, review, permission):
    for view in (before, after):
        fields(view, 'rights governance balances fees verification')
        for commitment in view.values():
            pin(commitment)
    require(before == after)
    require(pin(review) != pin(permission))


@rule('17.5')
def classification(changes, proposed, disputed, disposition):
    grades = ('A', 'B', 'C', 'D', 'E')
    require(type(changes) is list and changes and all(x in grades for x in changes))
    require(proposed in grades and type(disputed) is bool)
    strictest = max(changes, key=grades.index)
    require(grades.index(proposed) >= grades.index(strictest))
    if proposed == 'E':
        require(disposition == 'refuse')
    elif disputed:
        require(disposition == 'hold')
    else:
        require(disposition == 'review')


@rule('19.7')
def continuity(required, available, surviving_archives, failure, result):
    missing = names(required) - names(available, True)
    archives = names(surviving_archives, True)
    pin(failure)
    require(result in ('hold','restored'))
    if missing or not archives:
        require(result == 'hold')


@rule('20.2')
def assessment(producer, reviewer, producer_control, reviewer_control, installed, examined, conflicts):
    require(label(producer) != label(reviewer))
    require(not names(producer_control) & names(reviewer_control))
    require(pin(installed) == pin(examined))
    require(names(conflicts, True) == set())


@rule('20.3')
def publication(measured, claimed, adverse, skipped, disclosed):
    require(names(claimed) <= names(measured))
    require((names(adverse, True) | names(skipped, True)) <= names(disclosed, True))


@rule('20.4')
def exit_record(original, paid, retained, intake_closed, restarted, notified, custody):
    amounts(original)
    for part in (paid, retained):
        require(type(part) is dict and set(part) <= set(original))
        if part:
            amounts(part)
    require(all(paid.get(k,0) + retained.get(k,0) == v for k,v in original.items()))
    require(intake_closed is True and restarted is False)
    require(set(original) <= names(notified))
    pin(custody)


@rule('22.1')
def production(total, rejected, accepted, gross, losses, useful, expenses, cost):
    require(integer(total) == integer(rejected) + integer(accepted))
    require(integer(gross) == integer(losses) + integer(useful))
    require(integer(cost) == amounts(expenses))


@rule('22.2')
def delivery(incident, captured, losses, delivered, fraction_numerator, fraction_denominator):
    # All energy quantities cover the same independently chosen time interval.
    require(0 < integer(incident) and integer(captured) <= incident)
    require(integer(captured) == integer(delivered) + integer(losses))
    require(integer(fraction_denominator) > 0)
    require(integer(fraction_numerator)*incident == captured*fraction_denominator)


@rule('22.3')
def physical(local_powers, actions, retirement_cost, funded, delay, window_seconds, review):
    require(names(actions) <= names(local_powers))
    require(integer(retirement_cost) <= integer(funded))
    require(integer(delay) <= integer(window_seconds))
    fields(review, 'authority safety environment affected')
    for item in review.values():
        pin(item)


@rule('22.4')
def opening_scope(services, qualified, premises, aspirations):
    require(names(services) <= names(qualified))
    require(not names(premises, True) & names(aspirations))


@rule('D6.4')
def restrictions(before, after, covered, start, end, at, holder, resulting_holder):
    require(label(holder) == label(resulting_holder))
    require(integer(start) < integer(end))
    disabled = names(covered)
    retained = names(before)
    if start <= integer(at) < end:
        retained -= disabled
    require(retained == names(after, True))


@rule('D7.1')
def inventory(assets, entries, balances):
    require(type(entries) is dict and type(balances) is dict)
    require(names(assets) == set(entries) == set(balances))
    for asset, data in entries.items():
        fields(data, 'owner custodian rights recovery units')
        label(data['owner'])
        label(data['custodian'])
        pin(data['rights'])
        pin(data['recovery'])
        require(integer(data['units']) == integer(balances[asset]))


@rule('D7.2')
def inheritance(personal_before, personal_after, corporate_before, corporate_after, office):
    require(names(personal_before) == names(personal_after))
    require(names(corporate_before) == names(corporate_after))
    require(label(office) not in set(personal_after) | set(corporate_after))


@rule('D8.1')
def retained_rights(required, stored, accessible, licensed, failures):
    require((names(required) | names(failures)) <= names(stored) & names(accessible) & names(licensed))


@rule('D8.2')
def accounting(periods, handoffs, reports):
    require(type(reports) is dict and set(reports) == names(periods) | names(handoffs, True))
    for record in reports.values():
        fields(record, 'receipts costs net output energy capital seconds rights')
        require(type(record['net']) is int)
        require(record['net'] == integer(record['receipts']) - amounts(record['costs']))
        pin(record['rights'])
        integer(record['output'])
        for metric in ('energy','capital','seconds'):
            require(integer(record[metric]) > 0)


@rule('D8.4')
def judgment(choices, review, office_before, office_after):
    require(label(office_before) == label(office_after))
    require(type(review) is dict and names(choices) == set(review))
    for record in review.values():
        fields(record, 'reason risks reconsider')
        for item in record.values():
            pin(item)


@rule('D10.1')
def preparation(start, stop, observed, permitted, actions, authorized_bytes, actual_bytes):
    window(start, observed, stop)
    require(names(actions) <= names(permitted))
    require(pin(authorized_bytes) == pin(actual_bytes))


@rule('A8')
def sources(required, reviewed, now):
    require(type(required) is dict and required and type(reviewed) is dict)
    require(set(required) == set(reviewed))
    for name, description in reviewed.items():
        label(name)
        fields(description, 'source review issued expires')
        require(pin(description['source']) == pin(required[name]))
        require(pin(description['review']) != description['source'])
        window(description['issued'], now, description['expires'])


def unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs))
    return result


def verify(raw, expected, genesis, build, now):
    """The pin, chain, build and observation time must be independently supplied."""
    require(hashlib.sha256(raw).hexdigest() == pin(expected))
    packet = json.loads(raw.decode('utf-8'), object_pairs_hook=unique)
    fields(packet, 'schema genesis build issued expires records')
    require(packet['schema'] == 'sovereign.test.record-review.v1')
    require(packet['genesis'] == pin(genesis) and packet['build'] == pin(build))
    window(packet['issued'], now, packet['expires'])
    records = packet['records']
    require(type(records) is dict and set(records) == set(CHECKS))
    for section, check in CHECKS.items():
        try:
            require(type(records[section]) is dict)
            check(**records[section])
        except (ValueError, KeyError, TypeError) as error:
            raise ValueError('inconsistent record ' + section) from error
    return dict(consistent_records=sorted(records), scope='declared record consistency only',
                constitutional_acceptance='HOLD', live_qualification='HOLD', authorization='NONE')


if __name__ == '__main__':
    if len(sys.argv) != 6:
        raise SystemExit('usage: constitutional_records.py RECORDS SHA256 GENESIS BUILD UTC_SECONDS')
    try:
        print(json.dumps(verify(Path(sys.argv[1]).read_bytes(), *sys.argv[2:5], int(sys.argv[5]))))
    except (OSError, ValueError, TypeError, RecursionError) as error:
        raise SystemExit('HOLD | inconsistent records or inputs') from error

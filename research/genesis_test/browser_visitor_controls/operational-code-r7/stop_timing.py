"""Plan minute-aligned independent stop triggers. No AWS requests or mutations."""
from dataclasses import dataclass, asdict
import json
import sys

# Scheduler invokes the request within the scheduled minute, not necessarily
# at :00. Separate margin for AWS to process it and for observed stopped state.
SCHEDULER_JITTER = 59
READBACK_RESERVE = 75
GESTURE_AND_CHECKPOINT = 360
MAX_WINDOW = 20 * 60
MAX_CHALLENGE = 4 * 60

def require(test, text):
    if not test:
        raise ValueError(text)

def minute_not_after(epoch):
    return epoch - epoch % 60

@dataclass(frozen=True)
class Timing:
    trial_start: int
    hard_end: int
    edge_guest_stop: int
    validator_guest_stop: int
    aws_stop_edge: int
    aws_stop_validators: int
    aws_close_private_rules: int
    aws_close_challenge: int
    challenge_closed_by: int
    last_admission: int

def plan(start):
    require(type(start) is int and start>1_700_000_000,'require UTC epoch integer')
    end=start+MAX_WINDOW
    aws_edge=minute_not_after(end-SCHEDULER_JITTER-READBACK_RESERVE)
    aws_validators=aws_edge-60
    gw_guest=aws_edge-30
    validators_guest=aws_validators-45
    challenge=minute_not_after(start+MAX_CHALLENGE-SCHEDULER_JITTER)
    last=validators_guest-GESTURE_AND_CHECKPOINT
    require(aws_edge+SCHEDULER_JITTER+READBACK_RESERVE<=end and
            start+120<=challenge and challenge+SCHEDULER_JITTER<last and
            last+GESTURE_AND_CHECKPOINT==validators_guest and
            validators_guest<aws_validators<gw_guest<aws_edge,
            'no room for setup, checkpoint and STOP verification')
    return Timing(start,end,gw_guest,validators_guest,aws_edge,aws_validators,
                  aws_edge,challenge,challenge+SCHEDULER_JITTER,last)

def verify_closeout(window, expected_roles, readings):
    """Review exact authenticated independent stop/ingress readback; no retry."""
    expected=set(expected_roles)
    require(len(expected)==5 and set(readings)==expected,'require all five exact targets')
    for row in readings.values():
        require(set(row)=={'state','seen_at','temporary_rules_removed'} and
                type(row['seen_at']) is int and
                window.aws_stop_edge<=row['seen_at']<=window.hard_end and
                row['state']=='stopped' and row['temporary_rules_removed'] is True,
                'unverified or late stop: keep independent protections active')
    return 'ALL_FIVE_STOPPED_AND_TRIAL_INGRESS_REMOVED'

if __name__=='__main__':
    print(json.dumps(asdict(plan(int(sys.argv[1]))),sort_keys=True))

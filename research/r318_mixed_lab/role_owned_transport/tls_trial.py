"""Actual localhost mutually pinned TLS transport on seven role-only key stores."""
import sys
from pathlib import Path
import remote_trial_v2 as trial
import launch_role_rehearsal as rehearsal
from tls_carrier import TLSChannel
trial.Channel=TLSChannel
rehearsal.RoleTrial=trial.IndependentRoleTrial
rehearsal.main(Path(sys.argv[1]),Path(sys.argv[2]))

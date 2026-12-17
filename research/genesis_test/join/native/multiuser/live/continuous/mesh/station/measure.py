"""Elapsed time and maximum individual process RSS on the Debian test system."""
import json
import resource
import subprocess
import sys
import time

start = time.monotonic()
p = subprocess.run(sys.argv[1:])
print(json.dumps(dict(code=p.returncode, elapsed=round(time.monotonic()-start, 3),
                      max_individual_RSS_KiB=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)), flush=True)
sys.exit(p.returncode)

"""Ordinary SciPy service with observable time and genuine cache counters on each query."""
import json
import resource
import sys
import time
from conventional import intervals, solve

for line in sys.stdin:
    start=time.process_time_ns()
    try:
        result=solve(json.loads(line)); cache=intervals.cache_info()
        msg={'plan':result,'cpu_ns':time.process_time_ns()-start,'peak_rss_bytes':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,'range_index_cache_keys':cache.currsize,'range_index_hits':cache.hits,'range_index_misses':cache.misses}
    except Exception as exc:
        msg={'error':type(exc).__name__+': '+str(exc)}
    print(json.dumps(msg,separators=(',',':')),flush=True)

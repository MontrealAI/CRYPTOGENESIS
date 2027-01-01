"""Local readback of an authorized private copy. Never prints clauses, contents or paths."""
import sys,json
from pathlib import Path
from research.operational_sovereignty.installation.review_binding import audit_review
r,private=audit_review(Path(sys.argv[1]))
fields='archive edition predecessor decision operative members clauses schedules cases inherited evidence_starts changed workflows routes links schedule_links restoration_vectors'.split()
print(json.dumps({k:r[k] for k in fields},indent=2))

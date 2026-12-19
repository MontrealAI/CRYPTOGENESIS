"""Device one only. Record this digest before copying restore.json."""
import json, hashlib, sys
from pathlib import Path
data=json.loads(Path(sys.argv[1]).read_bytes())
print(hashlib.sha256(json.dumps(data['pins'],sort_keys=True,separators=(',',':')).encode()).hexdigest())

import json,hashlib,base64,urllib.request,sys
from pathlib import Path

def fetch(cid):
    if not cid.startswith("bafkrei") or len(cid)!=59:
        raise ValueError("Wrong CID format")
    with urllib.request.urlopen("http://127.0.0.1:"+str(int(sys.argv[1]))+"/ipfs/"+cid+"?format=raw",timeout=8) as r:
        data=r.read(1048577)
    expected="b"+base64.b32encode(bytes.fromhex("01551220")+hashlib.sha256(data).digest()).decode().lower().rstrip("=")
    if expected!=cid:
        raise ValueError("CID mismatch")
    return data

index=json.loads(Path("app.json").read_text())
root=json.loads(fetch(index["root"]))
if root!={"schema":"join-native-app-1","files":index["files"]}:
    raise ValueError("App manifest mismatch")
for name,entry in root["files"].items():
    data=b"".join(fetch(x) for x in entry["chunks"])
    if len(data)!=entry["bytes"] or hashlib.sha256(data).hexdigest()!=entry["sha256"] or data!=Path("web",name).read_bytes():
        raise ValueError("Different bytes for "+name)
print("Verified",len(root["files"]),"files",sum(x["bytes"] for x in root["files"].values()),"bytes")

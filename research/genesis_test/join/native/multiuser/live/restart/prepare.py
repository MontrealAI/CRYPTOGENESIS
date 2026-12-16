from pathlib import Path
from hashlib import sha256
import json
import sys
import shutil

HERE = Path(__file__).resolve().parent


def change(file, old, new):
    data = file.read_text()
    if data.count(old) != 1:
        raise ValueError(old)
    file.write_text(data.replace(old, new))


def build(src, out):
    shutil.copytree(src, out)
    for name in ('seat.py','handoff.js'):
        shutil.copy(HERE/name, out)
    worker = out/'worker.js'
    change(worker, "importScripts('py/pyodide.js'", "importScripts('handoff.js','py/pyodide.js'")
    change(worker, '  return py', "  py.runPython(await(await fetch('seat.py')).text())\n  return py")
    change(worker, "if(failed)throw", "if(failed||drained)throw")
    change(worker, "['seat','enroll_role']", "['seat','enroll_role','resume']")
    change(worker, "    if(data[0]==='unlock'){", """    if(data[0]==='seat'&&data[1]==='seat-a'){
      await transition('enroll')
      await newIdentity()
    }
    if(data[0]==='resume'){
      if(data[1]!=='seat-a')throw Error('Not a restart seat')
      postMessage({result:await resumeSeat(py,data[2],data[3])})
      return
    }
    if(data[0]==='drain'){
      postMessage({result:await stopSeat(py)})
      return
    }
    if(data[0]==='unlock'){""")
    change(out/'lab.js','active=validators.slice(0,4)','active=validators.slice(0,3);validators[3].close()')
    return {str(p.relative_to(out)):sha256(p.read_bytes()).hexdigest()
            for p in sorted(out.rglob('*')) if p.is_file()}


if __name__=='__main__':
    print(json.dumps(build(Path(sys.argv[1]),Path(sys.argv[2])),indent=2))

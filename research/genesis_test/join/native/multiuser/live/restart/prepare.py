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
    for name in ('seat.py','handoff.js','fixture_recovery.py','fixture_recovery.js'):
        shutil.copy(HERE/name, out)
    worker = out/'worker.js'
    change(worker, "importScripts('py/pyodide.js'", "importScripts('handoff.js','py/pyodide.js'")
    change(worker, '  return py', "  py.runPython(await(await fetch('seat.py')).text())\n  return py")
    change(worker, "if(failed)throw", "if(failed||drained)throw")
    change(worker, "['seat','enroll_role']", "['seat','enroll_role','resume']")
    change(worker, "    if(data[0]==='unlock'){", """    if(data[0]==='seat'&&/^seat-[abc]$/.test(data[1])){
      memberId=data[1]
      await transition('enroll')
      await newIdentity()
    }
    if(data[0]==='resume'){
      memberId=data[1]
      if(!/^seat-[abc]$/.test(memberId))throw Error('Not a restart seat')
      postMessage({result:await resumeSeat(py,data[2],data[3])})
      return
    }
    if(data[0]==='drain'){
      postMessage({result:await stopSeat(py)})
      return
    }
    if(data[0]==='unlock'){""")
    fixture=out/'fixture.js'
    change(fixture, "importScripts('py/pyodide.js'", "importScripts('fixture_recovery.js','py/pyodide.js'")
    change(fixture, "  return py", "  py.runPython(await(await fetch('fixture_recovery.py')).text())\n  return py")
    change(fixture, "    if(data[0]==='unlock'){", """    if(data[0]==='fixture_identity'){
      postMessage({result:await witnessIdentity(data[1],data[2])})
      return
    }
    if(data[0]==='fixture_restore'){
      py.globals.set('restore_input',JSON.stringify(data.slice(1)))
      const result=py.runPython('json.dumps(restore_fixtures(*json.loads(restore_input)))')
      postMessage({result:JSON.parse(result)})
      return
    }
    if(data[0]==='unlock'){""")
    change(out/'lab.js','active=validators.slice(0,4)','active=validators.slice(0,3);validators[3].close()')
    return {str(p.relative_to(out)):sha256(p.read_bytes()).hexdigest()
            for p in sorted(out.rglob('*')) if p.is_file()}


if __name__=='__main__':
    print(json.dumps(build(Path(sys.argv[1]),Path(sys.argv[2])),indent=2))

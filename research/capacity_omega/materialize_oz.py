"""Reconstruct original 187-unit OpenZeppelin v4.9.6 compiler artifacts.

Public npm tarballs only. No project with npm scripts, no unpinned dependency
resolution, no extraction of arbitrary archive paths. Execute the exact
verified soljson Emscripten compiler from memory using Node. An offline caller
can supply the same integrity-pinned tarballs. Preserve any mismatch separately.
"""
import argparse,base64,hashlib,io,json,subprocess,tarfile,urllib.request
from pathlib import Path

MANIFEST=Path(__file__).with_name("oz-4.9.6-solc-0.8.24-manifest.json")
NODE=r"""
const fs=require('node:fs'),Module=require('node:module'),crypto=require('node:crypto');
const data=JSON.parse(fs.readFileSync(0,'utf8'));
const instance=new Module('soljson.js',module);
instance.filename='soljson.js';
instance._compile(data.soljson,'soljson.js');
const sol=instance.exports;
const version=sol.cwrap('solidity_version','string',[])();
if(version!==data.version) throw Error('compiler identity differs: '+version);
const compile=sol.cwrap('solidity_compile','string',['string','number','number']);
const output=JSON.parse(compile(data.input,0,0));
if((output.errors||[]).some(e=>e.severity==='error')) {
  throw Error(JSON.stringify(output.errors.filter(e=>e.severity==='error')));
}
process.stdout.write(JSON.stringify(output));
"""
def require(ok,msg):
    if not ok:raise ValueError(msg)

def sha(b):return hashlib.sha256(b).hexdigest()
def stringify(x):return json.dumps(x,separators=(",",":"),ensure_ascii=False).encode("utf-8")

def package(spec,local):
    if local is not None:
        require(local.is_file() and not local.is_symlink(),"package cache must be a regular file")
        raw=local.read_bytes()
    else:
        req=urllib.request.Request(spec["url"],headers={"User-Agent":"Sovereign-qualification-reproduction/1"})
        with urllib.request.urlopen(req,timeout=90) as r:
            raw=r.read()
    require("sha512-"+base64.b64encode(hashlib.sha512(raw).digest()).decode()==spec["integrity"],"npm integrity mismatch")
    require(hashlib.sha1(raw).hexdigest()==spec["sha1"],"npm shasum mismatch")
    return raw

def tarfiles(raw,select):
    files={}
    with tarfile.open(fileobj=io.BytesIO(raw),mode="r:gz") as z:
        for member in z.getmembers():
            if not select(member.name):continue
            require(member.isfile() and member.name not in files,"tar member type/duplicate")
            files[member.name]=z.extractfile(member).read()
    return files

def prepare(manifest,oz,solc):
    files=tarfiles(oz,lambda x:x.endswith(".sol"))
    rows=manifest["source_order"]
    require(len(rows)==187 and len(files)==len(rows),"unexpected Solidity source population")
    sources={}
    for row in rows:
        name=row["path"];base="@openzeppelin/contracts/"
        require(name.startswith(base) and name not in sources,"invalid source path/duplicate")
        raw=files["package/"+name[len(base):]]
        require(len(raw)==row["bytes"] and sha(raw)==row["sha256"],"original source differs: "+name)
        sources[name]={"content":raw.decode("utf-8")}
    inp=stringify({"language":"Solidity","sources":sources,"settings":manifest["settings"]})
    require(len(inp)==manifest["input_bytes"] and sha(inp)==manifest["input_sha256"],"original input formatting/content differs")
    soljson=tarfiles(solc,lambda x:x=="package/soljson.js")["package/soljson.js"]
    pin=manifest["packages"]["solc"]
    require(len(soljson)==pin["soljson_bytes"] and sha(soljson)==pin["soljson_sha256"],"exact compiler binary mismatch")
    return inp,soljson

def compile_original(manifest,inp,soljson,node="node"):
    request=stringify({"soljson":soljson.decode("utf-8"),"input":inp.decode("utf-8"),
                       "version":manifest["packages"]["solc"]["compiler_identity"]})
    out=subprocess.check_output([node,"-e",NODE],input=request)
    return out

def compare(manifest,out):
    compiled=json.loads(out)
    require(not any(x.get("severity")=="error" for x in compiled.get("errors",[])),"compiler error")
    selected={}
    for name,expected in manifest["selected"].items():
        contract=compiled["contracts"][expected["path"]][name]
        init=bytes.fromhex(contract["evm"]["bytecode"]["object"])
        runtime=bytes.fromhex(contract["evm"]["deployedBytecode"]["object"])
        row={"path":expected["path"],"init_sha256":sha(init),"runtime_sha256":sha(runtime),
             "init_bytes":len(init),"runtime_bytes":len(runtime),"abi_sha256":sha(stringify(contract["abi"]))}
        selected[name]=dict(row,exact=row==expected)
    return {"input_sha256":manifest["input_sha256"],"original_output_sha256":manifest["output_sha256"],
            "actual_output_sha256":sha(out),"actual_output_bytes":len(out),
            "raw_exact":sha(out)==manifest["output_sha256"] and len(out)==manifest["output_bytes"],
            "selected":selected,"selected_exact":all(row["exact"] for row in selected.values()),
            "source_units":len(manifest["source_order"]),"scope":"compiler reconstruction only; not native/financial activation"}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path,help="new private directory for compiler artifacts")
    parser.add_argument("--oz-tarball",type=Path);parser.add_argument("--solc-tarball",type=Path)
    parser.add_argument("--node",default="node")
    args=parser.parse_args()
    manifest=json.loads(MANIFEST.read_bytes())
    require(manifest["schema"]=="oz4.9.6-solc0.8.24-qualification-input-v1","unknown manifest")
    require(not args.output.exists() and not args.output.is_symlink(),"use new output directory")
    oz=package(manifest["packages"]["openzeppelin"],args.oz_tarball)
    solc=package(manifest["packages"]["solc"],args.solc_tarball)
    inp,soljson=prepare(manifest,oz,solc)
    out=compile_original(manifest,inp,soljson,args.node)
    report=compare(manifest,out)
    args.output.mkdir(mode=0o700)
    with (args.output/"oz-standard-input.json").open("xb") as f:f.write(inp)
    # A selected-bytecode match alone cannot satisfy an exact-output test.
    target="oz-standard-output.json" if report["raw_exact"] else "oz-standard-output.unmatched.json"
    with (args.output/target).open("xb") as f:f.write(out)
    with (args.output/"reconstruction.json").open("x",encoding="utf-8") as f:json.dump(report,f,indent=2,sort_keys=True);f.write("\n")
    print(json.dumps(report,indent=2,sort_keys=True))
    require(report["raw_exact"] and report["selected_exact"],"full original compiler output differs; retain separate comparison")

if __name__=="__main__":main()

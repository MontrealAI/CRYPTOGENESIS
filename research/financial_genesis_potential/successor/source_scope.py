"""Distinct immutable historical comparator and current source identity, never substituted."""
from pathlib import Path
import hashlib,json,subprocess

HISTORICAL_REVISION = "773b254d5b6702645566a241e036ad6ef5d23d1b"
def git(root,*args):
    return subprocess.check_output(["git","-C",str(root),*args])
def historical_bytes(root, revision, name):
    if revision != HISTORICAL_REVISION:
        raise ValueError("unapproved historical comparator")
    if git(root,"rev-parse",revision+"^{commit}").decode().strip() != HISTORICAL_REVISION:
        raise ValueError("historical comparator identity")
    return git(root,"show",revision+":"+name)
def compare_current(root, names, revision):
    """Bind current tracked worktree bytes separately; historical test is not current execution."""
    root=Path(root)
    head=git(root,"rev-parse","HEAD").decode().strip()
    tree=git(root,"rev-parse","HEAD^{tree}").decode().strip()
    changed=[]
    rows={}
    for name in sorted(set(names)):
        current=git(root,"show",head+":"+name)
        if (root/name).read_bytes()!=current:
            raise ValueError("dirty integrated source: "+name)
        historical=historical_bytes(root,revision,name)
        if historical!=current:
            changed.append(name)
        rows[name]={"historical":hashlib.sha256(historical).hexdigest(),
                    "integrated":hashlib.sha256(current).hexdigest()}
    result={"scope":"source identity only; historical replay is not integrated-runtime qualification",
            "historical_revision":revision,"integrated_commit":head,
            "integrated_tree":tree,"compared_files":len(rows),"changed":changed,
            "files":rows}
    print(json.dumps(result,sort_keys=True),flush=True)
    return result

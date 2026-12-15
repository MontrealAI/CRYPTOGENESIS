"""Fetch only the pinned Pyodide stdlib add-ons. No runtime network installation."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import hashlib, json, shutil, subprocess

source=Path("node_modules/pyodide")
dest=Path("web/py")
dest.mkdir(parents=True,exist_ok=True)
lock=json.loads((source/"pyodide-lock.json").read_text())["packages"]
for name in ("pyodide.js","pyodide.asm.js","pyodide.asm.wasm","python_stdlib.zip","pyodide-lock.json"):
    shutil.copyfile(source/name,dest/name)

def load(name):
    record=lock[name]
    path=dest/record["file_name"]
    if not path.is_file():
        subprocess.run(["curl","-fsSL","--retry","2",
            "https://cdn.jsdelivr.net/pyodide/v0.27.7/full/"+path.name,"-o",str(path)],check=True)
    if hashlib.sha256(path.read_bytes()).hexdigest()!=record["sha256"]:
        raise ValueError("Package digest mismatch for "+name)

with ThreadPoolExecutor(5) as pool:
    list(pool.map(load,("sqlite3","openssl","hashlib","ssl","lzma")))

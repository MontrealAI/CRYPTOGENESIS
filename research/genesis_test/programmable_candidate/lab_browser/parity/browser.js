"use strict";
importScripts("stage/py/pyodide.js","stage/pq.js","integer-meter.js");
(async()=>{
 const py=await loadPyodide({indexURL:"stage/py/"});
 await py.loadPackage(["sqlite3","hashlib","ssl","lzma"]);
 const bytes=async p=>{const r=await fetch(p); if(!r.ok)throw Error(p+" "+r.status);return r.arrayBuffer();};
 const ascii=async p=>new TextDecoder().decode(await bytes(p));
 py.unpackArchive(new Uint8Array(await bytes("stage/core.zip")),"zip");
 py.runPython(await ascii("test_engine.py"));
 py.runPython(await ascii("stage/port.py"));
 py.globals.set("fixture_text",await ascii("parity-history.json"));
 postMessage(JSON.parse(py.runPython(await ascii("compare.py"))));
})().catch(e=>postMessage({error:String(e)}));

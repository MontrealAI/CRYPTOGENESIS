"""Local signer-free replay by browser engine. This is not a device test."""
import functools, http.server, json, os, sys, threading
from pathlib import Path
from playwright.sync_api import sync_playwright
from client import Static
from verify import read
from port import replay

data, sha = read(sys.argv[1])
expected = replay(data)
result = {}
handler = functools.partial(Static, directory="web")
with http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler) as server, sync_playwright() as pw:
    threading.Thread(target=server.serve_forever, daemon=True).start()
    for engine in ["chromium", "firefox", "webkit"]:
        options = {"executable_path": os.getenv("CHROMIUM")} if engine == "chromium" else {}
        browser = getattr(pw, engine).launch(**options)
        try:
            page = browser.new_page()
            page.goto("http://127.0.0.1:%s/" % server.server_port)
            actual = page.evaluate("""async data=>{
              const w=role()
              try{return await w('replay',data)}finally{w.close()}
            }""", data)
            if expected != actual:
                raise ValueError("Disagreement")
            result[engine] = {"version": browser.version, "replay": "pass"}
        except Exception as error:
            print(engine, str(error)[:350], flush=True)
            result[engine] = {"version": browser.version, "replay": "failed"}
        finally:
            browser.close()
        print(engine, result[engine], flush=True)
    server.shutdown()
Path(sys.argv[2]).write_text(json.dumps(dict(input_sha256=sha, engines=result), indent=2)+"\n")
if any(v["replay"] != "pass" for v in result.values()):
    raise SystemExit(1)

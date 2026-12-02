"""Check public guide navigation, paired command examples and documented CLI actions."""
import argparse
import ast
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import unquote, urlsplit


def check(tree):
    paths = [tree/"docs"/(stem+"-"+language+".md")
             for stem in ("START-HERE","BUILD-AND-AGENTS") for language in ("EN","FR")]
    routes = {
        "START-HERE": {"start","quick-start","install","wallet","operate","deploy","assets","money","evolution","security","verify","troubleshooting","release"},
        "BUILD-AND-AGENTS": {"developers","agents"},
    }
    def anchors(content):
        explicit = set(re.findall(r'<a id="([^"]+)"></a>',content))
        headings = re.findall(r"^#{1,6} (.+)$",content,re.M)
        return explicit | {re.sub(r"[^\w\- ]","",h.lower()).replace(" ","-") for h in headings}
    def visible_links(content):
        narrative = re.sub(r"```.*?```","",content,flags=re.S)
        return re.findall(r"!?\[[^\]]*\]\(([^) ]+)\)",narrative)
    samples = {}
    image_count = 0
    link_count = 0
    for path in paths:
        s = path.read_text()
        stem = path.stem.rsplit("-",1)[0]
        if set(re.findall(r'<a id="([^"]+)"></a>',s)) != routes[stem]:
            raise ValueError(f"{path.name}: section anchors differ")
        blocks = re.findall(r"```sh\n(.*?)\n```",s,re.S)
        if stem in samples and samples[stem] != blocks:
            raise ValueError(f"{path.name}: shell commands differ by language")
        samples[stem] = blocks
        for href in visible_links(s):
            u = urlsplit(href)
            if u.scheme in ("http","https"): continue
            link_count += 1
            dest = (path.parent/unquote(u.path)).resolve() if u.path else path
            if not dest.exists() or not dest.is_relative_to(tree.resolve()):
                raise ValueError(f"{path.name}: missing reference {href}")
            if u.fragment and dest.suffix==".md" and unquote(u.fragment) not in anchors(dest.read_text()):
                raise ValueError(f"{path.name}: missing anchor {href}")
            if dest.suffix==".png":
                if dest.read_bytes()[:8] != b"\x89PNG\r\n\x1a\n":
                    raise ValueError(f"{path.name}: invalid screenshot")
                image_count+=1
    contracts=json.loads((tree/"docs/agent-interfaces.v1.json").read_text())
    native=ast.parse((tree/"sovereign_compute/omega_cli.py").read_text())
    known=set()
    for call in ast.walk(native):
        if isinstance(call,ast.Call) and call.args and isinstance(call.args[0],ast.Constant) and call.args[0].value=="action":
            for option in call.keywords:
                if option.arg=="choices":known.update(ast.literal_eval(option.value))
    actions=[r["action"] for r in contracts["interfaces"]]
    if len(set(actions))!=len(actions) or not set(actions)<=known:
        raise ValueError("documented interface is absent or duplicated")
    for name in ("README.md","README.fr.md"):
        s=(tree/name).read_text()
        guide="START-HERE-FR.md" if name=="README.fr.md" else "START-HERE-EN.md"
        if f"(docs/{guide})" not in s:raise ValueError(f"{name}: entry point missing")
    return {"guides":len(paths),"sections_per_language":sum(map(len,routes.values())),"local_link_checks":link_count,
            "identical_shell_examples":sum(map(len,samples.values())),"actual_wallet_screenshots":image_count,
            "native_actions":len(actions),"guide_sha256":{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tree",type=Path,default=Path(__file__).resolve().parents[1])
    print(json.dumps(check(parser.parse_args().tree.resolve()),indent=2))

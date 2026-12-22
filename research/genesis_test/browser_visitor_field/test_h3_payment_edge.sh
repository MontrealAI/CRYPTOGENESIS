#!/usr/bin/env bash
# Disposable loopback browser integration only. Do not use live keys or chain.
set -euo pipefail
umask 077
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
: "${RETURN_GUIDED_DIR:?Directory of exact private return-only browser fixtures}"
: "${BASE_SOURCE_DIR:?Pinned browser staging source}" "${READER_SITE_DIR:?Pinned bilingual reader}"
: "${STOCK:?Authenticated #295 bundle}" "${GRANTS_DIR:?TEST grant module}"
: "${DYNAMIC_MODULE_DIR:?Exact browser module set}" "${ADAPTER_DIR:?Disposable native adapter}"
: "${EXACT_FIXTURE:?Disposable native fixture}" "${EDGE_SOURCE_DIR:?Reviewed base edge source}"
export BASE_SOURCE_DIR READER_SITE_DIR STOCK GRANTS_DIR DYNAMIC_MODULE_DIR ADAPTER_DIR EXACT_FIXTURE EDGE_SOURCE_DIR
T=$(mktemp -d)
trap 'rm -rf -- "$T"' EXIT
cd "$T"
cp "$here/payment_edge_h3.py" .
cp "$RETURN_GUIDED_DIR"/{guided_browser_test.py,guided_integration.py,guided_render.py,entrance.mjs,run_guided_smoke.sh} .
python3 - <<'PY'
from pathlib import Path
p=Path('guided_integration.py');s=p.read_text()
s=s.replace("import gateway as g","import gateway as g\nimport payment_edge_h3 as h3_edge")
s=s.replace("    if not rotated and (mail/'grant-request.json').is_file():\n        g_req=g.parse((mail/'grant-request.json').read_bytes())","""    if not rotated and (mail/'grant-request.json').is_file():
        g_req=g.parse((mail/'grant-request.json').read_bytes())
        txid=journal.grant_fresh(g_req['body'],g_req['proof'],lambda msg: wallet.sign_message(crypto,keys['sponsor'],msg),sponsor='sponsor',amount=100,max_grants=1,ttl_blocks=12)
        assert len(rows)==3 and txid!=g_req['id']
        granted=True
        pinned_floor=dict(stockpins,height=3,tip=fixture.ledger.tip,head=sha256(canonical(rows[-1][0])).hexdigest())
        pub();mark(g_req['id'])
        gp=Path(os.environ['EDGE_SOURCE_DIR'])/'gateway.py'
        return_edge=h3_edge.load_edge(gp)""")
s=s.replace("bsha2=render(Path(os.environ['EDGE_SOURCE_DIR'])/'gateway.py',d/'closed',","bsha2=h3_edge.render(gp,Path(__file__).with_name('guided_render.py'),d/'closed',")
s=s.replace("dict(p,origin=origin2),new_build,ends_at=end,disposable=True,\n            visitor_return={'id':g_req['id'],'account':g_req['body']['payload']['account']})","dict(p,origin=origin2,walletFloor=pinned_floor),new_build,ends_at=end,disposable=True,\n            verified_binding={'visitor_return':{'id':g_req['id'],'account':g_req['body']['payload']['account']},'native_grant_txid':txid})")
s=s.replace("app2=g.App(","app2=return_edge.App(").replace("Class=g.handler(app2)","Class=return_edge.handler(app2)")
start=s.index("    if not granted and");end=s.index("    if not paid and",start)
s=s[:start]+s[end:]
p.write_text(s)
p=Path('guided_browser_test.py');s=p.read_text().replace("    Path('allow-native-grant').touch()","""    closed=page.evaluate(\"\"\"async()=> (await fetch('/operations/grant',{method:'POST',credentials:'same-origin',body:'{}'})).status\"\"\")
    assert closed==404
    assert sent.pop().endswith('/operations/grant')""")
p.write_text(s)
PY
bash "$T/run_guided_smoke.sh"

import json
from client import browser
from pathlib import Path
with browser() as (page,version):
    page.goto(page.url+"operators.html")
    print(version)
    data=page.evaluate('lab()')
    Path('browser.json').write_text(json.dumps(data))

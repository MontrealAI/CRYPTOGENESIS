"""Build a self-contained local experiment. No server required."""
from pathlib import Path
import sys
src=Path(__file__).resolve().parent
js='\n'.join((src/n).read_text() for n in ('ledger.js','peer.js','app.js'))
assert '</script' not in js.lower()
with Path(sys.argv[1]).open('x') as out:
    out.write((src/'index.html').read_text().replace('<!-- INLINE -->','<script>'+js+'</script>'))

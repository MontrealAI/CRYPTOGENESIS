"""Emit a separate, offline-only byte comparator. Authenticate it independently before use."""
import hashlib,base64,re,sys
from pathlib import Path
wallet,dest=map(Path,sys.argv[1:])
html=Path(__file__).with_name('intro-template.html').read_text()
pin=hashlib.sha256(wallet.read_bytes()).hexdigest()
html=re.sub(r"const pin='[0-9a-f]{64}',size=[0-9]+",f"const pin='{pin}',size={wallet.stat().st_size}",html)
html=html.replace('Archived TEST root · no live NODE or wallet','Archived TEST root · lab only').replace('Racine TEST archivée · aucun NODE en direct ni portefeuille','Racine TEST archivée · essai local')
script=html.split('<script>')[1].split('</script>')[0]
digest=base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
html=re.sub("script-src 'sha256-[^']+'","script-src 'sha256-"+digest+"'",html)
dest.write_text(html)
print(wallet.name,pin,dest.name,hashlib.sha256(dest.read_bytes()).hexdigest())

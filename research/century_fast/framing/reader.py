"""Derive the second, bilingual reader with the prior releases intact."""
from pathlib import Path
import base64,hashlib,json,sys,re
from derive import here,source,model,once
def sha(d):return hashlib.sha256(d).hexdigest()
record=json.loads((here/'edition.json').read_text())
b=(source/'Living-Frontier.html').read_bytes()
assert sha(b)==record['parentReaderSHA256']
page=b.decode()
old=page.split('<script>')[1].split('</script>')[0]
def digest(code):return base64.b64encode(hashlib.sha256(code.encode()).digest()).decode()
raw=(source/'long.js').read_text()
p=once(old,raw,model(raw))
p=once(p,"'failure','lab'];","'failure','lab','framed','single'];")
p=once(p,"if(profile==='failure')","if(profile==='framed'||profile==='single')config.frame=profile;\n if(profile==='failure')")
p=once(p,"'slight','overlap','power','lab'].includes(mode)","'slight','overlap','power','lab','framed','single'].includes(mode)")
p=once(p,"'Lab · Set your overlap']","'Lab · Set your overlap','H5 · Five frames, batched','H6 · Five frames, one instruction']")
p=once(p,"'Labo · Part comparable']","'Labo · Part comparable','H5 · Cinq trames, lots','H6 · Cinq trames, une instruction']")
p=once(p,"'2026.12 · 01'","'2026.12 · 02'")
p=once(p,"function impact(){",(here/'panel.js').read_text()+"\nfunction impact(){")
p=once(p,"\n}\nfunction calculate(c,mode,h,s,o){","\n framingPanel();\n}\nfunction calculate(c,mode,h,s,o){")
p=once(p,"const review=Calibration.contract","calibrationHistory.followUp="+json.dumps(record,ensure_ascii=False,separators=(',',':'))+";\nconst review=Calibration.contract")
p=once(p,'Complete block transport remains unproven.','A later five-frame TEST carried a complete proof under separate research rules.')
p=once(p,'La transmission du bloc complet reste à démontrer.','Un TEST ultérieur a transmis la preuve complète en cinq trames selon des règles expérimentales distinctes.')
p=once(p,"'Century-Fast-Verification-v1.zip'));","""'Century-Fast-Verification-v1.zip')+
 card(tr('Measured TEST','Mesure TEST'),tr('One payment across five frames','Un paiement en cinq trames'),tr('Trial with 38 inactive seats. The detached verifier accepted 618 components and refused 618 altered copies. These observations cover a single payment.','Essai avec 38 sièges inactifs. Le vérificateur distinct accepte 618 composantes et refuse les 618 copies modifiées. Ces observations portent sur un seul paiement.'),tr('Inspect the two transfer hypotheses H5 and H6.','Consultez les deux hypothèses de transfert H5 et H6.'),'2026-12-31',calibrationHistory.followUp.source));""")
page=once(page,old,p)
page=once(page,digest(old),digest(p))
page=once(page,'id="scope"></p></div>','id="scope"></p></div>\n'+(here/'panel.html').read_text())
page=once(page,'<a class="download" href="Living-Frontier.html" download>','<a class="download" id="frReport" href="Framing-EN-FR.pdf"></a><a class="download" id="collection" hidden></a><a class="download" href="Frontier-Observatory.html" download>')
page=once(page,'href="SHA256SUMS.txt">SHA-256','href="Collection.sha256">SHA-256')
assert '</script' not in p and page.count('<script>')==1
Path(sys.argv[1]).write_text(page)

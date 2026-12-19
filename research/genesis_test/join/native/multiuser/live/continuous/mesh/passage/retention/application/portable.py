"""Build a pin-specific offline entrance from the cold receiver's verified export.
Usage: python portable.py app.car verified/reader.html fresh-output-dir
"""
import base64
import hashlib
import json
from pathlib import Path
import sys

car_pin = '83831e4a944b2a85952746c538b7b2d0b068af91cb0ecf50e5d2ddae90d7f6dc'
reader_pin = '039386827a2b6073fd91a4ce1d45b6357700f60bdf5b43710c46bcb4545e3ed5'
car, reader, out = map(Path, sys.argv[1:])
archive = car.read_bytes()
sample = reader.read_bytes()
if hashlib.sha256(archive).hexdigest() != car_pin or hashlib.sha256(sample).hexdigest() != reader_pin:
    raise ValueError('Unexpected build')
# Offsets apply only to this exact pinned CAR serialization.
ranges = []
for i in range(0, len(sample), 262144):
    part = sample[i:i+262144]
    start = archive.index(part)
    ranges.append([start, start+len(part)])

page = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; base-uri 'none'; form-action 'none'; frame-src 'self'; style-src 'unsafe-inline'; script-src 'sha256-@hash' 'sha256-o86g87GIHv2DLHx3/Jx56lWCbyLNG38IoflUARVt+7I='">
<title>SOVEREIGN Ω · TEST</title>
<style>
*{box-sizing:border-box}body{color:#eaf4fc;background:#09121b;font:17px/1.6 system-ui;margin:auto;max-width:62rem}
main{padding:clamp(18px,5vw,52px)}header{display:flex;justify-content:space-between;align-items:center}
h1{font-size:clamp(2rem,6vw,3.7rem);line-height:1.1;letter-spacing:-.04em}
p{max-width:57ch;color:#b8ccdb}strong,output{color:#79efd6}
button,label{font:inherit;font-weight:650;display:inline-block;padding:.65em 1em;border:1px solid #79efd6;border-radius:12px;cursor:pointer;background:#79efd6;color:#09121b;margin:5px 0}
header button{background:transparent;color:#79efd6}
input{position:absolute;width:1px;height:1px;opacity:0}label:focus-within,button:focus-visible{outline:3px solid white;outline-offset:3px}
output{display:block;margin-top:1em}code{overflow-wrap:anywhere}iframe{border:none;width:100%;height:94vh}
</style>
<main><header><b>SOVEREIGN Ω ∞</b><button id="language">FR</button></header>
<section id="intro"><strong id="mode"></strong><h1 id="title"></h1><p id="about"></p>
<button id="open" hidden></button>
<label><span id="pick"></span><input id="file" type="file" accept=".car"></label>
<p id="notice"></p><details><summary>app.car · SHA-256</summary><code>@car</code></details></section>
<output role="status" id="status"></output></main>
<iframe hidden sandbox="allow-scripts" title="TEST · 7"></iframe>
<template id="data">@payload</template><script>@script</script></html>
""".replace('button,label{','[hidden]{display:none}button,label{')

script = """
const el=id=>document.getElementById(id), frame=document.querySelector('iframe')
let fr=navigator.language.startsWith('fr'), state=0, attempt=0
const payload=el("data").content.textContent
const t=(a,b)=>fr?b:a
function render(){
 document.documentElement.lang=fr?'fr':'en'
 el('language').textContent=fr?'EN':'FR'
 el('mode').textContent=t('OFFLINE · UNSIGNED TEST','HORS LIGNE · TEST NON SIGNÉ')
 el('title').textContent=t('Explore block 7','Explorer le bloc 7')
 el('about').textContent=t('Check a public sample receipt on this device. No live balance, validator signature check or payments.','Vérifiez un reçu témoin public sur cet appareil. Aucun solde en direct, contrôle des signatures des validateurs ou paiement.')
 el('open').hidden=!payload
 el('open').textContent=t('Open included reader','Ouvrir le lecteur intégré')
 el('pick').textContent=t('Check app.car','Vérifier app.car')
 el('notice').textContent=t('Use only the review archive from #218. Never enter secrets. Authenticate this file separately before use.','Utilisez uniquement l’archive de révision nº 218. Ne saisissez aucun secret. Authentifiez ce fichier séparément avant utilisation.')
 el('status').textContent=['',t('Checking bytes…','Vérification…'),t('Reader matches · Offline TEST','Lecteur conforme · TEST hors ligne'),t('Cannot verify this copy. Reader closed.','Copie non vérifiée. Lecteur fermé.')][state]
}
const hash=async b=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',b)),v=>v.toString(16).padStart(2,'0')).join('')
async function check(file){
 const id=++attempt
 frame.hidden=true
 frame.removeAttribute('srcdoc')
 state=1
 render()
 try{
  let data
  if(file){
   if(file.size!==29642924)throw Error()
   const bytes=await file.arrayBuffer()
   if(await hash(bytes)!=='@car')throw Error()
   data=await new Blob(@ranges.map(([a,b])=>bytes.slice(a,b))).arrayBuffer()
  }else data=Uint8Array.from(atob(payload),c=>c.charCodeAt(0))
  if(await hash(data)!=='@reader')throw Error()
  if(id!==attempt)return
  frame.srcdoc=new TextDecoder('utf-8',{fatal:true}).decode(data)
  frame.hidden=false
  state=2
  frame.scrollIntoView()
 }catch{if(id!==attempt)return;state=3}
 render()
}
el('file').onchange=e=>{const f=e.target.files[0];e.target.value='';if(f)check(f)}
el('open').onclick=()=>check(null)
el('language').onclick=()=>{fr=!fr;render()}
render()
""".replace('@ranges',json.dumps(ranges)).replace('@reader',reader_pin).replace('@car',car_pin)
out.mkdir()
for name, payload in [('Check', ''), ('Entrance', base64.b64encode(sample).decode())]:
    code = script
    pin = base64.b64encode(hashlib.sha256(code.encode()).digest()).decode()
    html = page.replace('@hash',pin).replace('@car',car_pin).replace('@script',code).replace('@payload',payload)
    path = out / (name+'-TEST-UNSIGNED.html')
    path.write_bytes(html.encode())
    print(hashlib.sha256(path.read_bytes()).hexdigest(),path.name,path.stat().st_size)

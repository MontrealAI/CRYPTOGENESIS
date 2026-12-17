import { createServer } from 'node:http'
import { read } from './peer.mjs'

// No POST, files, parameters, account links or control commands on this port.
export async function panel(dir, native, peer, proofPort) {
  const state = { health: 'ok', checked: new Date().toISOString(), proofPort }
  let checking = false
  const timer = setInterval(async () => {
    if (checking || state.health !== 'ok') return
    checking = true
    try {
      for (const id of native.objects) await read(dir, id)
      state.checked = new Date().toISOString()
    } catch { state.health = 'damaged' }
    finally { checking = false }
  }, 30000)
  const server = createServer({ maxHeaderSize: 4096, headersTimeout: 4000, requestTimeout: 5000 }, (req,res) => {
    if (req.method !== 'GET' || req.headers.host !== '127.0.0.1:' + server.address().port ||
        !['/', '/fr', '/health'].includes(req.url)) return res.writeHead(404).end()
    res.setHeader('Cache-Control','no-store')
    res.setHeader('Content-Security-Policy',"default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'")
    const ok = state.health === 'ok'
    if (req.url === '/health') {
      return res.writeHead(ok ? 200 : 503, {'Content-Type':'application/json'}).end(JSON.stringify({
        ...state, mirror: !!peer, height: native.height, root: native.root, signer:false, writes:false
      }))
    }
    const fr = req.url === '/fr'
    const t = (en,frText) => fr ? frText : en
    res.writeHead(200, {'Content-Type':'text/html; charset=utf-8'}).end(`<!doctype html>
<html lang="${t('en','fr')}"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="refresh" content="30"><title>SOVEREIGN Ω NODE ∞ · TEST</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#0a1521;color:#eef4ff;font:17px/1.55 system-ui}
main{margin:auto;padding:clamp(20px,5vw,54px);max-width:860px}header,section{border-bottom:1px solid #334254;padding:1.4rem 0}
header{display:flex;justify-content:space-between;font-weight:700;gap:1rem}a,b{color:#81dfd0}h1{font-size:clamp(32px,6vw,52px);line-height:1.12;margin:.4em 0}
code{overflow-wrap:anywhere;color:#bdd2ee}summary{cursor:pointer;padding:1em 0;font-weight:600}small{color:#bdc9d6}
</style><main><header>SOVEREIGN Ω NODE ∞ <a href="${t('/fr','/')}">${t('FR','EN')}</a></header>
<section><b>TEST · ${t('Historical proofs','Preuves historiques')}</b>
<h1>${ok ? t('Verified through block ','Vérifié jusqu’au bloc ')+native.height : t('Archive damaged','Archive endommagée')}</h1>
${ok ? t('Local copy checked','Copie locale vérifiée')+' · '+state.checked : t('Stop sharing. Restore a verified backup.','Arrêtez le partage. Restaurez une copie vérifiée.')}
<p><code>${native.root}</code></p><small>${t('Last verified archive root. Current network status unknown.','Dernière racine vérifiée. État actuel du réseau inconnu.')}</small></section>
<section><b>${native.objects.length} ${t('public objects','objets publics')}</b> · ${t('Local reader','Lecture locale')} 127.0.0.1:${proofPort}
<p>${peer ? t('Local proof mirror on','Miroir de preuves local actif') : t('Peer sharing off','Partage désactivé')}</p>
${t('Gateway off. No voting, signing, payments or enrollment.','Passerelle inactive. Aucun vote, signature, paiement ou recrutement.')}</section>
<details open><summary>${t('Stop, back up and restore','Arrêt, sauvegarde et restauration')}</summary>
${t('Stop with Ctrl+C in the terminal. Use copy to create a new backup, then copy it to an empty destination and audit the result. Keep the trusted root separately.','Faites Ctrl+C dans le terminal. Créez une sauvegarde avec copy, puis utilisez copy vers une nouvelle destination et vérifiez avec audit. Conservez la racine de confiance séparément.')}
</details><details><summary>${t('Update safely','Mise à jour')}</summary>
${t('Check the new package independently. Run audit on a copy with the same trusted root before switching. Never import signing state.','Vérifiez le nouveau paquet indépendamment. Lancez audit sur une copie avec la même racine avant de changer de version. N’importez jamais les données de signature.')}
</details></main></html>`)
  })
  server.maxConnections = 8
  server.on('close', () => clearInterval(timer))
  await new Promise((ok,fail) => server.once('error',fail).listen(0,'127.0.0.1',ok))
  return server
}

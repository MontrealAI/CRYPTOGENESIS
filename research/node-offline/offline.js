function archived(s,fr) {
  const el=id=>document.getElementById(id)
  const t=(a,b)=>fr?b:a
  const done=s.phase==='done'
  el('label').textContent=t('CLOSED ARCHIVE  /  UNSIGNED TEST','ARCHIVE CLOSE  /  TEST NON SIGNÉ')
  el('replay').textContent=done?t(s.height+' blocks verified',s.height+' blocs vérifiés'):
    t('Verifying '+s.goal+' blocks…','Vérification de '+s.goal+' blocs…')
  el('replay').dataset.on=String(done)
  const fmt=n=>n.toLocaleString(fr?'fr-CA':'en-CA')
  el('line').textContent=done?'Helia 7.2.1  ·  '+fmt(s.objects)+t(' pinned objects  ·  ',' objets épinglés  ·  ')+
      fmt(s.bytes)+t(' bytes',' octets'): t('Native verifier  ·  ','Vérification native  ·  ')+fmt(s.reads)+t(' local reads',' lectures locales')
  el('grant').textContent=done?(s.height===516?t('Block 2  ·  Original 100 TEST grant verified','Bloc 2  ·  Versement initial de 100 TEST vérifié'):
    t('11-block sample  ·  Block 2 receipt verified','Exemple de 11 blocs  ·  Reçu du bloc 2 vérifié')):''
  el('cid').textContent=done?s.receipt:''
  el('notice').textContent=t('Offline replay only. No current balance or network sharing.','Relecture hors ligne. Aucun solde actuel ni partage réseau.')
  el('trustState').textContent=t('Your IPFS store is local. This edition cannot share it.','Le dépôt IPFS reste sur cet appareil. Cette édition ne permet aucun partage.')
  el('offlineScope').textContent=t('Save preferences for a future mirror. They do not alter this replay.','Enregistrez les préférences pour un futur miroir. Cette relecture reste inchangée.')
  el('step3').hidden=true
  el('explain').textContent=t('Sharing is disabled in this offline viewer.','Le partage est désactivé dans cette édition hors ligne.')
  el('introFix').textContent=t('Verify the archive and prepare your Proof Mirror. No wallet, key or hosted service required.','Vérifiez les archives et préparez votre miroir de preuves. Aucun portefeuille, aucune clé ni service hébergé requis.')
}

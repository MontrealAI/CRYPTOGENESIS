function framingPanel(){
 const a=key=>rows.reduce((s,x)=>s+BigInt(x[key]),0n);
 const bytes=a('stored'), scale=bytes>=10n**18n?18:bytes>=10n**15n?15:bytes>=10n**12n?12:bytes>=10n**9n?9:6;
 const units=tr({6:'MB',9:'GB',12:'TB',15:'PB',18:'EB'},{6:'Mo',9:'Go',12:'To',15:'Po',18:'Eo'});
 put('later',tr('31 DEC 2026   /   TEST   ·   ONE PAYMENT','31 DÉC. 2026   /   TEST   ·   UN PAIEMENT'));
 put('followTitle',tr('What if the proof travels in five parts?','Et si la preuve voyageait en cinq parties?'));
 put('followBody',tr('A separate trial restored one payment after a restart. The same 77 signatures were required. One peer and 76 signing journals ran under common control. H5 and H6 ask what would happen if that result could be repeated at scale. F2 retains the original limit.','Un essai distinct a rétabli un paiement après redémarrage. Le seuil de 77 signatures demeure. Un seul pair et 76 journaux de signature relevaient de la même administration. H5 et H6 envisagent une répétition à grande échelle. F2 conserve la limite initiale.'));
 put('costName',tr('History retained · one copy','Historique conservé · une copie'));
 put('storageValue',new Intl.NumberFormat(locale(),{maximumSignificantDigits:4}).format(Number(bytes)/10**scale)+' '+units[scale]);
 put('atSize',tr('Service months at 115 seats','Mois de service à 115 sièges'));
 put('atValue',format(rows.filter(x=>x.verified&&x.n===115).length));
 put('proofCount',tr('Modeled blocks','Blocs simulés'));put('proofValue',a('blocks').toLocaleString(locale()));
 put('costLabel',tr('Security contracts · USD','Contrats de sécurité · $ US'));put('costValue',compact(a('securityUSD')));
 put('followMore',tr('Read the experiment · EN + FR','Lire l’expérience · FR + EN'));
 put('switch5',tr('H5 · Batch','H5 · Grouper'));put('switch6',tr('H6 · One at a time','H6 · À l’unité'));
 put('switch2',tr('F2 · Original limit','F2 · Limite initiale'));
 for(const [k,v] of [['switch5','framed'],['switch6','single'],['switch2','measured']]){
  const b=el(k);b.setAttribute('aria-pressed',String(profile===v));
  b.onclick=()=>{if(busy)return;el('policy').value=v;el('revise').click()};
 }
 if(profile==='framed'||profile==='single'){
  put('verdict',profile==='framed'?tr('Five frames, batched work','Cinq trames, travaux groupés'):tr('One instruction per framed block','Une instruction par bloc en cinq trames'));
  put('why',tr('At 115 seats each block budgets 8,454,916 bytes and 618 signature components plus payload and buyer checks. Repetition, committee changes and deployment without extra fixed costs are hypotheses. Other oversized committees remain blocked.','À 115 sièges, chaque bloc prévoit 8 454 916 octets et 618 composantes de signature, plus les données et les contrôles des acheteurs. La répétition, la rotation du comité et le déploiement sans frais fixes supplémentaires restent hypothétiques. Les autres comités surdimensionnés demeurent bloqués.'));
 }
 const link=el('collection');
 if(location.protocol==='http:'||location.protocol==='https:'){
  link.href='Century-Millennium-1.1.zip';link.hidden=false;
  put('collection',tr('Complete collection · ZIP','Collection complète · ZIP'))
 }
 put('frReport',tr('Five frames · EN + FR','Cinq trames · FR + EN'));
}

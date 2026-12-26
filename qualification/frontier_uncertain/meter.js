// Historical meter audit. A ten-minute sum is at most 10^13 microwatts.
// Longer sums can exceed Number.MAX_SAFE_INTEGER, so accumulate those as BigInt.
'use strict';
const MeterAudit=(()=>{
  const MICRO=1000000, maxBytes=2500000;
  function units(value,places=6){
    const s=String(value).padStart(places+1,'0'), fraction=s.slice(-places).replace(/0+$/,'');
    return s.slice(0,-places)+(fraction?'.'+fraction:'');
  }
  function requireThat(ok,code,line){
    if(!ok)throw Object.assign(Error(code),{line});
  }
  function parse(raw){
    requireThat(raw instanceof Uint8Array&&raw.byteLength<=maxBytes,'size');
    const text=new TextDecoder().decode(raw);
    requireThat(!/[^\x00-\x7F]/.test(text),'format');
    const rows=text.replace(/\r\n/g,'\n').replace(/\n$/,'').split('\n');
    requireThat(rows.shift()==='date,time,watts','format');
    requireThat(rows.length>0&&rows.length<=42*1440&&rows.length%1440===0,'days');
    const date=rows[0].slice(0,10), epoch=Date.parse(date+'T00:00:00Z');
    requireThat(/^\d{4}-\d\d-\d\d$/.test(date)&&!date.startsWith('0000')&&Number.isFinite(epoch)&&
      new Date(epoch).toISOString().slice(0,10)===date&&epoch+(rows.length-1)*60000<=253402300799999,'date');
    let day;
    const pad=x=>String(x).padStart(2,'0');
    return rows.map((row,i)=>{
      if(i%1440===0)day=new Date(epoch+i*60000).toISOString().slice(0,10);
      const stamp=day+','+pad(Math.floor(i/60)%24)+':'+pad(i%60);
      requireThat(row.startsWith(stamp+','),'order',i+2);
      const m=/^([0-9]{1,7})(?:\.([0-9]{1,6}))?$/.exec(row.slice(17));
      requireThat(m,'watts',i+2);
      const w=Number(m[1])*MICRO+Number((m[2]||'').padEnd(6,'0'));
      requireThat(w<=1000000*MICRO,'watts',i+2);
      return {stamp,w};
    });
  }
  function analyze(raw,caps=[2500,2200]){
    requireThat(Array.isArray(caps)&&caps.length>=1&&caps.length<=2&&new Set(caps).size===caps.length&&
      [...caps].every(x=>Number.isInteger(x)&&x>=1&&x<=1000000),'caps');
    const rows=parse(raw), blocks=[], stats={};
    const lines=['date,time,mean_w,max_w'+caps.map(c=>',minutes_over_'+c+'w,excess_'+c+'w_wmin').join('')];
    const mean=()=>({blocks:0,minutes:0,excess_wmin:0n,missed_blocks:0,false_blocks:0,missed_minutes:0,false_minutes:0});
    for(const cap of caps)stats[cap]={full:{blocks:0,minutes:0,excess_wmin:0n},
      mean:mean(),mean_rounded_w:mean(),max_only:{blocks:0,missed_blocks:0,false_blocks:0}};
    let highest=0;
    for(let i=0;i<rows.length;i+=10){
      const values=rows.slice(i,i+10).map(row=>row.w);
      const stamp=rows[i].stamp,sum=values.reduce((a,b)=>a+b,0),peak=Math.max(...values);
      const fields=[stamp,units(sum,7),units(peak)],byCap={};
      highest=Math.max(highest,peak);
      for(const cap of caps){
        const limit=cap*MICRO, s=stats[cap], above=values.filter(v=>v>limit);
        const count=above.length, excess=above.reduce((a,v)=>a+v-limit,0);
        byCap[cap]={count,excess,missed:count>0&&sum<=10*limit};
        fields.push(count,units(excess));
        s.full.blocks+=Number(count>0); s.full.minutes+=count; s.full.excess_wmin+=BigInt(excess);
        s.max_only.blocks+=Number(peak>limit);
        for(const [target,total] of [[s.mean,sum],[s.mean_rounded_w,Math.floor((sum+5*MICRO)/(10*MICRO))*10*MICRO]]){
          const hit=total>10*limit;
          target.blocks+=Number(hit);
          target.minutes+=hit?10:0;
          target.excess_wmin+=BigInt(Math.max(0,total-10*limit));
          target.missed_blocks+=Number(!hit&&count>0);
          target.false_blocks+=Number(hit&&count===0);
          target.missed_minutes+=hit?0:count;
          target.false_minutes+=hit?10-count:0;
        }
      }
      blocks.push({stamp,sum,peak,byCap});
      lines.push(fields.join(','));
    }
    for(const s of Object.values(stats)){
      for(const key of ['full','mean','mean_rounded_w'])s[key].excess_wmin=units(s[key].excess_wmin);
    }
    return {csv:lines.join('\n')+'\n',blocks,stats,highest,caps:[...caps],first:rows[0].stamp,
      last:rows.at(-1).stamp,minutes:rows.length,bytes:raw.byteLength};
  }
  return {analyze,units,maxBytes};
})();
if(typeof module!=='undefined'&&module.exports)module.exports=MeterAudit;

// A separate historical audit. No measurement is transferred to a planner.
if(typeof document!=='undefined') (()=>{
  'use strict';
  const el=id=>document.getElementById(id), $=id=>el('meter'+id);
  const fr=()=>document.documentElement.lang==='fr', tr=(en,french)=>fr()?french:en;
  const fmt=(v,n=0)=>Number(v).toLocaleString(fr()?'fr-CA':'en-CA',{maximumFractionDigits:n});
  const watts=v=>fmt(v,6)+' W';
  const labels={
    Tab:['Meter audit','Audit du compteur'],
    Heading:['What did the average miss?','Que masque la moyenne ?'],
    Subtitle:['Compare one-minute readings with ten-minute summaries. This review uses past measurements only.',
      'Comparez les mesures à la minute et les moyennes sur dix minutes. Cet audit porte sur le passé.'],
    Inputs:['One-minute readings','Relevés à la minute'],
    Open:['Open CSV','Ouvrir un CSV'],Sample:['Example CSV','CSV de l’exemple'],
    Schema:['CSV format','Format CSV'],
    Rules:['UTF-8, up to 2,500,000 bytes. Include every minute of 1–42 consecutive whole days, starting at midnight. Use 0–1,000,000 W with at most six decimal places. No gaps or repeated times.',
      'UTF-8, 2 500 000 octets au plus. Chaque minute de 1 à 42 jours complets consécutifs, dès minuit. De 0 à 1 000 000 W et jusqu’à six décimales avec un point. Aucune lacune ni heure répétée.'],
    Thresholds:['Limits to check','Seuils à vérifier'],
    FirstLabel:['First (W)','Premier (W)'],SecondLabel:['Optional (W)','Facultatif (W)'],
    ThresholdHint:['Choose one or two different whole-watt limits. A reading exactly at the limit is allowed.',
      'Choisissez un ou deux seuils entiers distincts en watts. Une valeur égale au seuil est permise.'],
    Run:['Check readings','Vérifier les relevés'],
    Reset:['Restore example','Réinitialiser'],Export:['Save summary CSV','Exporter le CSV'],Print:['Print / PDF','Imprimer / PDF'],
    Footer:['Offline TEST · No equipment control','TEST hors ligne · Aucune commande d’équipement']
  };
  const errors={
    dirty:['Limits changed. Check readings again.','Seuils modifiés. Vérifiez à nouveau les relevés.'],
    size:['Select a file of 2,500,000 bytes or less.','Choisissez un fichier de 2 500 000 octets ou moins.'],
    caps:['Use one or two distinct whole numbers from 1 to 1,000,000 W.',
      'Utilisez un ou deux entiers distincts de 1 à 1 000 000 W.'],
    date:['Check the starting date and date range.','Vérifiez la date de début et la période.'],
    order:['Expected the next minute in order.','La minute suivante est manquante ou hors séquence.'],
    days:['Include 1–42 complete days with 1,440 readings per day.',
      'Incluez de 1 à 42 jours complets de 1 440 relevés chacun.'],
    watts:['Check the watts and decimal places.','Vérifiez les watts et les décimales.'],
    format:['Check the CSV format and column names.','Vérifiez le format CSV et les en-têtes.'],
    failed:['Replace the file or restore the example.','Remplacez le fichier ou réinitialisez l’exemple.'],
    reading:['Reading local file…','Lecture du fichier local…']
  };
  const example=new TextEncoder().encode(MeterExample);
  let raw=example, active=false, pending=null, result=null, error=null, day=0, index=0;
  const note=s=>'<p class="note">'+s+'</p>';
  const metric=(v,k)=>'<div><b>'+v+'</b><small>'+k+'</small></div>';
  function table(keys,rows){
    return '<table><thead><tr>'+keys.map(k=>'<th scope="col">'+k+'</th>').join('')+
      '</tr></thead><tbody>'+rows.map(r=>'<tr'+(r.missed?' class="mt-missed"':'')+'>'+
      r.cells.map(c=>'<td>'+c+'</td>').join('')+'</tr>').join('')+'</tbody></table>';
  }
  function chart(blocks,cap){
    const max=Math.max(...blocks.map(b=>b.peak/1e6)), scale=Math.max(1,max,Math.min(cap,max*1.5));
    const x=i=>72+5*i, y=w=>178-154*w/scale;
    const title=tr('Ten-minute means and highest one-minute readings, W','Moyennes sur dix minutes et plus hautes mesures à la minute, W');
    let svg='<svg class="mt-thumb" viewBox="0 0 824 208" role="img" aria-label="'+title+'"><title>'+title+'</title>';
    const bar=(i,v,c)=>'<rect x="'+x(i)+'" width="4" y="'+y(v)+'" height="'+(178-y(v))+'" fill="'+c+'"/>';
    blocks.forEach((b,i)=>{
      svg+='<g><title>'+b.stamp.slice(11)+' · '+watts(b.sum/1e7)+' / '+watts(b.peak/1e6)+'</title>'+
        bar(i,b.peak/1e6,b.byCap[cap].missed?'#c85d1a':'#a6bcc8')+bar(i,b.sum/1e7,'#0a7664')+'</g>';
    });
    svg+='<g font-size="12" fill="#405d6b">';
    for(let i=0;i<24;i+=3)svg+='<text x="'+x(i*6)+'" y="198" text-anchor="middle">'+String(i).padStart(2,'0')+':00</text>';
    for(const v of [0,scale])svg+='<text x="64" y="'+(4+y(v))+'" text-anchor="end">'+fmt(v,1)+'</text>';
    if(cap<=scale)svg+='<path d="M72 '+y(cap)+'h720" stroke="#78420f" stroke-width="1.8" stroke-dasharray="6 3"/>';
    return '<div class="scroll">'+svg+'</g></svg></div>';
  }
  function draw(){
    if(!result)return;
    const {first,last,minutes,caps,highest,blocks,stats,csv,bytes}=result;
    const cap=caps[index], s=stats[cap], {full,mean}=s;
    const missed=mean.missed_blocks, dates=blocks.filter((_,i)=>i%144===0).map(b=>b.stamp.slice(0,10));
    const selected=blocks.slice(144*day,144*(day+1)), affected=selected.filter(b=>b.byCap[cap].count);
    const range=first.slice(0,10)+' – '+last.slice(0,10);
    const text=full.blocks?fmt(100*missed/full.blocks,1)+'%':tr('No exceedances','Aucun dépassement');
    const choices=caps.map((c,i)=>'<button id="meterLimit'+i+'" aria-pressed="'+(i===index)+'">'+watts(c)+'</button>').join('');
    let html='<div class="mt-switch"><strong>'+range+' · '+fmt(minutes)+' min</strong><div role="group" aria-label="'+
      tr('Selected limit','Seuil sélectionné')+'">'+choices+'</div></div>'+
      '<div class="hero"><div class="kicker">'+tr('Blocks missed by the ten-minute mean','Blocs manqués par la moyenne sur dix minutes')+' · '+watts(cap)+'</div>'+
      '<div class="flex"><div class="big" id="meterMissed">'+fmt(missed)+' / '+fmt(full.blocks)+'</div><div class="badge mt-alert">'+text+'</div></div>'+
      '<p>'+tr('Among blocks with at least one minute above the limit, this many appeared within the limit when averaged.',
      'Parmi les blocs avec au moins une minute de dépassement, ce nombre de blocs semblaient respecter le seuil en moyenne.')+'</p>'+
      '<div class="metrics">'+metric(fmt(blocks.length),tr('Blocks checked','Blocs vérifiés'))+
      metric(fmt(full.minutes),tr('Minutes above limit','Minutes au-dessus du seuil'))+
      metric(watts(highest/1e6),tr('Highest one-minute mean','Maximum à la minute'))+
      metric(fmt(Number(full.excess_wmin)/60,3)+' Wh',tr('Energy above limit','Énergie excédentaire'))+'</div></div>';
    html+='<section><div class="flex"><h2>'+tr('Explore a day','Explorer une journée')+'</h2>'+
      '<div class="mt-charttools"><label for="meterDay">'+tr('Date','Date')+'</label><select id="meterDay">'+
      dates.map((d,i)=>'<option value="'+i+'"'+(day===i?' selected':'')+'>'+d+'</option>').join('')+
      '</select></div><strong class="mt-print">'+dates[day]+'</strong></div>'+
      '<div class="mt-legend">'+[tr('Mean over 10 min','Moyenne sur 10 min'),tr('One-minute maximum','Maximum à la minute'),
        tr('Missed by mean','Manqué par la moyenne'),watts(cap)].map(s=>'<span>'+s+'</span>').join('')+'</div>'+
      chart(selected,cap)+note(tr('The chart uses watts. A dashed line marks the limit when it falls within the chart. One-minute averages cannot show shorter peaks or establish future capacity.',
        'Le graphique indique les watts. Le seuil est en pointillé lorsqu’il figure dans la plage affichée. Les moyennes à la minute ne mesurent ni les pointes plus brèves ni la capacité future.'))+'</section>';
    html+='<section id="meterMissing"><h2>'+tr('Blocks over the limit','Blocs avec dépassement')+' · '+dates[day]+'</h2>'+
      note(tr('Amber rows show blocks missed by the mean. A block can contain several events.',
        'Les lignes en orange indiquent les blocs manqués par la moyenne. Un bloc peut contenir plusieurs événements.'))+
      (affected.length?'<div id="meterBlockTable" class="mt-table">'+table([tr('Block start','Début du bloc'),tr('Mean (W)','Moy. (W)'),
        tr('Max (W)','Max. (W)'),tr('Min over','Min en excès'),tr('Excess (W·min)','Excès (W·min)'),tr('Missed','Manqué')],
        affected.map(b=>{const v=b.byCap[cap];return {missed:v.missed,cells:[b.stamp.slice(11),fmt(b.sum/1e7,7),
          fmt(b.peak/1e6,6),v.count,fmt(v.excess/1e6,6),v.missed?tr('Yes','Oui'):tr('No','Non')]};}))+'</div>':
        note(tr('No one-minute mean exceeded this limit on the selected date.','Aucune moyenne à la minute ne dépasse ce seuil à la date choisie.')))+'</section>';
    html+='<section><h2>'+tr('Full period','Période entière')+' · '+watts(cap)+'</h2><div class="scroll">'+
      table([tr('Method','Méthode'),tr('Blocks flagged','Blocs signalés'),tr('Minutes flagged','Minutes signalées'),
        tr('Minutes missed','Minutes manquées'),tr('False minutes','Minutes signalées à tort'),tr('Excess (Wh)','Excès (Wh)')],
        [[tr('Minute readings','Relevés à la minute'),full],[tr('Exact mean','Moyenne exacte'),mean],
         [tr('Mean rounded to W','Moyenne arrondie au W'),s.mean_rounded_w],[tr('Maximum alone','Maximum seul'),s.max_only]]
        .map(([k,m])=>({cells:[k,fmt(m.blocks),m.minutes===undefined?'—':fmt(m.minutes),
          m.minutes===undefined?'—':fmt(m.missed_minutes||0),m.minutes===undefined?'—':fmt(m.false_minutes||0),
          m.minutes===undefined?'—':fmt(Number(m.excess_wmin)/60,3)]})))+'</div>'+
      note(tr('The maximum alone identifies every affected block. Use the summary CSV to retain exact counts and excess for the chosen limits. The file covers every day and both limits if supplied.',
        'Le maximum suffit à repérer tous les blocs touchés. Le CSV conserve les durées et excès exacts, pour toutes les dates et les deux seuils si fournis.'))+
      note(tr('Keep the original readings for different limits, event timing or sequence. Exported CSV files reveal usage patterns.',
        'Gardez les relevés originaux pour changer les seuils ou connaître l’ordre et l’heure des événements. Les CSV exportés révèlent les habitudes de consommation.'))+
      note(tr('Input','Entrée')+' · '+fmt(bytes)+tr(' bytes',' octets')+' &nbsp; / &nbsp; '+tr('Summary CSV','Résumé CSV')+' · '+fmt(csv.length)+tr(' bytes',' octets'))+
      '<p id="meterCredit" class="note">'+(raw===example?tr('Example','Exemple')+' · UMass Smart* 2017, Home H meter 2 · Barker et al. · traces.cs.umass.edu/docs/traces/smartstar/ · '+
        tr('Converted from kW to W','Conversion des kW en W')+' · CC BY 4.0 · creativecommons.org/licenses/by/4.0/':tr('Local input','Données locales'))+'</p></section>';
    $('Results').innerHTML=html;
    caps.forEach((c,i)=>{$('Limit'+i).onclick=()=>{index=i;draw();$('Limit'+i).focus({preventScroll:true});};});
    $('Day').onchange=()=>{day=Number($('Day').value);draw();$('Day').focus({preventScroll:true});};
  }
  function update(){
    $('Origin').textContent=raw===example?tr('Example · 7 days from UMass Home H','Exemple · 7 jours de la maison H de l’UMass'):
      raw?tr('Local CSV · ','CSV local · ')+fmt(raw.length)+tr(' bytes',' octets'):tr('No file loaded','Aucun fichier chargé');
    $('Feedback').textContent=error?tr(...errors[error.message])+(error.line?tr(' Line ',' Ligne ')+error.line+'.':''):'';
    $('Open').disabled=!!pending; $('Run').disabled=!raw||!!pending;
    $('Export').disabled=$('Print').disabled=!result;
  }
  function clear(e){
    result=null; error=e; $('Results').replaceChildren(); update();
  }
  function check(){
    if(!raw||pending)return;
    try{
      const limits=[$('First').value.trim(),$('Second').value.trim()];
      if(!limits[1])limits.pop();
      if(limits.some(v=>!/^\d{1,7}$/.test(v)))throw Error('caps');
      result=MeterAudit.analyze(raw,limits.map(Number));
      error=null; day=0; index=0; draw(); update();
    }catch(e){clear(Object.hasOwn(errors,e.message)?e:Error('failed'));}
  }
  function download(name,csv){
    const link=document.createElement('a'), url=URL.createObjectURL(new Blob([csv],{type:'text/csv'}));
    link.download='frontier-'+name+'.csv';link.href=url;link.click();
    setTimeout(()=>URL.revokeObjectURL(url),5000);
  }
  function reset(){
    pending=null;raw=example;$('First').value=2500;$('Second').value=2200;check();
  }
  function mode(on){
    active=on; $('Panel').hidden=!on; $('Tab').setAttribute('aria-pressed',String(on));
    if(on){
      for(const key of ['tracePanel','traceOriginalDesk','advisorPanel'])el(key).hidden=true;
      for(const key of ['traceTab','deskTab','advisorTab'])el(key).setAttribute('aria-pressed','false');
      document.title='FRONTIER Ω · '+tr(...labels.Heading);
    }
  }
  function language(){
    for(const [key,pair] of Object.entries(labels))$(key).textContent=tr(...pair);
    mode(active); update(); if(result)draw();
  }
  $('Open').onclick=()=>{$('Upload').value='';$('Upload').click();};
  $('Upload').onchange=async()=>{
    const file=$('Upload').files[0];
    if(!file)return;
    const ticket={};pending=ticket;raw=null;clear(Error('reading'));
    try{
      if(file.size>MeterAudit.maxBytes)throw Error('size');
      const incoming=new Uint8Array(await file.arrayBuffer());
      if(pending!==ticket)return;
      raw=incoming; pending=null; check();
    }catch(e){
      if(pending===ticket){pending=null; clear(e.message==='size'?e:Error('failed'));}
    }
  };
  for(const k of ['First','Second'])$(k).oninput=()=>clear(Error(pending?'reading':raw?'dirty':'failed'));
  $('Sample').onclick=()=>download('minute-example',example);
  $('Export').onclick=()=>{if(result)download('summary-'+result.first.slice(0,10),result.csv);};
  $('Print').onclick=()=>{if(result)window.print();};
  $('Run').onclick=check;
  $('Reset').onclick=reset;
  $('Tab').onclick=()=>mode(true);
  for(const key of ['traceTab','deskTab','advisorTab'])el(key).addEventListener('click',()=>mode(false));
  for(const key of ['en','fr'])el(key).addEventListener('click',language);
  language();reset();
})();

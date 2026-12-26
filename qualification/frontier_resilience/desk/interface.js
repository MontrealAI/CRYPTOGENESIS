// UI state never leaves the document. Only explicit local exports write files.
(() => {
  'use strict';
  const F=Frontier, $=id=>document.getElementById(id), {clock,minute}=F;
  let fr=false, current=null, data, origin, selection, version=0, error='', interval=0;
  const unresolved=new Set();
  const tr=(en,french)=>fr?french:en;
  const label=(id,en,french)=>{$(id).textContent=tr(en,french);};
  const escape=s=>String(s).replace(/[&<>"']/g,x=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[x]));
  const signed=n=>(n>0?'+':'')+n;
  const format=(n,digits=0)=>n.toLocaleString(fr?'fr-CA':'en-CA',{maximumFractionDigits:digits,minimumFractionDigits:digits});
  const watt=n=>n==null?'—':format(n)+' W';
  const span=j=>j?clock(j.start)+'–'+clock(j.end):'—';
  const jobCols=()=>fr?['Identifiant','Début min.','Échéance','Durée (min)','Watts','Points']:['Job ID','Ready','Deadline','Minutes','Watts','Points'];
  const families={build:['Builds','Compilation'],train:['Training','Entraînement'],index:['Indexing','Indexation'],
    inference:['Inference','Inférence'],render:['Rendering','Rendu'],backup:['Backups','Sauvegardes']};
  const colNames='id,ready,deadline,duration,load_watts,points';
  const configIds=['cap','reserve','proposed','duration','ready','deadline'];
  const number=s=>/^\d+$/.test(s.trim())?Number(s):NaN;
  const cells=(row,tag='td')=>row.map(x=>'<'+tag+'>'+x+'</'+tag+'>').join('');
  const table=(cols,rows,mark=-1)=>'<div class="scroll"><table><thead><tr>'+cells(cols,'th')+'</tr></thead><tbody>'+
    rows.map((r,i)=>'<tr'+(i===mark?' class="active"':'')+'>'+cells(r)+'</tr>').join('')+'</tbody></table></div>';
  function showMessage() {
    const messages={
      dirty:['Inputs changed. Recalculate to see a new decision.','Paramètres modifiés. Relancez le calcul.'],
      size:['The selected file is too large.','Le fichier est trop volumineux.'],
      header:['Expected the header date,time,watts.','En-tête requis : date,time,watts.'],
      rows:['Check the interval and row count. Include every interval of one full day.','Vérifiez le pas et le nombre de lignes. Incluez tous les intervalles d’une journée complète.'],
      order:['Use ordered dates and times, starting at 00:00 with no gaps or duplicates.','Indiquez les heures dans l’ordre à partir de 00:00, sans lacune ni doublon.'],
      time:['Enter HH:MM in 24-hour time.','Entrez les heures au format HH:MM sur 24 heures.'],
      date:['Check the ISO date (YYYY-MM-DD).','Vérifiez la date (AAAA-MM-JJ).'],
      watts:['Use nonnegative whole watts or a blank.','Utilisez des watts entiers positifs ou nuls, ou une case vide.'],
      empty:['At least one reading is required.','Il faut au moins une mesure.'],
      cap:['Capacity must be 1–100,000 W and reserve must be a smaller nonnegative whole number.','La puissance doit être de 1 à 100 000 W et la réserve un entier positif ou nul inférieur à celle-ci.'],
      window:['The proposed stop must fit fully inside the window. Check the duration in whole minutes.','L’arrêt doit tenir dans la plage. Vérifiez la durée en minutes entières.'],
      count:['Enter 1–64 jobs.','Entrez de 1 à 64 tâches.'],
      id:['Use unique IDs, 1–64 ASCII letters, digits, hyphens or underscores.','Choisissez des identifiants distincts de 1 à 64 caractères ASCII, lettres, chiffres, tirets ou traits de soulignement.'],
      job:['Check each row. Duration must fit the time window, load 1–100,000 W and priority 1–100.','Vérifiez chaque ligne. La durée doit tenir dans la plage, la puissance entre 1 et 100 000 W et la priorité entre 1 et 100.'],
      jobs:['Check the job CSV header and six columns. Use HH:MM.','Vérifiez l’en-tête du CSV et les six colonnes. Utilisez HH:MM.'],
      check:['Verification failed. No recommendation issued.','Vérification échouée. Aucune recommandation émise.'],
      digest:['SHA-256 unavailable. Open the downloaded HTML locally in a recent browser.','SHA-256 indisponible. Ouvrez le fichier HTML localement dans un navigateur récent.'],
      schema:['Cannot read this file. Check the format or select another file.','Fichier illisible. Vérifiez le format ou choisissez un autre fichier.'],
      reading:['Reading the local file…','Lecture du fichier local…'],
      retry:['Replace each failed import with a valid file of the same kind, or load a complete example or decision.','Remplacez chaque import échoué par un fichier valide du même type ou chargez un exemple complet ou une décision.']
    };
    $('feedback').textContent=error?tr(...(messages[error]||messages.schema)):'';
  }
  function stale(why='dirty') {
    version++; current=null; error=why; $('result').replaceChildren();
    $('print').disabled=$('export').disabled=true;
    $('meterSave').disabled=$('saveJobs').disabled=unresolved.size>0;
    showMessage();
  }
  function updateSource() {
    const source=origin?Library.sources[origin]:null;
    $('source').textContent=data.date+' · '+(source ? source.interval_minutes+tr(' min averages · modeled jobs',' min en moyenne · tâches simulées') :
      tr('Local profile','Profil local')+' · '+(interval?interval+tr(' min input',' min par mesure'):
        tr('expanded to minutes · check source resolution','profil à la minute · vérifiez la résolution')));
  }
  function language() {
    document.documentElement.lang=fr?'fr':'en';
    $('en').setAttribute('aria-pressed',String(!fr)); $('fr').setAttribute('aria-pressed',String(fr));
    label('privacy','Offline · advisory only','Hors ligne · aide à la décision');
    label('heading','Compute & power planner','Calcul et puissance disponible');
    label('subtitle','Choose when to pause one machine without losing critical work.','Choisissez quand arrêter une machine pour préserver les tâches prioritaires.');
    label('print','Print / PDF','Imprimer / PDF'); label('export','Save decision','Enregistrer'); label('import','Open decision','Ouvrir');
    label('config','Demand & capacity','Demande et puissance'); label('samplesLabel','Load a complete example','Charger un exemple complet');
    $('samples').replaceChildren(new Option(tr('Custom inputs','Données modifiées'),'-1'));
    $('samples').options[0].disabled=true;
    Library.cases.forEach((s,i)=>{
      const site=s.source==='opsd'?'Konstanz':tr('London','Londres');
      $('samples').add(new Option(site+' · '+tr(...families[s.name])+' '+(i<12?'A':'B'),i));
    });
    $('samples').value=String(selection);
    label('meterFile','Import meter CSV','Importer le CSV'); label('meterSave','Save meter CSV','Exporter les mesures');
    label('meterHelp','Interval & file format','Pas et format du fichier');
    label('cadence','Minutes per input row','Minutes par ligne');
    label('meterFormat','One day of background demand excluding these jobs. Use 24-hour times and integer watts. Blank values block work. Interval averages hide shorter peaks. Up to 128 KiB. Exports include all readings expanded to minutes.',
      'Une journée de demande de fond, sans ces tâches. Heures sur 24 h, watts entiers. Une valeur vide bloque le travail. Les moyennes masquent les pointes brèves. Limite de 128 Kio. L’export inclut toutes les mesures reportées à la minute.');
    label('capLabel','Capacity (W)','Puissance (W)'); label('reserveLabel','Reserve (W)','Réserve (W)');
    label('reserveNote','Leave this much room for unexpected demand during jobs.','Marge à conserver pour les imprévus durant les tâches.');
    label('outage','Maintenance','Entretien'); label('proposedLabel','Proposed start','Début proposé');
    label('durationLabel','Minutes','Minutes'); label('readyLabel','Earliest start','Début au plus tôt');
    label('deadlineLabel','Latest finish','Fin au plus tard'); label('windowNote','Use HH:MM. The stop must fit inside this window.','Format HH:MM. L’arrêt doit tenir dans cette plage.');
    label('edit','Edit jobs ('+$('jobBody').rows.length+')','Modifier les tâches ('+$('jobBody').rows.length+')');
    label('run','Calculate schedule','Calculer l’horaire'); label('solve','Calculate','Calculer');
    label('queue','Ordered queue','File ordonnée'); label('close','Close','Fermer');
    label('orderNote','Jobs run in row order, one at a time, without interruption. Any job can be declined. A higher score has priority.',
      'Les tâches s’exécutent dans l’ordre, une à la fois et sans interruption. Toute tâche peut être écartée. Un score plus élevé est prioritaire.');
    $('jobHead').innerHTML='<tr>'+cells([...jobCols(),''],'th')+'</tr>';
    label('add','+ Add job','+ Ajouter'); label('loadJobs','Open jobs CSV','Importer les tâches'); label('saveJobs','Save jobs CSV','Exporter les tâches');
    label('jobHelp','Use distinct IDs, 1–100 points and HH:MM times. Arrows reorder jobs. CSV header required. ','Identifiants distincts, 1 à 100 points et heures HH:MM. Les flèches modifient l’ordre. En-tête CSV requis. ');
    $('jobHelp').append(colNames);
    label('modelHeading','What is optimized?','Que calcule l’outil ?');
    label('modelText','Maximize priority, then choose the closest start to the proposal, then the earliest. Reduce peak demand for the exact retained jobs. Energy and delays are reported separately.',
      'Maximiser les points puis choisir l’heure la plus proche de la proposition, puis la plus tôt. Réduire la pointe pour les tâches retenues. Les délais et l’énergie sont indiqués séparément.');
    label('about','Public data & credits','Données et crédits');
    $('credit').innerHTML=credits();
    label('footer','Historical simulation · No equipment control · No financial value','Simulation historique · Aucune commande d’équipement · Aucune valeur financière');
    updateSource(); rowLabels(); showMessage();
    if (current) draw();
  }
  function credits() {
    return Object.values(Library.sources).map(x=>'<p>'+escape(x.publisher)+' · '+escape(x.date)+' · '+x.interval_minutes+' min · '+
      escape(x.licence)+'<br><code>'+escape(x.source)+'</code></p>').join('')+
      '<p>'+tr('Interval kWh converted to mean W, repeated per minute. German grid import can include upstream gap filling.',
      'Énergie par intervalle convertie en watts moyens répétés à chaque minute. Les données allemandes peuvent inclure des lacunes comblées.')+'</p>';
  }
  function rowLabels() {
    for(const [i,row] of Array.from($('jobBody').rows).entries()) {
      row.querySelectorAll('input').forEach((el,k)=>el.setAttribute('aria-label',jobCols()[k]+' '+(i+1)));
      row.querySelectorAll('button').forEach((el,k)=>{
        el.title=tr(...[['Up','Monter'],['Down','Descendre'],['Remove','Retirer']][k])+' '+(i+1);
        el.setAttribute('aria-label',el.title);
      });
    }
  }
  function addRow(values) {
    const row=$('jobBody').insertRow();
    for (const [i,v] of values.entries()) {
      const input=document.createElement('input');
      input.value=v; input.inputMode=i>=3?'numeric':'text';
      row.insertCell().append(input);
    }
    const buttons=row.insertCell();
    for (const action of ['↑','↓','×']) {
      const b=document.createElement('button'); b.textContent=action;
      b.onclick=()=>{
        if(action==='×') row.remove();
        else if(action==='↑' && row.previousElementSibling) row.previousElementSibling.before(row);
        else if(action==='↓' && row.nextElementSibling) row.nextElementSibling.after(row);
        modify(); language();
      };
      buttons.append(b);
    }
  }
  function readRows() {
    const jobs=[], points=[];
    for(const row of $('jobBody').rows) {
      const [id,a,b,d,w,p]=Array.from(row.querySelectorAll('input'),e=>e.value.trim());
      jobs.push({id,ready:minute(a),deadline:minute(b),duration:number(d),load_watts:number(w)}); points.push(number(p));
    }
    return {jobs,points};
  }
  function fillRows(req) {
    $('jobBody').replaceChildren();
    req.queue.jobs.forEach((j,i)=>addRow([j.id,clock(j.ready),clock(j.deadline),j.duration,j.load_watts,req.points[i]]));
  }
  function adopt(day,req,which,source) {
    data=day; selection=which; origin=source; interval=0; unresolved.clear();
    [req.queue.import_limit_watts,req.reserve_watts,clock(req.proposed_start),req.minutes,clock(req.window.ready),clock(req.window.deadline)]
      .forEach((v,i)=>{$(configIds[i]).value=v;});
    fillRows(req); $('editor').hidden=true; stale(''); language(); run();
  }
  function sample(i) {
    const item=Library.cases[i], s=Library.sources[item.source];
    adopt(F.meter(s.csv,s.interval_minutes),item.request,i,item.source);
  }
  function modify() {
    selection=-1; $('samples').value='-1';
    stale(unresolved.size?'retry':'dirty');
  }
  function getRequest() {
    const {jobs,points}=readRows();
    return {date:data.date,queue:{jobs,import_limit_watts:number($('cap').value)},points,
      reserve_watts:number($('reserve').value),minutes:number($('duration').value),
      proposed_start:minute($('proposed').value),window:{ready:minute($('ready').value),deadline:minute($('deadline').value)}};
  }
  async function run(go=false) {
    stale('');
    const token=version;
    try {
      if (unresolved.size) throw new Error('retry');
      const request=getRequest(), csv=F.csv(data), result=F.decide(csv,request);
      const doc={schema:F.schema,csv,request,result};
      const checksum=globalThis.crypto?.subtle ? await F.sha(doc) : '';
      if(token!==version) return;
      current={...doc,sha256:checksum};
      $('editor').hidden=true; $('print').disabled=false; $('export').disabled=!checksum;
      draw();
      if(!checksum){error='digest';showMessage();}
      if(go) $('result').scrollIntoView({block:'start'});
    } catch(e) { if(token===version){stale(e.message); if(go) $('feedback').scrollIntoView({block:'nearest'});} }
  }
  function save(name,text,type='text/csv') {
    const a=document.createElement('a'), url=URL.createObjectURL(new Blob([text],{type}));
    a.href=url; a.download=name; a.click(); setTimeout(()=>URL.revokeObjectURL(url),30000);
  }
  function choose(kind) {
    const input=$('file'); input.accept=kind==='export'?'.json':'.csv'; input.value='';
    input.onchange=async()=>{
      const file=input.files[0]; if(!file) return;
      unresolved.add(kind); stale('reading'); selection=-1; $('samples').value='-1';
      const token=version, cadence=+$('step').value;
      try {
        if(file.size>(kind==='export'?1048576:131072)) throw new Error('size');
        const text=new TextDecoder('utf-8',{fatal:true}).decode(await file.arrayBuffer());
        if(token!==version) return;
        if(kind==='export') {
          const parsed=JSON.parse(text);
          if(text.trim()!==F.canonical(parsed)) throw new Error('check');
          const {sha256,...doc}=parsed;
          if(!globalThis.crypto?.subtle) throw new Error('digest');
          if(doc.schema!==F.schema || Object.keys(doc).length!==4 || await F.sha(doc)!==sha256) throw new Error('check');
          if(token!==version) return;
          const day=F.meter(doc.csv);
          if(F.csv(day)!==doc.csv || F.canonical(F.decide(doc.csv,doc.request))!==F.canonical(doc.result)) throw new Error('check');
          adopt(day,doc.request,-1,null); return;
        }
        if(kind==='meter') {
          const d=F.meter(text,cadence);
          data=d; interval=cadence; origin=null; updateSource(); $('step').value=1;
        } else {
          const lines=text.replace(/\r\n/g,'\n').replace(/\n$/,'').split('\n');
          if(lines.shift()!==colNames || !lines.length || lines.length>64 || lines.some(s=>s.split(',').length!==6)) throw new Error('jobs');
          $('jobBody').replaceChildren(); lines.forEach(line=>addRow(line.split(',')));
          $('editor').hidden=false; rowLabels(); language();
        }
        unresolved.delete(kind); modify();
      } catch(e) {if(token===version){stale(e.message);$('feedback').scrollIntoView({block:'nearest'});}}
    };
    input.click();
  }
  function chart(req,plan,lookup) {
    const cap=req.queue.import_limit_watts, top=Math.ceil(Math.max(cap,...data.samples)*1.08/100)*100;
    const x=t=>58+t/2, y=w=>184-157*w/top, round=n=>Math.round(n*100)/100;
    const area=(a,b,high,low,color)=>'<rect x="'+x(a)+'" y="'+round(y(high))+'" width="'+((b-a)/2)+
      '" height="'+round(y(low)-y(high))+'" fill="'+color+'"/>';
    const title=tr('Power by minute, local time','Puissance par minute, heure locale');
    let svg='<svg viewBox="0 0 804 217" class="chart" role="img" aria-label="'+title+'"><title>'+title+'</title>';
    const extra=new Uint32Array(1440);
    for(const j of plan.jobs) extra.fill(lookup.get(j.id).load_watts,j.start,j.end);
    for(let i=0;i<1440;) {
      const w=data.samples[i], add=extra[i];
      let k=i+1;
      while(k<1440 && data.samples[k]===w && extra[k]===add) k++;
      if(w===null) svg+=area(i,k,top,0,'#e4e0dc');
      else {
        svg+=area(i,k,w,0,w>cap?'#b96839':'#b8cbd3');
        if(add) svg+=area(i,k,w+add,w,'#0b8169');
      }
      i=k;
    }
    svg+=area(plan.start,plan.end,top,0,'#d29b493d');
    const line=(w,c)=>'<path d="M58 '+round(y(w))+'h720" stroke="'+c+'" stroke-width="1.5" stroke-dasharray="6 3" />';
    svg+=line(cap,'#b54b20');
    if(req.reserve_watts) svg+=line(cap-req.reserve_watts,'#12655a');
    for (const w of [0,cap]) svg+='<text text-anchor="end" x="50" y="'+(round(y(w))+4)+'" font-size="13" fill="#365361">'+w+'</text>';
    for(let i=0;i<=1440;i+=180) svg+='<text x="'+x(i)+'" y="204" font-size="12" text-anchor="middle" fill="#45616e">'+clock(i)+'</text>';
    svg+='<path d="M58 184H778" stroke="#b5c4c9"/></svg>';
    return '<div class="scroll">'+svg+'</div>';
  }
  const block=(title,body)=>'<section><h2>'+title+'</h2>'+body+'</section>';
  const note=s=>'<p class="note">'+s+'</p>';
  function draw() {
    const {request:q,result:r,sha256}=current, cap=q.queue.import_limit_watts, p=r.proposed, b=r.recommended;
    const lookup=new Map(q.queue.jobs.map((j,i)=>[j.id,{...j,points:q.points[i]}]));
    const peak=j=>Math.max(...data.samples.slice(j.start,j.end))+lookup.get(j.id).load_watts;
    const initial=b.initial_jobs.length?cap-Math.max(...b.initial_jobs.map(peak)):null;
    const margin=j=>j.peak_watts===null?null:cap-j.peak_watts;
    const unknown=data.samples.filter(v=>v===null).length, over=data.samples.filter(v=>v>cap).length;
    const energy=j=>format(F.energy(q,j)/60000,3)+' kWh';
    const n=r.scores_by_start_from_ready.length, points=b.score-p.score, t=b.start-p.start;
    const total=q.points.reduce((s,v)=>s+v,0);
    const kpi=(x,title)=>'<div><b>'+x+'</b><small>'+title+'</small></div>';
    const move=!b.jobs.length?tr('No jobs fit at this reserve','Aucune tâche possible avec cette réserve'):
      t===0?tr('Keep the proposed stop','Conserver l’arrêt proposé'):
      tr('Move maintenance '+Math.abs(t)+' min '+(t>0?'later':'earlier'),(t>0?'Retarder':'Avancer')+' l’entretien de '+Math.abs(t)+' min');
    let html='<div class="hero"><div class="kicker">'+move+'</div><div class="flex"><div class="big">'+span(b)+
      '</div><div class="badge">'+signed(points)+tr(' priority points',' points de priorité')+'</div></div>'+
      '<p>'+data.date+' · '+tr('Proposed','Proposition')+' '+span(p)+' · '+format(n)+tr(' starts evaluated',' départs évalués')+'</p>'+
      '<div class="metrics">'+kpi(b.jobs.length+' / '+lookup.size,tr('Jobs retained','Tâches retenues'))+
      kpi(b.score+' / '+total,tr('Priority retained','Points retenus'))+
      kpi(watt(margin(b)),tr('Smallest job margin','Marge min. en activité'))+
      kpi(energy(b),tr('Modeled job energy','Énergie des tâches'))+'</div></div>';
    const legend=[['#b8cbd3',tr('Background','Fond')],['#0b8169',tr('Jobs','Tâches')],['#efd5a8',tr('Stop','Arrêt')],
      ['#b54b20',tr('Capacity','Limite')],['#12655a',tr('After reserve','Après réserve')]];
    html+='<section><div class="flex"><h2>'+tr('Demand · W','Puissance · W')+'</h2><div class="legend">'+
      legend.map(([color,name])=>'<span style="--key:'+color+'">'+name+'</span>').join('')+'</div></div>'+chart(q,b,lookup)+
      note(tr('Capacity ','Puissance ')+watt(cap)+'   /   '+tr('Reserve ','Réserve ')+watt(q.reserve_watts)+'   /   '+
           tr('Usable during work ','Disponible pendant les tâches ')+watt(cap-q.reserve_watts))+
      (over||unknown?'<div class="warning">'+tr('Background above capacity for '+over+' min. Unknown for '+unknown+' min (gray). Only added jobs are constrained.',
        'Dépassement dû au fond pendant '+over+' min. Mesures inconnues pendant '+unknown+' min (gris). La contrainte ne vise que les tâches ajoutées.')+'</div>':'')+
      note(tr('Historical simulation. Interval averages can hide spikes. Exclude these jobs from the background.','Simulation historique. Les moyennes masquent parfois des pointes. Excluez ces tâches du profil de fond.'))+'</section>';
    const summaries=[tr('No stop','Sans arrêt'),tr('Proposed','Proposition'),tr('Recommended','Recommandation')];
    const plans=[r.without_maintenance,p,b], change=F.energy(q,b)-F.energy(q,p);
    html+=block(tr('Work and energy','Travail et énergie'),
      table([tr('Choice','Choix'),tr('Stop','Arrêt'),tr('Jobs','Tâches'),'Points',tr('Margin','Marge'),tr('Energy','Énergie')],
        plans.map((j,i)=>[summaries[i],i?span(j):'—',j.jobs.length,j.score,watt(margin(j)),energy(j)]),2)+
      note(tr('Change in job energy versus the proposal','Écart d’énergie des tâches par rapport à la proposition')+'  '+
        (change>0?'+':'')+format(change/60000,3)+' kWh. '+tr('Constant job loads only. No cooling or idle energy.','Puissance constante par tâche. Refroidissement et veille exclus.')));
    const fetch=(plan,id)=>plan.find(j=>j.id===id);
    let maxDelay=0;
    const rows=Array.from(lookup.values(),j=>{
      const after=fetch(b.jobs,j.id), before=fetch(p.jobs,j.id), first=fetch(b.initial_jobs,j.id);
      const delay=after?after.start-first.start:0;
      maxDelay=Math.max(maxDelay,delay);
      const missed='<span class="muted">'+tr('Declined','Écartée')+'</span>';
      return [escape(j.id),j.points,clock(j.deadline),before?span(before):missed,after?
        '<span class="changed">'+span(after)+'</span>':missed,
        after?watt(cap-peak(after)):'—',delay?'<span class="delay">'+signed(delay)+'</span>':'—'];
    });
    html+='<section id="schedule"><div class="flex"><h2>'+tr('Job schedule','Horaire des tâches')+'</h2><button id="scheduleSave">'+
      tr('Schedule CSV','Horaire CSV')+'</button></div>'+
      note(tr('Minimum margin before and after retiming the same jobs','Marge minimale avant et après le décalage des mêmes tâches')+
        ' · '+watt(initial)+' → '+watt(margin(b))+' · '+tr('Largest delay from retiming','Retard maximal dû au décalage')+' '+maxDelay+' min.')+
      table(fr?['Tâche','Points','Échéance','Proposition','Choix','Marge','Décalage¹']:['Job','Points','Due','Proposed','Chosen','Margin','Shift¹'],rows)+
      note(tr('¹ Minutes moved to improve headroom at the chosen stop. All admitted jobs finish by their deadlines. A dash means no shift or no job.',
        '¹ Minutes de décalage pour améliorer la marge à l’arrêt choisi. Les tâches retenues respectent les échéances. Un tiret signifie aucun décalage ou tâche écartée.'))+'</section>';
    html+=block(tr('What if demand rises?','Si la demande augmente'),
      note(tr('Each row replans the jobs with an extra allowance for background demand. Compare the chosen stop with a new optimum. These are scenarios, not probabilities.',
        'Chaque ligne recalcule les tâches avec une réserve différente. Comparez l’arrêt retenu et le nouvel optimum. Ces scénarios n’indiquent pas de probabilités.'))+
      table(fr?['Réserve','Points à '+clock(b.start),'Meilleur début','Points max.']:['Reserve','Points at '+clock(b.start),'Best start','Best points'],
        r.sensitivity.map(x=>[watt(x.reserve_watts),x.score_at_selected_start,clock(x.start),x.score]),
        r.sensitivity.findIndex(x=>x.reserve_watts===q.reserve_watts))+
      note(tr('The stress case adds 10% of capacity to the reserve, rounded up and capped at capacity minus 1 W. Identical cases appear once.',
        'Le scénario de stress ajoute 10 % de la puissance à la réserve, arrondis au watt supérieur, sans dépasser la limite moins 1 W. Les doublons sont omis.')));
    const ranges=[];
    for(let i=0;i<n;){
      let k=i+1;
      while(k<n && r.scores_by_start_from_ready[k]===r.scores_by_start_from_ready[i]) k++;
      ranges.push([clock(i+q.window.ready),clock(k-1+q.window.ready),r.scores_by_start_from_ready[i]]);
      i=k;
    }
    html+=block(tr('Decision record','Dossier de décision'),
      note($('source').textContent+' · '+tr('Allowed interval','Plage permise')+' '+span({start:q.window.ready,end:q.window.deadline})+
        ' · '+q.minutes+' min. '+tr('Single ordered machine. Ties favor the closest stop, then the earliest.','Une machine, ordre fixe. En cas d’égalité, arrêt le plus proche, puis le plus tôt.'))+
      '<details><summary>'+tr('All permitted start times','Toutes les heures de début permises')+'</summary>'+
      table(fr?['Première minute','Dernière minute','Points']:['First minute','Last minute','Points'],ranges)+'</details>'+
      note(tr('Save decision includes the meter readings and job names. Keep this JSON private. Open it to recompute the plan and check its checksum.','Le fichier de décision contient les mesures et les noms des tâches. Gardez ce JSON privé. Ouvrez-le pour recalculer le plan et vérifier son empreinte.'))+
      '<p class="audit"><strong>SHA-256</strong> '+escape(sha256||'—')+'</p>'+
      (origin?'<p class="fine">'+escape(Library.sources[origin].publisher)+' · '+escape(Library.sources[origin].licence)+'</p>':'')+
      '<details><summary>'+tr('Sources and limits','Sources et limites')+'</summary>'+credits()+'</details>');
    $('result').innerHTML=html;
    $('scheduleSave').onclick=()=>{
      const rows=['id,points,deadline,start,end,margin_watts'];
      for (const j of lookup.values()) {
        const run=fetch(b.jobs,j.id);
        rows.push([j.id,j.points,clock(j.deadline),run?clock(run.start):'',run?clock(run.end):'',run?cap-peak(run):''].join(','));
      }
      save('frontier-schedule.csv',rows.join('\n')+'\n');
    };
  }
  $('fr').onclick=()=>{fr=true;language();}; $('en').onclick=()=>{fr=false;language();};
  $('samples').onchange=()=>sample(+$('samples').value);
  for (const id of configIds) $(id).oninput=modify;
  $('jobBody').oninput=modify;
  $('run').onclick=$('solve').onclick=()=>run(true);
  $('edit').onclick=()=>{$('editor').hidden=false; $('editor').scrollIntoView({block:'nearest'});};
  $('close').onclick=()=>{$('editor').hidden=true;};
  $('add').onclick=()=>{
    if($('jobBody').rows.length>=64) {stale('count');return;}
    let i=1;
    const ids=Array.from($('jobBody').rows,r=>r.querySelector('input').value);
    while(ids.includes('job-'+i)) i++;
    addRow(['job-'+i,'09:00','17:00',60,400,10]);modify();language();
  };
  $('export').onclick=()=>{if(current?.sha256)save('frontier-'+data.date+'.json',F.canonical(current)+'\n','application/json');};
  $('import').onclick=()=>choose('export');
  $('print').onclick=()=>{if(current)window.print();};
  $('meterFile').onclick=()=>choose('meter');
  $('meterSave').onclick=()=>save('frontier-meter.csv',F.csv(data));
  $('loadJobs').onclick=()=>choose('jobs');
  $('saveJobs').onclick=()=>{
    try {
      const q=getRequest();
      F.decide(F.csv(data),q);
      save('frontier-jobs.csv',colNames+'\n'+q.queue.jobs.map((j,i)=>
        [j.id,clock(j.ready),clock(j.deadline),j.duration,j.load_watts,q.points[i]].join(',')).join('\n')+'\n');
    } catch(e) {stale(e.message);}
  };
  sample(6);
})();

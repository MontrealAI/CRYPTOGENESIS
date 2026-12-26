// Interface only. All inputs and schedules are validated by the local planning policy.
(() => {
  'use strict';
  const F=Frontier, P=TracePolicy, $=id=>document.getElementById(id);
  const panel=$('tracePanel'), desk=document.querySelector('main.wrap:not(#tracePanel)');
  const originalTitle=document.title, schema='frontier.trace.decision.v1';
  const fields={date:'Date',proposed:'Proposed',cap:'Cap',tariff:'Tariff',kW:'KW',value:'Value',penalty:'Penalty'};
  const sources={jobs:['Jobs','Tâches'],history:['History','Historique'],meter:['Meter','Compteur']};
  const field=k=>$('trace'+fields[k]), fileId=k=>'trace'+k[0].toUpperCase()+k.slice(1);
  const fr=()=>document.documentElement.lang==='fr';
  const tr=(en,french)=>fr()?french:en;
  const fmt=(n,places=0)=>n.toLocaleString(fr()?'fr-CA':'en-CA',
    {minimumFractionDigits:places,maximumFractionDigits:places});
  const watts=n=>n===null?'—':fmt(n)+' W';
  const span=(a,b)=>F.clock(a)+'–'+F.clock(b);
  const note=s=>'<p class="note">'+s+'</p>';
  const pending=new Set(), failed=new Set(), files={};
  let revision=0, example=0, current=null, message='', local=false, selected='frontier';
  const labels={
    Tab:['Forecast from history','Prévisions sur historique'],
    Heading:['Plan the next shift','Planifier le prochain quart'],
    Subtitle:['Test one-hour maintenance stops against projected demand.',
      'Comparez des arrêts d’entretien d’une heure selon la demande prévue.'],
    Settings:['Shift settings','Paramètres du quart'],
    DateLabel:['Shift date · YYYY-MM-DD','Date du quart · AAAA-MM-JJ'],
    ProposedLabel:['Proposed stop','Arrêt proposé'],
    CapLabel:['Capacity (W)','Puissance (W)'],
    Window:['08:00–16:00 · One job at a time. Maintenance can start from 10:00 to 14:00. Modeled reserve of 150 W during jobs.',
      '08:00–16:00 · Une tâche à la fois. Début de l’entretien entre 10:00 et 14:00. Réserve simulée de 150 W en activité.'],
    Costs:['Scenario · CAD cents','Scénario · cents CA'],
    ValueLabel:['Per success','Par réussite'],PenaltyLabel:['Per miss','Par échec'],
    TariffLabel:['Per kWh','Par kWh'],KWLabel:['Per extra kW','Par kW ajouté'],
    CostHelp:['Use whole cents. Only added energy and peak demand count. These are assumptions.',
      'En cents entiers. Seuls les ajouts d’énergie et de puissance de pointe comptent. Ces prix sont fictifs.'],
    Data:['Local CSV files','Fichiers CSV locaux'],Format:['Formats and units','Formats et unités'],
    Run:['Plan shift','Planifier'],Reset:['Restore example','Réinitialiser'],
    Save:['Save decision','Enregistrer'],Print:['Print / PDF','Imprimer / PDF'],
    Footer:['Historical simulation · No equipment control · No financial value',
      'Simulation historique · Aucune commande d’équipement · Aucune valeur financière']
  };
  const errors={
    dirty:['Inputs changed. Plan again to update the decision.','Paramètres modifiés. Relancez la planification.'],
    reading:['Reading local files…','Lecture des fichiers locaux…'],
    planning:['Comparing schedules…','Comparaison des horaires…'],
    retry:['Replace each failed file or restore the example.','Remplacez chaque fichier en erreur ou réinitialisez l’exemple.'],
    settings:['Enter a capacity of 151–100,000 W, a proposed start from 10:00 to 14:00 and prices of 0–10,000 whole cents.',
      'Puissance de 151 à 100 000 W, début entre 10:00 et 14:00 et prix de 0 à 10 000 cents entiers.'],
    time:['Enter the stop as HH:MM.','Entrez le début au format HH:MM.'],
    week:['Supply exactly the seven days before the shift, 144 rows per day from 00:00 to 23:50. Check the date.',
      'Fournissez les sept jours avant le quart, 144 lignes par jour de 00:00 à 23:50. Vérifiez la date.'],
    header:['Check the CSV header and file type under Formats and units.','Vérifiez l’en-tête et le type de CSV dans Formats et unités.'],
    count:['Use 1–64 jobs and 8–5,000 historical rows.','Utilisez de 1 à 64 tâches et de 8 à 5 000 lignes historiques.'],
    id:['Check column counts and unique IDs. See Formats and units.','Vérifiez le nombre de colonnes et les identifiants uniques. Voir Formats et unités.'],
    overlap:['Job IDs must differ from all history IDs.','Les identifiants des tâches doivent être absents de l’historique.'],
    size:['Each UTF-8 CSV must be under 512 KiB.','Chaque CSV UTF-8 doit faire moins de 512 Kio.'],
    number:['Check CSV numbers and units. Only whole numbers in the listed ranges are allowed.',
      'Vérifiez les nombres et les unités du CSV. Seuls les entiers dans les limites indiquées sont permis.'],
    status:['History status must be 0, 1 or 5.','Le statut historique doit être 0, 1 ou 5.'],
    digest:['Checksum unavailable. Open the local file in a recent browser. Saving is disabled.',
      'Empreinte indisponible. Ouvrez le fichier local dans un navigateur récent. Enregistrement désactivé.'],
    check:['Could not verify the decision. Check the inputs or restore the example.',
      'Vérification impossible. Vérifiez les données ou réinitialisez l’exemple.']
  };
  function show() {
    $('traceFeedback').textContent=message?tr(...(errors[message]||errors.check)):'';
    $('traceRun').disabled=!!pending.size || message==='planning';
    $('traceSave').disabled=!current?.sha256;
    $('tracePrint').disabled=!current;
    for(const kind of Object.keys(sources)) {
      const count=(files[kind]||'').split('\n').length-1-(files[kind]?.endsWith('\n')?1:0);
      $(fileId(kind)+'Count').textContent=pending.has(kind)?'…':failed.has(kind)?tr('Replace file','À remplacer'):
        fmt(count)+tr(' rows',' lignes');
      $(fileId(kind)+'Save').disabled=!current;
    }
  }
  function invalidate(reason) {
    revision++; current=null; message=reason;
    $('traceResults').replaceChildren();
    show();
  }
  function download(name,text,type='text/csv') {
    const a=document.createElement('a'), url=URL.createObjectURL(new Blob([text],{type}));
    a.href=url; a.download='frontier-'+name; a.click();
    setTimeout(()=>URL.revokeObjectURL(url),30000);
  }
  function checkFile(kind,text) {
    const rows=text.replace(/^\uFEFF/,'').replace(/\r\n/g,'\n').replace(/\n$/,'').split('\n');
    if(rows.shift()!==P.shape[kind])throw Error('header');
    const n=rows.length;
    if(kind==='meter' && n!==1008)throw Error('week');
    if((kind==='jobs' && (n<1 || n>64)) || (kind==='history' && (n<8 || n>5000)))throw Error('count');
  }
  function choose(kind) {
    const input=$('traceFile');
    input.value='';
    input.onchange=async()=>{
      const file=input.files[0];
      if(!file)return;
      const ticket=example;
      local=true; pending.add(kind); failed.add(kind); files[kind]='';
      $(fileId(kind)+'Open').disabled=true;
      invalidate('reading');
      let problem='';
      try {
        if(file.size>=524288)throw Error('size');
        const text=new TextDecoder('utf-8',{fatal:true}).decode(await file.arrayBuffer());
        if(ticket!==example)return;
        checkFile(kind,text);
        files[kind]=text;
        failed.delete(kind);
      } catch(e) { problem=Object.hasOwn(errors,e.message)?e.message:'retry'; }
      if(ticket!==example)return;
      pending.delete(kind);
      $(fileId(kind)+'Open').disabled=false;
      invalidate(problem||(pending.size?'reading':failed.size?'retry':'dirty'));
      $('traceFeedback').scrollIntoView({block:'nearest'});
    };
    input.click();
  }
  function request() {
    if(pending.size || failed.size)throw Error('retry');
    for(const kind of Object.keys(sources))checkFile(kind,files[kind]);
    const raw=k=>field(k).value.trim();
    const q={...files,date:raw('date'),proposed:F.minute(raw('proposed'))};
    if(!/^[0-9]{4}-[0-9]{2}-[0-9]{2}$/.test(q.date)||q.date.startsWith('0000'))throw Error('week');
    for(const k of ['cap','tariff','kW','value','penalty']) {
      if(!/^\d{1,6}$/.test(raw(k)))throw Error('settings');
      q[k]=Number(raw(k));
    }
    return q;
  }
  async function solve(scroll=true) {
    const previous=current;
    invalidate('planning');
    const token=revision;
    try {
      const q=request();
      // Changing the view is explicit. Outcomes never enter the selection rule.
      const same=previous && F.canonical(q)===F.canonical(previous.doc.request);
      const frontier=same?previous.frontier:P.plan(q,'frontier');
      const plan=selected==='locked'?P.plan(q,'locked'):frontier;
      if(selected==='locked' && ['kind','stop','estimate'].some(k=>plan[k]!==frontier.choices[0][k]))
        throw Error('check');
      const doc={schema,request:q,plan};
      const sha256=globalThis.crypto?.subtle?await F.sha(doc):'';
      if(token!==revision)return;
      // Noon is only an extra reference if the proposal has moved.
      const noon=same?previous.noon:q.proposed===720?null:P.plan({...q,proposed:720},'proposal');
      current={doc,frontier,noon,sha256};
      draw();
      message=sha256?'':'digest';
      show();
    } catch(e) {
      if(token!==revision)return;
      invalidate(Object.hasOwn(errors,e.message)?e.message:'check');
    }
    if(scroll)$('traceReport').scrollIntoView({block:'start'});
  }
  function reset() {
    example++; pending.clear(); failed.clear(); local=false; selected='frontier';
    for(const kind of Object.keys(sources)){
      files[kind]=TraceExample[kind];
      $(fileId(kind)+'Open').disabled=false;
    }
    for(const key of Object.keys(fields))
      field(key).value=key==='proposed'?F.clock(TraceExample[key]):TraceExample[key];
    solve(false);
  }

  // The display uses only the planning request and the policy's forecast.
  function profile(q,percentile) {
    const values=q.meter.trimEnd().split('\n').slice(1).map(row=>Number(row.split(',')[2]));
    return Array.from({length:144},(_,i)=>Array.from({length:7},(_,d)=>values[d*144+i])
      .sort((a,b)=>a-b)[Math.ceil(percentile*7/100)-1]);
  }
  function timeline(q,plan,bg,byId) {
    const blocks=plan.jobs.map(j=>({...j,w:byId.get(j.id).watts}));
    const limit=Math.max(q.cap,...bg.slice(48,96));
    const x=t=>60+(t-480)*1.5, y=w=>164-145*w/limit;
    const rect=(a,b,lo,hi,fill)=>'<rect x="'+x(a)+'" y="'+y(hi)+'" width="'+(x(b)-x(a))+
      '" height="'+(y(lo)-y(hi))+'" fill="'+fill+'"/>';
    const title=tr('Forecast power in watts from 08:00 to 16:00','Puissance prévue en watts de 08:00 à 16:00');
    let svg='<svg class="tr-plot" role="img" aria-label="'+title+'" viewBox="0 0 804 194"><title>'+title+'</title>';
    for(let i=48;i<96;i++){
      const t=i*10;
      svg+=rect(t,t+10,0,bg[i],bg[i]>q.cap?'#bf774c':'#becfd6');
      for(const j of blocks)if(j.start<t+10 && j.end>t)
        svg+=rect(Math.max(t,j.start),Math.min(t+10,j.end),bg[i],bg[i]+j.w,'#087a67');
    }
    svg+=rect(plan.stop,plan.stop+60,0,limit,'#dfaa5180');
    svg+='<path d="M60 '+y(q.cap)+'h720" fill="none" stroke="#af4a1b" stroke-width="1.5" stroke-dasharray="5 3"/>';
    svg+='<g class="tr-axis"><text text-anchor="end" x="52" y="'+(y(q.cap)+4)+'">'+q.cap+'</text>';
    for(let t=480;t<=960;t+=60)
      svg+='<text text-anchor="middle" x="'+x(t)+'" y="184">'+F.clock(t)+'</text>';
    return '<div class="scroll">'+svg+'</g></svg></div>';
  }
  function table(columns,rows,highlight=-1) {
    return '<div class="scroll"><table class="tr-table"><thead><tr>'+
      columns.map(c=>'<th scope="col">'+c+'</th>').join('')+'</tr></thead><tbody>'+
      rows.map((row,i)=>'<tr'+(i===highlight?' class="active"':'')+'>'+row.map(c=>'<td>'+c+'</td>').join('')+'</tr>').join('')+
      '</tbody></table></div>';
  }
  function draw() {
    const {doc:{request:q,plan:p},frontier,noon,sha256}=current;
    const [locked]=frontier.choices, bg=profile(q,p.m);
    const control=p.method==='locked';
    const method=control?tr('Locked control','Témoin à heure fixe'):tr('FRONTIER projection','Projection FRONTIER');
    const map=new Map(p.forecast.map(x=>[x.id,x]));
    // IDs are validated ASCII by TracePolicy before any interpolation.
    const admitted=p.jobs.map(j=>{
      const projection=map.get(j.id);
      const high=Math.max(...bg.slice(Math.floor(j.start/10),Math.ceil(j.end/10)));
      return {...projection,...j,margin:q.cap-high-projection.watts};
    });
    const declined=p.forecast.filter(x=>!admitted.some(j=>j.id===x.id));
    const margin=admitted.length?Math.min(...admitted.map(j=>j.margin)):null;
    if(margin!==(p.peak===null?null:q.cap-p.peak) || (margin!==null && margin<150))throw Error('check');
    const predicted=admitted.reduce((a,j)=>a+j.minutes*j.watts,0)/60000;
    const cents=n=>fmt(n/(p.scenarios*3600000),2)+' ¢';
    const change=n=>(n>0?'+':'')+cents(n);
    const jobWindow=j=>span(j.start,j.end), stop=j=>span(j.stop,j.stop+60);
    const methods={
      retained:['Submission order','Ordre de soumission'],shortest:['Shortest first','Plus courte en premier'],
      learned:['Yield per minute','Rendement par minute'],buffer:['More buffer','Marge accrue'],
      compact:['Median loads','Charges médianes'],idle:['No jobs','Aucune tâche']
    };
    const kind=j=>tr(...methods[j.kind]);
    const section=(id,title,body)=>'<section id="'+id+'"><h2>'+title+'</h2>'+body+'</section>';
    const metric=(value,title)=>'<div><b>'+value+'</b><small>'+title+'</small></div>';
    // Keep appointments fixed. Stress runtime and demand without inventing success labels for the saved plan.
    const stressJobs=Object.fromEntries(admitted.map(j=>[j.id,[j.upperMinutes*60,j.upperWatts,1,1]]));
    const stress=P.score(p,stressJobs,profile(q,90),q.cap);
    const risk=stress.interrupted+stress.late || stress.excess_s;
    const shift=p.stop-q.proposed;
    const action=!admitted.length?tr('No jobs selected','Aucune tâche retenue'):
      shift===0?tr('Test the proposed stop','Simuler l’arrêt proposé'):
      tr('Test a stop '+Math.abs(shift)+' min '+(shift>0?'later':'earlier'),
        'Simuler un arrêt '+Math.abs(shift)+' min '+(shift>0?'plus tard':'plus tôt'));
    let html='<div class="tr-methods"><strong id="traceMethod">'+method+'</strong>'+
      '<div role="group" aria-label="'+tr('Plan to view, save and print','Plan à voir, à enregistrer et à imprimer')+'">'+
      '<button id="traceFrontier" aria-pressed="'+!control+'">FRONTIER</button>'+
      '<button id="traceLocked" aria-pressed="'+control+'">'+tr('Locked control','Témoin à heure fixe')+'</button></div></div>'+
      '<div class="hero"><div class="kicker">'+action+'</div><div class="flex">'+
      '<div class="big" id="traceStop">'+stop(p)+'</div><div class="badge" id="traceEstimated">'+
      tr('Estimated net ','Solde estimé ')+cents(p.estimate)+'</div></div>'+
      '<p>'+q.date+' · '+tr('Proposed ','Proposition ')+stop({stop:q.proposed})+' · '+kind(p)+'</p>'+
      '<p class="tr-units">'+tr('Illustrative CAD cents before computing costs. This estimate cannot predict your bill.',
        'Cents CA fictifs avant les coûts de calcul. Cette estimation ne prédit pas votre facture.')+'</p>'+
      '<div class="metrics">'+metric(admitted.length+' / '+p.forecast.length,tr('Jobs scheduled','Tâches planifiées'))+
      metric(watts(margin),tr('Forecast job margin','Marge prévue en activité'))+
      metric(fmt(predicted,3)+' kWh',tr('Planned job energy','Énergie prévue des tâches'))+
      metric(change(p.estimate-locked.estimate),tr('Net vs. locked stop','Écart avec l’arrêt fixé'))+'</div></div>';
    html+='<section id="traceEvidence"><h2>'+tr('Historical test · No general advantage shown',
      'Essai historique · Aucun avantage général démontré')+'</h2><p>'+
      tr('Allowing the stop to move failed the study’s acceptance criteria. In both groups of shifts, jobs ran above capacity for longer than with the locked control.',
        'La possibilité de déplacer l’arrêt n’a pas satisfait aux critères de l’étude. Dans les deux groupes de quarts, les dépassements en activité ont duré plus longtemps qu’avec le témoin à heure fixe.')+
      '</p><div id="traceRisk" class="'+(risk?'tr-alert':'')+'"><strong>'+
      tr('Stress test for this plan','Test de charge de ce plan')+'</strong>'+
      '<span>'+tr('Interrupted at stop','Interrompues à l’arrêt')+' <b>'+stress.interrupted+'</b></span>'+
      '<span>'+tr('Unfinished at 16:00','Inachevées à 16:00')+' <b>'+stress.late+'</b></span>'+
      '<span>'+tr('Active over capacity','Dépassement en activité')+' <b>'+stress.excess_s+' s</b></span></div></section>';
    const over=bg.slice(48,96).filter(w=>w>q.cap).length*10;
    html+='<section id="tracePower"><div class="flex"><h2>'+tr('Shift forecast · W','Prévision du quart · W')+
      '</h2><div class="tr-key">'+[tr('Background','Fond'),tr('Jobs','Tâches'),tr('Stop','Arrêt'),tr('Capacity','Limite')]
        .map(x=>'<span>'+x+'</span>').join('')+'</div></div>'+timeline(q,p,bg,map)+
      note(tr('Capacity ','Puissance ')+watts(q.cap)+' · '+tr('Reserve during jobs','Réserve en activité')+' 150 W · '+
        tr('Active peak ','Pointe en activité ')+watts(p.peak))+
      (over?'<div class="warning">'+tr('Background alone exceeds capacity for '+over+' min. No jobs are planned in those periods.',
        'La demande de fond dépasse la limite pendant '+over+' min. Aucune tâche n’y est planifiée.')+'</div>':'')+
      note(tr('Each ten-minute interval uses the same time of day from the previous seven days. Averages may hide short peaks.',
        'Chaque tranche de dix minutes se fonde sur la même heure des sept jours précédents. Les moyennes peuvent masquer des pointes.'))+'</section>';

    const options=noon?[...frontier.choices,noon]:frontier.choices;
    const names=[tr('Locked control','Témoin à heure fixe'),q.proposed===720?tr('Proposed noon','Midi proposé'):
      tr('Proposed stop','Arrêt proposé'),tr('Flexible stop','Arrêt flexible'),tr('Noon reference','Repère de midi')];
    const winner=frontier.choices.findIndex(a=>a.estimate===frontier.estimate && a.stop===frontier.stop && a.kind===frontier.kind);
    const viewed=control?0:winner;
    html+=section('traceComparison',tr('What changes if the stop moves?','Quel est l’effet du déplacement ?'),
      table([tr('Constraint','Contrainte'),tr('Stop','Arrêt'),tr('Policy','Règle'),tr('Mean net','Solde moyen'),
        tr('Vs. locked','Écart témoin')],options.map((a,i)=>[names[i],stop(a),kind(a),cents(a.estimate),
          i?change(a.estimate-locked.estimate):'—']),viewed)+
      note(tr('Viewing '+method+'. FRONTIER chose '+names[winner]+' with a projected difference of ',
        'Plan affiché · '+method+'. FRONTIER a retenu « '+names[winner]+' » avec un écart prévu de ')+
        change(frontier.estimate-locked.estimate)+tr(' versus the locked control.',' par rapport au témoin.'))+
      note(tr('FRONTIER selects and estimates on the same historical scenarios. Trying more schedules can improve the estimate by chance while increasing overload on new days.',
        'FRONTIER sélectionne et évalue les horaires sur les mêmes scénarios historiques. En tester davantage peut améliorer l’estimation par hasard et accroître les dépassements les jours suivants.'))+
      note(tr('The control fixes the stop chosen in submission order, then reselects the jobs. All rows compare the same five scheduling rules and the option to run nothing. The highest mean wins. Ties prefer the control, then the proposal.',
        'Le témoin fixe l’arrêt choisi selon l’ordre de soumission, puis réévalue les tâches. Chaque ligne compare les mêmes cinq règles et l’option de ne rien exécuter. La meilleure moyenne gagne. À égalité, priorité au témoin puis à la proposition.'))+
      (noon?note(tr('Noon is an additional reference only.','Midi sert uniquement de référence supplémentaire.')):'')+
      '<div class="tr-basis">'+tr('Estimated across 14 historical scenarios in illustrative CAD cents. A job earns credit only if it succeeds by the cutoff without exceeding capacity. Each other admission incurs the penalty. Job energy and the added shift peak are charged. Planning time is excluded.',
        'Estimation sur 14 scénarios historiques, en cents CA fictifs. Seule une tâche réussie à temps sans dépassement est créditée. Chaque autre admission entraîne une pénalité. Les coûts incluent l’énergie des tâches et la hausse de la pointe du quart. Le temps de planification est exclu.')+'</div>');

    const history=j=>fmt(j.completed)+' / '+fmt(j.n);
    const range=j=>j.upperMinutes+' min · '+watts(j.upperWatts);
    const headings=[tr('Job','Tâche'),tr('Scheduled','Horaire'),tr('Minutes','Minutes'),tr('Load','Charge'),
      tr('Margin','Marge'),tr('Past successes','Réussites passées'),tr('P90 time · load','P90 durée · charge')];
    html+='<section id="traceSchedule"><div class="flex"><h2>'+tr('Scheduled work','Tâches planifiées')+
      ' · '+admitted.length+'</h2><button id="traceScheduleSave">'+tr('Schedule CSV','Horaire CSV')+'</button></div>'+
      note(q.date+' · '+method+' · '+tr('Stop ','Arrêt ')+stop(p))+
      (admitted.length?table(headings,admitted.map(j=>[j.id,jobWindow(j),j.minutes,watts(j.watts),watts(j.margin),history(j),range(j)])):
        note(tr('No work selected under these assumptions. Check capacity and the illustrative prices.',
          'Aucune tâche retenue avec ces hypothèses. Vérifiez la puissance et les prix fictifs.')))+
      note(tr('Past successes show status 1 over the number of matching records. P90 is the historical 90th percentile, capped at 480 minutes for duration. No completion is guaranteed.',
        'Les réussites indiquent les statuts 1 sur le nombre de cas comparables. P90 désigne le 90e centile historique, avec une durée plafonnée à 480 minutes. Aucune réussite n’est garantie.'))+'</section>';
    html+=section('traceDeclined',tr('Declined jobs','Tâches écartées')+' · '+declined.length,
      declined.length?table([headings[0],headings[2],headings[3],headings[5],headings[6]],declined.map(j=>
        [j.id,j.minutes,watts(j.watts),history(j),range(j)])):note(tr('All submitted jobs have a slot.','Toutes les tâches ont un créneau.')));

    html+=section('traceStress',tr('If demand and runtime rise','Si la demande et la durée augmentent'),
      note(tr('Keep these appointments. Use P90 duration and load together with the highest background seen in each time slot. Assume successful jobs unless cut short. An overrun delays the next start. Maintenance and 16:00 are hard cutoffs.',
        'Conservez ces créneaux. Combinez les P90 de durée et de charge au fond maximal de chaque tranche. Supposez la réussite sauf interruption. Un retard décale le début suivant. L’entretien et 16:00 imposent des arrêts stricts.'))+
      table([tr('Scenario','Scénario'),tr('Active margin','Marge en activité'),tr('Cut short','Interrompues'),
        tr('Active over cap','Dépassement en activité'),tr('Within limits','Dans les limites')],
        [[tr('Forecast','Prévision'),watts(margin),0,'0 min',admitted.length+' / '+admitted.length],
          [tr('Stress test','Test de charge'),watts(stress.active_peak?q.cap-stress.active_peak:null),
            stress.interrupted+stress.late,fmt(stress.excess_s/60)+' min',stress.clean+' / '+admitted.length]])+
      '<div class="tr-basis'+(risk?' tr-danger':'')+'">'+tr('Stress combines adverse assumptions. It is a sensitivity check, with no assigned probability.',
        'Ce test combine des hypothèses défavorables. Il mesure la sensibilité sans attribuer de probabilité.')+'</div>');
    const prices=[q.value,q.penalty,q.tariff,q.kW].join(' / ');
    html+=section('traceDecision',tr('How this decision was made','Méthode de décision'),
      note(tr('History is grouped by requested cores and time limit. Fewer than eight matches broadens the group to core count, then to all history. Two draws per prior meter day give 14 scenarios. The same observations inform selection and estimates, so these estimates may be optimistic.',
        'Les observations sont regroupées par cœurs et limite de temps. Sous huit cas, le groupe s’élargit aux cœurs puis à tout l’historique. Deux tirages par jour donnent 14 scénarios. La sélection et les estimations reposent sur les mêmes observations et peuvent donc être optimistes.'))+
      note(tr('Selected percentiles for duration, job power and background','Centiles retenus pour la durée, la puissance et le fond')+
        ' · '+[p.p,p.w,p.m].join(' / ')+' · '+p.solves+tr(' schedule evaluations',' évaluations d’horaires'))+
      note(tr('CAD cents per success / miss / kWh / extra kW','Cents CA par réussite / échec / kWh / kW ajouté')+' · '+prices)+
      note(local?tr('Local files may be combined with example data. Verify the origin, dates and units of each input.',
        'Les fichiers locaux peuvent inclure des exemples. Vérifiez l’origine, les dates et les unités de chaque entrée.'):
        tr('The example pairs unrelated historical job and household records.','L’exemple associe des tâches et des relevés résidentiels historiques indépendants.'))+
      note(tr('Example credits','Sources de l’exemple')+' · PM100, Antici et al. (SWF, DOGES-BERT, 10.5281/zenodo.10127767) · '+
        'UCI Appliances Energy Prediction, L. Candanedo (10.24432/C5VC8G) · CC BY 4.0 · creativecommons.org/licenses/by/4.0/')+
      note(tr('Saving includes all input records. Keep the JSON private. The checksum covers the request and selected plan.',
        'L’enregistrement inclut toutes les entrées. Gardez le JSON privé. L’empreinte couvre la demande et le plan retenu.'))+
      '<p class="audit" id="traceAudit"><strong>SHA-256</strong> '+(sha256||'—')+'</p>');
    $('traceResults').innerHTML=html;
    const docReference=current.doc;
    for(const [id,target] of [['traceFrontier','frontier'],['traceLocked','locked']]) {
      $(id).onclick=async()=>{
        if(current?.doc!==docReference || target===selected)return;
        selected=target;
        await solve(false);
        if(current?.doc.plan.method===target)$(id).focus({preventScroll:true});
      };
    }
    $('traceScheduleSave').onclick=()=>{
      if(current?.doc!==docReference)return;
      const lines=['id,start,end,minutes,watts,margin_watts,completed,observations,p90_minutes,p90_watts'];
      for(const j of [...admitted,...declined])
        lines.push([j.id,j.start===undefined?'':F.clock(j.start),j.end===undefined?'':F.clock(j.end),j.minutes,
          j.watts,j.margin??'',j.completed,j.n,j.upperMinutes,j.upperWatts].join(','));
      download('appointments-'+p.method+'-'+q.date+'.csv',lines.join('\n')+'\n');
    };
  }

  function mode(trace) {
    panel.hidden=!trace; desk.hidden=trace;
    $('traceTab').setAttribute('aria-pressed',String(trace));
    $('deskTab').setAttribute('aria-pressed',String(!trace));
    document.title=trace?'FRONTIER Ω · '+tr(...labels.Heading):originalTitle;
  }
  function language() {
    for(const [id,pair] of Object.entries(labels))$('trace'+id).textContent=tr(...pair);
    $('deskTab').textContent=tr('Known loads','Charges connues');
    const help={
      jobs:['1–64 jobs. Requested cores 1–32,768. Limit in minutes 1–1,440.',
        '1 à 64 tâches. De 1 à 32 768 cœurs demandés. Limite de 1 à 1 440 minutes.'],
      history:['8–5,000 past jobs. Same requests plus 1–604,800 seconds, 1–100,000 W, status 0, 1 or 5, and 1–65,536 allocated cores.',
        '8 à 5 000 tâches passées. Mêmes demandes, puis 1 à 604 800 secondes, 1 à 100 000 W, statut 0, 1 ou 5 et 1 à 65 536 cœurs alloués.'],
      meter:['Exactly seven full days before the shift. YYYY-MM-DD, HH:MM and 0–1,000,000 mean watts every ten minutes. Exclude planned jobs.',
        'Sept jours complets avant le quart. AAAA-MM-JJ, HH:MM et 0 à 1 000 000 watts moyens toutes les dix minutes. Excluez les tâches prévues.']
    };
    let info=note(tr('UTF-8, under 512 KiB each. Use whole numbers and unique IDs across both job files. Up to 48 letters A–Z, a–z, digits, underscores or hyphens. No initial hyphen.',
      'UTF-8, moins de 512 Kio par fichier. Entiers et identifiants uniques entre les deux fichiers de tâches. Au plus 48 lettres A–Z ou a–z, chiffres, tirets bas ou traits d’union. Aucun trait d’union initial.'));
    for(const [kind,title] of Object.entries(sources)){
      const id=fileId(kind), name=tr(...title);
      $(id+'Name').textContent=name;
      for(const action of ['Open','Save']){
        const el=$(id+action);
        el.textContent=action==='Open'?tr('Open','Ouvrir'):tr('Save','Exporter');
        el.setAttribute('aria-label',el.textContent+' · '+name+' CSV');
      }
      info+='<p><strong>'+name+'</strong><br><code>'+P.shape[kind]+'</code><br>'+tr(...help[kind])+'</p>';
    }
    $('traceInstructions').innerHTML=info;
    mode(!panel.hidden);
    if(current)draw();
    show();
  }
  for(const kind of Object.keys(sources)) {
    const id=fileId(kind);
    $('traceFiles').insertAdjacentHTML('beforeend','<div class="tr-file"><div><strong id="'+id+
      'Name"></strong><small id="'+id+'Count"></small></div><div><button id="'+id+
      'Open"></button><button disabled id="'+id+'Save"></button></div></div>');
    $(id+'Open').onclick=()=>choose(kind);
    $(id+'Save').onclick=()=>{if(current)download(kind+'.csv',current.doc.request[kind]);};
  }
  for(const key of Object.keys(fields))
    field(key).oninput=()=>invalidate(pending.size?'reading':failed.size?'retry':'dirty');
  $('traceRun').onclick=()=>solve();
  $('traceReset').onclick=reset;
  $('traceSave').onclick=()=>{
    if(current?.sha256)download('shift-'+current.doc.plan.method+'-'+current.doc.request.date+'.json',
      F.canonical({...current.doc,sha256:current.sha256})+'\n','application/json');
  };
  $('tracePrint').onclick=()=>{if(current)window.print();};
  if(!desk.id)desk.id='traceOriginalDesk';
  $('deskTab').setAttribute('aria-controls',desk.id);
  $('traceTab').onclick=()=>mode(true);
  $('deskTab').onclick=()=>mode(false);
  for(const id of ['en','fr'])$(id).addEventListener('click',language);
  mode(true);
  language();
  reset();
})();

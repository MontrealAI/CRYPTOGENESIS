// A third, offline view. Inputs and saved reports never cross between modes.
(() => {
  'use strict';
  const F=Frontier, el=id=>document.getElementById(id), $=id=>el('advisor'+id);
  const schema='frontier.advisor.v1', maxBytes=2*1024*1024;
  const fr=()=>document.documentElement.lang==='fr', tr=(en,french)=>fr()?french:en;
  const fmt=(n,k=0)=>n.toLocaleString(fr()?'fr-CA':'en-CA',{minimumFractionDigits:k,maximumFractionDigits:k});
  const note=s=>'<p class="note">'+s+'</p>', watts=w=>w===null?'—':fmt(w)+' W';
  const span=(a,b)=>F.clock(a)+'–'+F.clock(b), stop=p=>span(p.stop,p.stop+60);
  const cents=n=>fmt(n)+' ¢', duration=s=>fmt(s)+' s';
  const fields={date:'Date',proposed:'Proposed',cap:'Cap',value:'Value',penalty:'Penalty',tariff:'Tariff',kW:'KW'};
  const headers={...TracePolicy.shape,tags:'id,tag'};
  const names={jobs:['Jobs','Tâches'],history:['History','Historique'],meter:['Meter','Compteur'],tags:['Tags','Étiquettes']};
  const kinds=Object.keys(names), id=k=>k[0].toUpperCase()+k.slice(1);
  const labels={
    Tab:['Risk review','Analyse du risque'],Heading:['Review a shift under uncertainty','Évaluer les risques du quart'],
    Subtitle:['Compare jobs and maintenance times offline. Keep exported decisions private.',
      'Comparez les tâches et les horaires d’entretien hors ligne. Gardez les exports privés.'],
    Edit:['Shift settings and CSV files','Paramètres et fichiers CSV'],
    Settings:['Shift settings','Paramètres du quart'],DateLabel:['Shift date · YYYY-MM-DD','Date du quart · AAAA-MM-JJ'],
    ProposedLabel:['Proposed stop','Arrêt proposé'],CapLabel:['Capacity (W)','Puissance (W)'],
    Window:['08:00–16:00 · One job at a time. Maintenance starts between 10:00 and 14:00.',
      '08:00–16:00 · Une tâche à la fois. Début de l’entretien entre 10:00 et 14:00.'],
    Costs:['Scenario · CAD cents','Scénario · cents CA'],
    ValueLabel:['Per success','Par réussite'],PenaltyLabel:['Per miss','Par échec'],
    TariffLabel:['Per kWh','Par kWh'],KWLabel:['Per extra kW','Par kW ajouté'],
    PriceHelp:['Whole cents. Moving the proposed stop costs 5¢ in this model.',
      'Cents entiers. Déplacer l’arrêt proposé coûte 5 ¢ dans ce modèle.'],
    Data:['Local CSV files','Fichiers CSV locaux'],Format:['Formats and units','Formats et unités'],
    NoTags:['Use no tags','Continuer sans étiquettes'],
    TagHelp:['Tags link past and proposed jobs that use the same template. Check all four files together. JSON exports include all inputs. Keep them private.',
      'Les étiquettes relient les tâches passées et proposées selon leur modèle. Vérifiez ensemble les quatre fichiers. Le JSON contient toutes les entrées. Gardez-le privé.'],
    Run:['Compare plans','Comparer les plans'],Reset:['Restore example','Réinitialiser'],
    Save:['Save decision','Enregistrer'],Print:['Print / PDF','Imprimer / PDF'],
    Footer:['Offline TEST · No equipment control or financial value',
      'TEST hors ligne · Aucune commande d’équipement ni valeur financière']
  };
  const errors={
    dirty:['Inputs changed. Compare plans again.','Paramètres modifiés. Comparez à nouveau les plans.'],
    reading:['Reading local files…','Lecture des fichiers locaux…'],
    planning:['Comparing plans…','Comparaison en cours…'],
    retry:['Replace every failed file or restore the example.','Remplacez chaque fichier en erreur ou réinitialisez l’exemple.'],
    settings:['Use 151–100,000 W, a stop from 10:00 to 14:00 and whole prices from 0 to 10,000 cents.',
      'Puissance de 151 à 100 000 W, arrêt entre 10:00 et 14:00 et prix de 0 à 10 000 cents entiers.'],
    time:['Use HH:MM for the stop.','Utilisez HH:MM pour l’arrêt.'],
    week:['Check the shift date and all 1,008 readings from the preceding seven days.',
      'Vérifiez la date du quart et les 1 008 relevés des sept jours précédents.'],
    header:['Check file type and column names under Formats and units.',
      'Vérifiez le type de fichier et les en-têtes dans Formats et unités.'],
    count:['Use 0–64 jobs and 8–5,000 past jobs.','Utilisez de 0 à 64 tâches et de 8 à 5 000 tâches passées.'],
    id:['Check the columns and unique IDs.','Vérifiez les colonnes et les identifiants uniques.'],
    overlap:['Jobs and history must use different IDs.','Les tâches et l’historique doivent avoir des identifiants distincts.'],
    size:['Each UTF-8 CSV must be under 512 KiB.','Chaque CSV UTF-8 doit faire moins de 512 Kio.'],
    number:['Use whole numbers in the indicated ranges.','Utilisez des entiers dans les limites indiquées.'],
    status:['Use status 0, 1 or 5.','Utilisez le statut 0, 1 ou 5.'],
    tags:['Give each job and history ID exactly one tag such as t7, or choose “Use no tags”.',
      'Donnez à chaque identifiant des tâches et de l’historique une étiquette comme t7 ou choisissez « Continuer sans étiquettes ».'],
    limit:['The decision exceeds 2 MiB. Reduce the input size.','La décision dépasse 2 Mio. Réduisez les entrées.'],
    digest:['Cannot save without a checksum. Open locally in a recent browser.',
      'L’enregistrement requiert une empreinte. Ouvrez le fichier localement dans un navigateur récent.'],
    check:['Unable to verify this plan. Check the inputs or restore the example.',
      'Vérification impossible. Vérifiez les entrées ou réinitialisez l’exemple.']
  };
  const files={},pending=new Map(),failed=new Set();
  let active=true, local=false, version=0, message='', current=null, method='guard';
  function update() {
    $('Feedback').textContent=message?tr(...errors[message]):'';
    $('Run').disabled=!!pending.size || message==='planning';
    $('Save').disabled=!current?.sha256;
    $('Print').disabled=!current;
    $('NoTags').disabled=!files.tags&&!pending.has('tags')&&!failed.has('tags');
    for(const k of kinds){
      const rows=(files[k]||'').trimEnd().split('\n').length-1;
      $(id(k)+'Count').textContent=pending.has(k)?'…':failed.has(k)?tr('Replace file','À remplacer'):
        !files[k]?tr('None','Aucune'):fmt(rows)+tr(' rows',' lignes');
      $(id(k)+'Open').disabled=pending.has(k);
      $(id(k)+'Save').disabled=!current||!files[k];
    }
  }
  function invalidate(reason) {
    version++; current=null; message=reason; $('Results').replaceChildren(); update();
  }
  const edited=()=>invalidate(pending.size?'reading':failed.size?'retry':'dirty');
  function download(name,text,type='text/csv') {
    const a=document.createElement('a'), url=URL.createObjectURL(new Blob([text],{type}));
    a.href=url; a.download='frontier-advisor-'+name; a.click();
    setTimeout(()=>URL.revokeObjectURL(url),5000);
  }
  // Each kind has its own ticket. A reset or explicit opt-out cancels stale reads.
  async function read(k,file) {
    if(!file)return;
    const ticket={};
    pending.set(k,ticket); failed.add(k); files[k]=''; local=true; invalidate('reading');
    try {
      if(file.size>=524288)throw Error('size');
      const raw=new TextDecoder('utf-8',{fatal:true}).decode(await file.arrayBuffer());
      if(pending.get(k)!==ticket)return;
      const rows=raw.replace(/\r\n/g,'\n').replace(/\n$/,'').split('\n');
      if(rows.shift()!==headers[k])throw Error('header');
      if(k==='meter'&&rows.length!==1008)throw Error('week');
      if(k==='tags'&&(!rows.length||rows.length>5064))throw Error('tags');
      if((k==='jobs'&&(rows.length>64))||
         (k==='history'&&(rows.length<8||rows.length>5000)))throw Error('count');
      if(!/^[\x0A\x0D\x20-\x7E]+$/.test(raw))throw Error(k==='tags'?'tags':'header');
      files[k]=raw; failed.delete(k); pending.delete(k); edited();
    } catch(e) {
      if(pending.get(k)!==ticket)return;
      pending.delete(k); invalidate(Object.hasOwn(errors,e.message)?e.message:'retry');
    }
  }
  function tags(){
    if(!files.tags)return {};
    const rows=text=>text.replace(/\r\n/g,'\n').replace(/\n$/,'').split('\n').slice(1);
    const needed=new Set([...rows(files.history),...rows(files.jobs)].map(row=>row.split(',')[0]));
    const entries=rows(files.tags).map(row=>{
      const parts=row.split(',');
      if(parts.length!==2 || !/^t[0-9]+$/.test(parts[1]) || !needed.delete(parts[0]))throw Error('tags');
      return parts;
    });
    if(needed.size)throw Error('tags');
    return Object.fromEntries(entries);
  }
  function request(){
    if(pending.size||failed.size)throw Error('retry');
    const value=k=>$(fields[k]).value.trim();
    const q={...files,tags:tags(),date:value('date'),proposed:F.minute(value('proposed'))};
    if(!/^\d{4}-\d\d-\d\d$/.test(q.date)||q.date.startsWith('0000'))throw Error('week');
    for(const k of ['cap','tariff','kW','value','penalty']){
      if(!/^\d{1,6}$/.test(value(k)))throw Error('settings');
      q[k]=Number(value(k));
    }
    return q;
  }
  async function solve(scroll=true) {
    const cache=current;
    invalidate('planning');
    const ticket=version;
    try {
      const q=request(), same=cache&&F.canonical(cache.doc.request)===F.canonical(q);
      const plans=same?cache.plans:{guard:Advisor.plan(q,'guard'),direct:Advisor.plan(q,'direct'),
        neighbor:Advisor.plan(q,'neighbor')};
      const doc={schema,request:q,plan:plans[method]};
      const sha256=globalThis.crypto?.subtle?await F.sha(doc):'';
      if(ticket!==version)return;
      const json=F.canonical({...doc,sha256})+'\n';
      if(json.length>maxBytes||/[^\x00-\x7F]/.test(json))throw Error('limit');
      current={plans,doc,sha256,json};
      draw(); message=sha256?'':'digest'; update();
    } catch(e) {
      if(ticket!==version)return;
      invalidate(Object.hasOwn(errors,e.message)?e.message:'check');
    }
    if(scroll)$('Report').scrollIntoView({block:'start'});
  }
  function reset(){
    pending.clear(); failed.clear(); local=false; method='guard';
    $('Edit').setAttribute('aria-expanded','false');
    const q=AdvisorExample;
    for(const k of ['jobs','history','meter'])files[k]=q[k];
    const entries=Object.entries(q.tags);
    files.tags=entries.length?'id,tag\n'+entries.map(x=>x.join(',')).join('\n')+'\n':'';
    for(const [key,field] of Object.entries(fields))$(field).value=key==='proposed'?F.clock(q[key]):q[key];
    solve(false);
  }
  function table(titles,rows,highlight=-1) {
    return '<div class="scroll"><table><thead><tr>'+titles.map(c=>'<th scope="col">'+c+'</th>').join('')+
      '</tr></thead><tbody>'+rows.map((row,i)=>'<tr'+(highlight===i?' class="active"':'')+'>'+
        row.map(c=>'<td>'+c+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>';
  }
  const section=(key,title,body)=>'<section id="advisor'+key+'"><h2>'+title+'</h2>'+body+'</section>';
  const metric=(v,k)=>'<div><b>'+v+'</b><small>'+k+'</small></div>';
  const views={guard:['Guard','Garde'],direct:['Direct','Direct'],neighbor:['Neighbor','Voisins']};
  const policies={neighbor:['Benchmark only','Référence seulement'],direct:['Direct','Direct'],fixed:['Fixed stop','Arrêt fixe'],moved:['Flexible stop','Arrêt flexible'],
    idle:['No jobs','Aucune tâche'],cautious:['Cautious','Prudent']};
  const actions={admit:['Scheduled','Planifiée'],postpone:['Delayed','Décalée'],decline:['Declined','Écartée']};
  const reasons={ready:['Fits','Compatible'],margin:['Load or stop','Charge ou arrêt'],risk:['Risk','Risque'],
    value:['Low value','Faible valeur'],space:['No slot','Aucun créneau'],idle:['Idle plan','Quart inactif']};
  function plot(p,cap,runs){
    const bg=p.background;
    const limit=Math.max(cap,...bg.slice(48,96),...runs.map(j=>cap-j.margin));
    const x=t=>66+(t-480)*1.5, y=w=>152-131*w/limit;
    const rect=(a,b,lo,hi,color)=>'<rect x="'+x(a)+'" width="'+(x(b)-x(a))+
      '" y="'+y(hi)+'" height="'+(y(lo)-y(hi))+'" fill="'+color+'"/>';
    const title=tr('Projected power in watts, 08:00 to 16:00','Puissance prévue en watts, de 08:00 à 16:00');
    let svg='<svg viewBox="0 0 812 181" role="img" aria-label="'+title+'"><title>'+title+'</title>';
    for(let i=48;i<96;i++) {
      const a=10*i,b=a+10;
      svg+=rect(a,b,0,bg[i],bg[i]>cap?'#bc754b':'#b9cdd4');
      for(const j of runs)if(j.start<b&&j.end>a)
        svg+=rect(Math.max(j.start,a),Math.min(j.end,b),bg[i],bg[i]+j.watts,'#087967');
    }
    svg+=rect(p.stop,p.stop+60,0,limit,'#f0b64673')+
      '<path d="M66 '+y(cap)+'h720" stroke="#ad470d" stroke-width="1.5" stroke-dasharray="6 3"/>'+
      '<g font-size="12" fill="#3c5663"><text x="56" y="'+(y(cap)+4)+'" text-anchor="end">'+cap+'</text>';
    for(let t=480;t<=960;t+=60)
      svg+='<text x="'+x(t)+'" y="172" text-anchor="middle">'+F.clock(t)+'</text>';
    return '<div class="scroll">'+svg+'</g></svg></div>';
  }
  function draw() {
    const {doc:{request:q,plan:p},plans,sha256}=current;
    const benchmark=plans.neighbor, view=tr(...views[p.method]), title=tr(...policies[p.kind]);
    const byId=new Map(p.assess.map(j=>[j.id,j]));
    const runs=p.jobs.map(j=>({...byId.get(j.id),...j}));
    const declined=p.assess.filter(j=>j.action==='decline');
    const delayed=runs.filter(j=>j.action==='postpone').length;
    const margin=runs.length?Math.min(...runs.map(j=>j.margin)):null;
    const s=p.stress, tagged=Object.keys(q.tags).length>0;
    const delta=p.estimatedCents-benchmark.estimatedCents;
    const context=q.date+' · '+view+' · '+tr('Maintenance ','Entretien ')+stop(p);
    const backgroundOver=p.background.slice(48,96).filter(w=>w>q.cap).length*10;
    let html='<div class="ad-view"><strong id="advisorMethod">'+(view===title?view:view+' · '+title)+'</strong>'+
      '<div role="group" aria-label="'+tr('Plan to inspect and save','Plan à examiner et à enregistrer')+'">'+
      Object.keys(views).map(k=>'<button id="advisor'+id(k)+'" aria-pressed="'+(p.method===k)+'">'+tr(...views[k])+'</button>').join('')+
      '</div></div><div class="hero"><div class="kicker">'+
      (runs.length?tr('Maintenance to test','Entretien à simuler'):tr('No jobs selected','Aucune tâche retenue'))+
      '</div><div class="flex"><div class="big" id="advisorStop">'+stop(p)+'</div>'+
      '<div class="badge" id="advisorEstimate">'+tr('Estimated net ','Solde estimé ')+cents(p.estimatedCents)+'</div></div>'+
      '<p>'+q.date+' · '+tr('Proposed ','Proposition ')+stop({stop:q.proposed})+' · '+watts(q.cap)+'</p>'+
      '<p class="ad-units">'+tr('Illustrative CAD cents before planning costs. This estimate cannot predict a bill.',
        'Cents CA fictifs avant les coûts de calcul. Ce solde ne prédit pas la facture.')+'</p>'+
      '<div class="metrics">'+metric(runs.length+' / '+p.assess.length,tr('Scheduled','Planifiées'))+
      metric(delayed,tr('Later starts','Débuts décalés'))+
      metric(watts(margin),tr('Lowest active margin','Marge minimale en activité'))+
      metric((delta>0?'+':'')+cents(delta),tr('Net vs. Neighbor','Écart avec Voisins'))+'</div></div>';
    html+=section('Risk',tr('Experimental TEST · Do not deploy','TEST expérimental · Ne pas déployer'),
      '<p>'+tr('Guard failed the historical comparison with Neighbor in both 42-shift groups. Neighbor is a benchmark only. Average watts can hide short peaks. No plan verifies overload protection.',
        'Garde a échoué face à Voisins dans les deux groupes de 42 quarts. Voisins sert uniquement de référence. Les moyennes peuvent masquer des pointes. Aucun plan ne garantit la protection contre les surcharges.')+'</p>'+
      '<div id="advisorStress"><strong>'+tr('Stress test','Test de charge')+'</strong>'+
      '<span>'+tr('Cut off at stop','Interrompues à l’arrêt')+' <b>'+s.interrupted+'</b></span>'+
      '<span>'+tr('Unfinished at 16:00','Inachevées à 16:00')+' <b>'+s.late+'</b></span>'+
      '<span>'+tr('Over limit while active','Dépassement en activité')+' <b>'+fmt(s.excess_s)+' s</b></span></div>'+
      '<p>'+tr('The stress test combines longer runtimes, higher job power and high background demand. It assumes successful jobs unless cut short and has no assigned probability.',
        'Le test combine des durées prolongées, des tâches plus énergivores et une forte demande de fond. Il suppose la réussite sauf interruption et ne donne aucune probabilité.')+'</p>');
    html+='<section id="advisorPower"><div class="flex"><h2>'+tr('Power forecast · W','Puissance prévue · W')+
      '</h2><div class="legend">'+[tr('Background','Fond'),tr('Jobs','Tâches'),tr('Stop','Arrêt'),tr('Capacity','Limite')].map(
        (x,i)=>'<span style="--key:'+['#b9cdd4','#087967','#efcc8c','#ad470d'][i]+'">'+x+'</span>').join('')+
      '</div></div>'+plot(p,q.cap,runs)+
      note(tr('Ten-minute background estimates plus modeled job loads. The margin is the smallest gap to capacity while a job runs.',
        'Prévision de fond par tranche de dix minutes et charges des tâches. La marge est le plus petit écart avec la limite pendant une tâche.'))+
      (backgroundOver?'<div class="warning">'+tr('Background alone exceeds capacity for '+backgroundOver+' min.',
        'Le fond seul dépasse la limite pendant '+backgroundOver+' min.')+'</div>':'')+'</section>';
    html+=section('Compare',tr('Compare the same shift','Comparer le même quart'),
      table([tr('View','Vue'),tr('Stop','Arrêt'),tr('Admitted','Retenues'),tr('Mean net','Solde moyen'),
        tr('Stress · within limit','Test · sans dépassement'),tr('Stress · over limit','Test · dépassement')],
        Object.values(plans).map(a=>[tr(...views[a.method]),stop(a),a.jobs.length,cents(a.estimatedCents),
          a.stress.clean+' / '+a.jobs.length,fmt(a.stress.excess_s)+' s']),Object.keys(plans).indexOf(p.method))+
      note(tr('Direct and Neighbor keep the proposed stop. Neighbor uses similar past requests and demand patterns. Guard compares alternatives including no work. It penalizes time above capacity when selecting, separately from the displayed net. The selected view determines the schedule, printout and saved decision.',
        'Direct et Voisins gardent l’arrêt proposé. Voisins utilise des demandes et des profils de consommation comparables. Garde compare plusieurs options, dont le quart inactif. Le choix pénalise la durée des dépassements sans modifier le solde affiché. La vue choisie détermine l’horaire, l’impression et la décision enregistrée.'))+
      '<h3>'+tr('Options tested for','Options testées pour')+' '+view+'</h3>'+
      table([tr('Option','Option'),tr('Stop','Arrêt'),tr('Admitted','Retenues'),tr('Mean net','Solde moyen'),
        tr('Mean over limit','Dépassement moyen')],
        p.alternatives.map(a=>[tr(...policies[a.kind]),stop(a),a.accepted,cents(a.cents),fmt(a.over_s)+' s']),
        p.alternatives.findIndex(a=>a.kind===p.kind&&a.stop===p.stop))+
      note(tr('Means over 14 historical scenarios are rounded to whole cents and seconds. Overload counts seconds above capacity during work. Reusing scenarios to choose and estimate a plan can make the result optimistic.',
        'Les moyennes sur 14 scénarios historiques sont arrondies au cent ou à la seconde. Le dépassement compte les secondes au-dessus de la limite en activité. Choisir et évaluer avec les mêmes scénarios peut favoriser un résultat optimiste.')));
    const jobLabel=tr('Job','Tâche'), reason=j=>tr(...reasons[j.reason]);
    const rate=j=>fmt(j.success/10,1)+'%';
    html+='<section id="advisorSchedule"><div class="flex"><h2>'+tr('Scheduled jobs','Tâches planifiées')+' · '+runs.length+
      '</h2><button id="advisorScheduleSave">'+tr('Schedule CSV','Horaire CSV')+'</button></div>'+note(context)+
      (runs.length?table([jobLabel,tr('Appointment','Créneau'),tr('Action','Décision'),tr('Reason','Motif'),
        tr('Load','Charge'),tr('Margin','Marge'),tr('Success est.','Réussite est.')],
        runs.map(j=>[j.id,span(j.start,j.end),tr(...actions[j.action]),reason(j),watts(j.watts),watts(j.margin),rate(j)])):
        note(tr('No appointments under these assumptions.','Aucun créneau selon ces hypothèses.')))+
      note(tr('A later start can reflect capacity, forecast risk or maintenance. The success estimate models job status alone.',
        'Un décalage peut refléter la capacité, le risque prévu ou l’entretien. Le taux de réussite estimé porte uniquement sur le statut de la tâche.'))+'</section>';
    html+=section('Declined',tr('Declined jobs','Tâches écartées')+' · '+declined.length,
      declined.length?table([jobLabel,tr('Reason','Motif'),tr('Time','Durée'),tr('Load','Charge'),tr('Success est.','Réussite est.')],
        declined.map(j=>[j.id,reason(j),duration(j.seconds),watts(j.watts),rate(j)])):
        note(tr('Each job has a slot.','Chaque tâche a un créneau.')));
    html+=section('Forecast',tr('Forecasts and upper estimates','Prévisions et estimations hautes'),
      note(tr('Each row shows the planning estimate and an upper estimate from the same history. Higher values remain possible. Samples use older jobs, ordered from oldest to newest.',
        'Chaque ligne indique une prévision et une estimation haute tirées du même historique. Des valeurs supérieures restent possibles. L’historique va des tâches les plus anciennes aux plus récentes.'))+
      (p.method==='neighbor'?note(tr('Neighbor estimates each job from up to 24 similar requests. The sample column and CSV field n count the separate historical pool used for the 14 scenarios.',
        'Voisins utilise jusqu’à 24 demandes similaires par tâche. La colonne Échantillon et le champ n du CSV indiquent la taille du groupe distinct utilisé pour les 14 scénarios.')):'')+
      table([jobLabel,tr('Sample','Échantillon'),tr('Time','Durée'),tr('Upper time','Durée haute'),
        tr('Load','Charge'),tr('Upper load','Charge haute')],
        p.assess.map(j=>[j.id,j.n,duration(j.seconds),duration(j.upperSeconds),watts(j.watts),watts(j.upperWatts)])));
    html+=section('Decision',tr('Record and assumptions','Données et hypothèses'),
      note(context+' · '+(tagged?tr('Template tags supplied','Étiquettes fournies'):tr('No tags','Sans étiquettes')))+
      note(tr('CAD cents per success / miss / kWh / extra kW','Cents CA par réussite / échec / kWh / kW ajouté')+
        ' · '+[q.value,q.penalty,q.tariff,q.kW].join(' / '))+
      note(tr('Only successful jobs completed within capacity earn credit. Other admissions incur the penalty. Costs cover job energy, incremental shift peak and 5¢ for changing the proposed stop. Maintenance and 16:00 cut jobs short.',
        'Seules les tâches réussies sans dépassement sont créditées. Les autres admissions sont pénalisées. Les coûts couvrent l’énergie des tâches, la hausse de la pointe du quart et 5 ¢ pour déplacer l’arrêt. Les tâches sont interrompues à l’entretien et à 16:00.'))+
      note(local?tr('Local files can mix with sample inputs. Check dates, units and the source of each file.',
        'Vos fichiers peuvent se combiner aux exemples. Vérifiez les dates, les unités et la provenance de chaque fichier.'):
        tr('The example pairs unrelated compute jobs and household demand.','L’exemple associe des calculs et des relevés résidentiels indépendants.'))+
      note(tr('Example sources','Sources de l’exemple')+' · PM100, Antici et al. (SWF, DOGES-BERT, 10.5281/zenodo.10127767) · '+
        'UMass Smart* 2017, Home H, Barker et al. (traces.cs.umass.edu/docs/traces/smartstar/) · CC BY 4.0 · creativecommons.org/licenses/by/4.0/')+
      note(tr('Keep exports private. Decision JSON includes every input and tag. The checksum covers the inputs and selected plan, without authenticating their author.',
        'Gardez les exports privés. Le JSON contient toutes les données et étiquettes. L’empreinte couvre les entrées et le plan choisi sans authentifier leur auteur.'))+
      '<p id="advisorAudit" class="audit"><strong>SHA-256</strong> '+(sha256||'—')+'</p>');
    $('Results').innerHTML=html;
    const saved=current;
    for(const name of Object.keys(views))$(id(name)).onclick=async()=>{
      if(current!==saved||method===name)return;
      method=name;
      await solve(false);
      if(current?.doc.plan.method===name)$(id(name)).focus({preventScroll:true});
    };
    $('ScheduleSave').onclick=()=>{
      if(current!==saved)return;
      const lines=['id,action,reason,start,end,seconds,upper_seconds,watts,upper_watts,margin_watts,success_per_1000,n'];
      for(const j of [...runs,...declined])lines.push([j.id,j.action,j.reason,
        j.start===undefined?'':F.clock(j.start),j.end===undefined?'':F.clock(j.end),j.seconds,j.upperSeconds,j.watts,
        j.upperWatts,j.margin??'',j.success,j.n].join(','));
      download(p.method+'-'+q.date+'.csv',lines.join('\n')+'\n');
    };
  }
  // Register after the original buttons so their language and mode logic still runs.
  function mode(on){
    active=on; $('Panel').hidden=!on;
    $('Tab').setAttribute('aria-pressed',String(on));
    if(on){
      for(const key of ['tracePanel','traceOriginalDesk'])el(key).hidden=true;
      for(const key of ['traceTab','deskTab'])el(key).setAttribute('aria-pressed','false');
      document.title='FRONTIER Ω · '+tr(...labels.Heading);
    }
  }
  function language(){
    for(const [key,pair] of Object.entries(labels))$(key).textContent=tr(...pair);
    const help={
      jobs:['0–64 jobs. Request 1–32,768 cores and 1–1,440 minutes.',
        'De 0 à 64 tâches. Demandez de 1 à 32 768 cœurs et de 1 à 1 440 minutes.'],
      history:['8–5,000 finished jobs, oldest first, including failures. Add 1–604,800 seconds, 1–100,000 W, status 1 for success, 5 for cancellation or 0 otherwise, and 1–65,536 allocated cores.',
        'De 8 à 5 000 tâches passées, échecs inclus, en ordre chronologique. Ajoutez de 1 à 604 800 secondes, de 1 à 100 000 W, le statut 1 pour une réussite, 5 pour une annulation ou 0 sinon, et de 1 à 65 536 cœurs alloués.'],
      meter:['Seven complete days before the shift, 144 rows per day. YYYY-MM-DD, HH:MM and 0–1,000,000 mean W every ten minutes. Exclude proposed jobs.',
        'Sept jours complets avant le quart, 144 lignes par jour. AAAA-MM-JJ, HH:MM et de 0 à 1 000 000 W moyens toutes les dix minutes. Excluez les tâches proposées.'],
      tags:['Optional. Use each job and history ID once. Only use groups known before the decision. Add a lowercase t followed by digits, such as t17. Reuse a tag for matching templates. Omit personal details.',
        'Facultatif. Inscrivez chaque identifiant des tâches et de l’historique une fois. Ne retenez que les groupes connus avant la décision. Ajoutez un t minuscule et des chiffres, par exemple t17. Réutilisez l’étiquette pour un même modèle. Omettez tout renseignement personnel.']
    };
    let info=note(tr('UTF-8, under 512 KiB each. Use integers and distinct IDs up to 48 characters long. Use letters A–Z or a–z, digits, underscores or hyphens, with no leading hyphen.',
      'UTF-8, moins de 512 Kio par fichier. Entiers et identifiants distincts de 48 caractères ou moins. Lettres A–Z ou a–z, chiffres, tirets bas et traits d’union, sans trait d’union initial.'));
    for(const k of kinds){
      const name=tr(...names[k]);
      $(id(k)+'Name').textContent=name;
      for(const action of ['Open','Save']){
        const btn=$(id(k)+action);
        btn.textContent=action==='Open'?tr('Open','Ouvrir'):tr('Save','Exporter');
        btn.setAttribute('aria-label',btn.textContent+' · '+name+' CSV');
      }
      info+='<p><strong>'+name+'</strong><br><code>'+headers[k]+'</code><br>'+tr(...help[k])+'</p>';
    }
    $('Instructions').innerHTML=info;
    mode(active);
    if(current)draw();
    update();
  }
  for(const k of kinds){
    const key=id(k);
    $('Files').insertAdjacentHTML('beforeend','<div class="ad-file"><div><strong id="advisor'+key+'Name"></strong>'+
      '<small id="advisor'+key+'Count"></small></div><div><button id="advisor'+key+'Open"></button>'+
      '<button id="advisor'+key+'Save" disabled></button><input type="file" accept=".csv" hidden id="advisor'+key+'File"></div></div>');
    const input=$(key+'File');
    $(key+'Open').onclick=()=>{input.value=''; input.click();};
    input.onchange=()=>read(k,input.files[0]);
    $(key+'Save').onclick=()=>{if(current&&files[k])download(k+'.csv',files[k]);};
  }
  for(const field of Object.values(fields))$(field).oninput=edited;
  $('NoTags').onclick=()=>{pending.delete('tags'); failed.delete('tags'); files.tags=''; edited();};
  $('Tab').onclick=()=>mode(true);
  $('Edit').onclick=()=>{
    const btn=$('Edit'); btn.setAttribute('aria-expanded',String(btn.getAttribute('aria-expanded')!=='true'));
  };
  $('Reset').onclick=reset;
  $('Run').onclick=()=>solve();
  $('Save').onclick=()=>{
    if(current?.sha256)download(method+'-'+current.doc.request.date+'.json',current.json,'application/json');
  };
  $('Print').onclick=()=>{if(current)window.print();};
  for(const key of ['traceTab','deskTab','meterTab'])el(key).addEventListener('click',()=>mode(false));
  for(const key of ['en','fr'])el(key).addEventListener('click',language);
  language(); reset();
})();

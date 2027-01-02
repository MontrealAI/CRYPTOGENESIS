"""Generate bilingual annual trend CSV and modeled sensitivity JSON."""
import csv,json
from dataclasses import replace
from decimal import Decimal
from capture_trajectory import CASES,simulate,ATOM
cases=CASES+[replace(CASES[4],name='frontier-4x-reach',slope=400,limit=400_000),replace(CASES[4],name='frontier-10x-reach',slope=1000,limit=1_000_000),replace(CASES[4],name='frontier-90pct-turnover',recirculate=9000),replace(CASES[4],name='frontier-double-cost',variable=5_000_000_000),replace(CASES[4],name='frontier-half-price',price=5_000_000_000),replace(CASES[4],name='frontier-weak-evidence',recorded=5000),replace(CASES[4],name='frontier-no-reinvestment',reinvest=0)]
header=['scenario / scénario','year / année','reached opportunities / occasions accessibles','attempted / entreprises','accepted / acceptées','collected / encaissées','entitled / droit établi','recorded / inscrites','annual net USD / valeur nette annuelle USD','cumulative net USD / valeur nette cumulée USD','annual reference pct / pourcentage annuel du référentiel','cumulative reference pct / pourcentage cumulé du référentiel','cash retained after reinvestment pct / cumul net conservé après réinvestissement (%)','participation pct / participation (%)','net retention pct / part nette conservée (%)','model SOV supply atoms / offre SOV modélisée en atomes','commitment / engagement']
sens=[]
with open('capture-trajectory-en-fr.csv','w',encoding='utf-8',newline='') as f:
 w=csv.writer(f);w.writerow(header)
 for p in cases:
  x=simulate(p);first=next((r['year'] for r in x['rows'] if Decimal(r['fraction_of_reference_percent'])>=100),None)
  for r in x['rows']:
   c=r['cumulative'];w.writerow([p.name,r['year'],r['reachable'],r['attempted'],r['accepted'],r['collected'],r['entitled'],r['recorded'],str(Decimal(r['qualified_net_cents'])/100),str(Decimal(c['qualified_net_cents'])/100),r['annual_reference_percent'],r['fraction_of_reference_percent'],r['post_reinvestment_net_cash_percent'],r['participation_percent'],r['retention_of_qualified_gross_percent'],sum(r['modeled_sov_atoms'].values()),r['commitment']])
  sens.append({'case':p.__dict__,'terminal':x['rows'][-1],'tip':x['tip'],'first_reference_multiple_1_year':first})
with open('capture-sensitivity.json','w') as f:json.dump(sens,f,indent=2)


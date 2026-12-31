"""Plot actual simulated data; no market price, forecast or investment claims."""
import csv,datetime
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.ticker import PercentFormatter
from collections import defaultdict
ROOT=Path(__file__).resolve().parent
D=defaultdict(list)
with (ROOT/'capture-fast-v2-en-fr.csv').open(encoding='utf-8') as f:
 r=csv.reader(f);next(r)
 for a in r:
  if a[1]>'2034-12':continue
  D[a[0]].append((datetime.date.fromisoformat(a[1]+'-01'),float(a[7]),float(a[9]) if a[9] else float('nan')))
colors={'FAST-TAKEOFF':'#f0bf69','faster-2-years':'#a8c8ec','few-years':'#bb9bc9','slow-safe-deployment':'#8eae9a','ten-percent-physical':'#ce8d89'}
labels={
'en':{'FAST-TAKEOFF':'Main fast takeoff','faster-2-years':'Faster transition','few-years':'Later within a few years','slow-safe-deployment':'Slower deployment','ten-percent-physical':'10% physical capacity'},
'fr':{'FAST-TAKEOFF':'Décollage rapide (principal)','faster-2-years':'Transition plus rapide','few-years':'Transition un peu plus tardive','slow-safe-deployment':'Déploiement plus lent','ten-percent-physical':'10 % de capacité physique'}}
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':12,'svg.hashsalt':'FAST-TAKEOFF-OMEGA-V2'})
for lang in ('en','fr'):
 fig,axs=plt.subplots(2,1,figsize=(13,8.5),sharex=True)
 fig.patch.set_facecolor('#160f24')
 fg='#f5ecde'; subdued='#b8afc4'
 for ax in axs:
  ax.set_facecolor('#20182f'); ax.grid(axis='y',alpha=.22,color='#bcb4c9')
  ax.spines[['top','right']].set_visible(False)
  for sp in ('bottom','left'):ax.spines[sp].set_color('#675976')
  ax.tick_params(colors=subdued);ax.yaxis.set_major_formatter(PercentFormatter(100));ax.set_ylim(0,100)
  ax.set_xlim(datetime.date(2027,1,1),datetime.date(2034,12,1))
  ax.xaxis.set_major_locator(mdates.YearLocator());ax.xaxis.set_major_formatter(mdates.DateFormatter('%Y'))
 for name,color in colors.items():
  z=D[name]
  for i,ax in enumerate(axs): ax.plot([a[0] for a in z],[a[i+1] for a in z],label=labels[lang][name],color=color,lw=3.4 if name=='FAST-TAKEOFF' else 1.6,alpha=1 if name=='FAST-TAKEOFF' else .88)
 axs[0].annotate(('41.0%') if lang=='en' else '41,0 %',xy=(datetime.date(2029,12,1),40.964),xytext=(datetime.date(2030,6,1),32),color=colors['FAST-TAKEOFF'],fontsize=13,weight='bold',arrowprops={'arrowstyle':'-','color':colors['FAST-TAKEOFF']})
 axs[1].annotate(('80.9%') if lang=='en' else '80,9 %',xy=(datetime.date(2031,12,1),80.914),xytext=(datetime.date(2032,6,1),67),color=colors['FAST-TAKEOFF'],fontsize=13,weight='bold',arrowprops={'arrowstyle':'-','color':colors['FAST-TAKEOFF']})
 axs[0].set_title('AGI: cumulative qualified net / US$15 quadrillion reference' if lang=='en' else 'AGI : valeur nette cumulée / référentiel de 15 × 10¹⁵ USD',loc='left',fontweight='bold',color=fg,pad=12)
 axs[1].set_title('ASI: trailing 12 modeled months / US$128 quintillion annual reference' if lang=='en' else 'ASI : cumul des 12 mois modélisés / référentiel annuel de 128 × 10¹⁸ USD',loc='left',fontweight='bold',color=fg,pad=12)
 fig.suptitle('FAST TAKEOFF Ω  /  CHRONOS ∞',x=.08,y=.96,ha='left',color='#f0bf69',fontsize=23,fontweight='bold')
 fig.text(.08,.911,'CONDITIONAL MODEL  •  NOT A FORECAST OR ACTUAL VALUE' if lang=='en' else 'MODÈLE CONDITIONNEL  •  NI PRÉVISION NI VALEUR RÉELLE',color=subdued,fontsize=11)
 handles,labs=axs[0].get_legend_handles_labels();leg=fig.legend(handles,labs,loc='upper left',bbox_to_anchor=(.075,.885),ncol=3,frameon=False,fontsize=10,labelcolor=fg)
 fig.text(.08,.03,'First eight modeled years. Extreme authored assumptions; alternative outcomes differ by orders of magnitude. No SOV valuation or actual settlement.' if lang=='en' else 'Huit premières années modélisées. Hypothèses extrêmes; les variantes diffèrent de plusieurs ordres de grandeur. Ni valorisation du SOV ni règlement réel.',color=subdued,fontsize=9.5)
 fig.subplots_adjust(left=.09,right=.96,top=.77,bottom=.10,hspace=.35)
 fig.savefig(ROOT/f'Fast-Takeoff-Omega-{lang.upper()}.png',dpi=180,facecolor=fig.get_facecolor(),metadata={'Description':'Hypothetical simulation, no financial forecast or actual issuance'})
 fig.savefig(ROOT/f'Fast-Takeoff-Omega-{lang.upper()}.svg',facecolor=fig.get_facecolor(),metadata={'Date':None,'Description':'Hypothetical simulation, no financial forecast or actual issuance'})
 plt.close(fig)

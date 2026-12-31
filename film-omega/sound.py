"""Edit decisions for the two soundtracks. Original recordings and orchestral cues
from the Constitution film and its trailer. No network, voice models or plug-ins."""
from pathlib import Path as P
import numpy as np, wave, subprocess as sp, re, textwrap, math
FS=24000
def samples(t):return round(t*FS)
def read(p):
    with wave.open(str(p)) as w:
        assert w.getframerate()==FS and w.getnchannels()==1 and w.getsampwidth()==2
        return np.frombuffer(w.readframes(w.getnframes()),dtype='<i2').astype(np.float32)/32768
def write(p,y):
    with wave.open(str(p),'wb') as w:
        w.setparams((y.shape[1],2,FS,0,'NONE',''))
        assert np.max(np.abs(y))<=1
        w.writeframes(np.rint(y*32767).astype('<i2').tobytes())
def stamp(t):
    m=round(t*1000);return f'{m//3600000:02d}:{m//60000%60:02d}:{m//1000%60:02d},{m%1000:03d}'
def sec(x):
    a,b,c=x.split(':');return int(a)*3600+int(b)*60+float(c.replace(',','.'))
def parse_srt(s):
    for c in re.split(r'\n\s*\n',s.strip()):
        parts=c.strip().splitlines()
        a,b=parts[1].split(' --> ')
        yield sec(a),sec(b),' '.join(' '.join(parts[2:]).split())
def subs(path,events):
    result=[]
    for j,(a,b,t) in enumerate(events):
        assert b>a>=0 and (j==0 or a>=events[j-1][1]-.0001),(a,t)
        words=t.split(' ')
        if len(t)>40:
            w=min(range(1,len(words)),key=lambda i:abs(len(' '.join(words[:i]))-len(' '.join(words[i:])))+12*(words[i-1] in ('a','the','an','le','des','du','à','une','un','la','de','et','les')))
            t=' '.join(words[:w])+'\n'+' '.join(words[w:])
        result.append(f'{j+1}\n{stamp(a)} --> {stamp(b)}\n{t}\n\n')
    path.write_text(''.join(result))
def fades(v,fi=.03,fo=.07):
    v=v.copy()
    for w,t in [(v,fi),(v[::-1],fo)]:
        n=min(len(w),samples(t))
        w[:n]*=np.sin(np.linspace(0,np.pi/2,n))**2
    return v
def whole(l):return np.concatenate([read(P(f'audio/{l}/{i:02d}.wav')) for i in range(26)])
def offset(t):return 0 if t<67.58 else 7.5 if t<72 else 13 if t<144 else 20
def master(l,where):
    src=whole(l);assert len(src)==samples(252)
    en=src if l=='en' else whole('en')
    tail=read('audio/curtain.wav')
    cues=[]
    for a,b,t in parse_srt(P(f'audio/{l}/original.srt').read_text()):
        d=offset(a)
        if l=='en' and a<1:a=1.96
        if 67.58<a<68:
            cues.extend([(75.09,76.95,'The butterfly declines.' if l=='en' else 'Le papillon refuse.'),(77.04,79.45,'Pip takes the long way round.' if l=='en' else 'Pip fait le grand détour.')])
        elif len(t)>82:
            if a<50: mark,join=(50.60 if l=='en' else 50.25),', '
            elif a<120: mark,join=116.92,'. '
            elif a<140: mark,join=137.20,' et '
            elif a<200: mark,join=192.60,', '
            else: mark,join=(241.04 if l=='en' else 241.01),'. '
            p=t.index(join)+(1 if join!=' et ' else 0)
            cues.extend([(a+d,mark+d-.04,t[:p]),(mark+d,b+d,t[p:].strip())])
        else:cues.append((a+d,b+d,t))
    # The offer and discovery play without narration. Brackets identify sound descriptions.
    cues.extend([(68.5,72.25,'[Wind in the branches. Glass chimes.]' if l=='en' else '[Le vent dans les branches. Le verre tinte.]'),
                 (80.4,84,'[Three soft taps]' if l=='en' else '[Trois petits coups]'),
                 (157.35,162.8,'[A train crosses the bridge.]' if l=='en' else '[Un train traverse le pont.]')])
    cues.sort()
    subs(where.with_suffix('.srt'),cues)
    rng=np.random.default_rng(8708)
    y=np.zeros((samples(275),2),np.float32)
    def lay(t,v,g=1,pan=0,fi=.035,fo=.06):
        v=fades(v,fi,fo)*g
        i=samples(t);z=y[i:i+len(v)];v=v[:len(z)]
        z[:,0]+=v*np.sqrt(1-pan);z[:,1]+=v*np.sqrt(1+pan)
    for start,end,dest,fi,fo in [(0,67.625,0,.01,.08),(67.625,72,75.125,.02,.36),(72,144,85,.25,.15),(144,252,164,.22,.10)]:
        lay(dest,src[samples(start):samples(end)],1,0,fi,fo)
    def clip(v,a,b):return v[samples(a):samples(b)]
    # Only isolated wordless phrases, including the harp, bell and soft piano.
    lay(67.4,clip(en,219.97,221.77),.63,.14,.45,.64)
    lay(71.82,clip(en,231.92,233.93),.77,-.1,.14,.45)
    lay(79.67,clip(en,231.92,233.86),.58,.12,.16,.55)
    lay(160.13,clip(tail,6.14,9.98),.85,.01,1.35,.32)
    lay(271.62,clip(tail,6.74,10),.48,0,.48,.82)
    # Sound design. Filtered air, branch rustle, dry knocks, two rails and wheel joints.
    def noise(t,width):
        n=samples(t);s=rng.standard_normal(n+width)
        v=np.cumsum(s)
        v=v[width:]-v[:-width];return v/v.std()
    for k in [-.7,.7]:
        lay(65.33,noise(20.35,70),.006,k,2.75,1.35)
        lay(68.92,noise(3.6,8),.0029,k,1.25,1.52)
        lay(154.54,noise(10.9,190),.014,k,3.45,2.35)
        lay(156.22,noise(8.23,18),.0075,k,3.55,2.15)
    for t,pan in [(81.55,-.31),(82.22,0),(82.96,.38)]:
        v=noise(.16,22)*np.exp(-np.linspace(0,6,samples(.16)))
        lay(t,v,.063,pan,.001,.045)
        lay(t+.081,v,.018,-pan,.002,.045)
    for j in range(13):
        t=156.73+j*.474+.0019*j*j
        g=.038*np.sin((j+1)*np.pi/14)**1.2
        for d in [0,.121]:
            v=noise(.19,68)*np.exp(-np.linspace(0,5,samples(.19)))
            lay(t+d,v,g,(j-6)/8,.003,.01)
    # Peak guard, unity slope up to -3 dB.
    a=np.abs(y);y=np.sign(y)*np.where(a>.70,.70+.17*np.tanh((a-.70)/.17),a)
    write(where.with_suffix('.wav'),y)
    return y,cues
def teaser(l,where,vertical=False):
    # Local edits of the fully mixed master. Time is in seconds.
    with wave.open('work/'+l+'.wav') as w:
        s=np.frombuffer(w.readframes(w.getnframes()),dtype='<i2').reshape((-1,2))/32768.
    src_cues=list(parse_srt(P('work/'+l+'.srt').read_text()))
    cuts=[(18,22.60,0),(236,251.97,4.75),(271.65,275,20.65)]
    if not vertical:cuts=[(18,22.60,0),(73.60,79.55,4.75),(236,251.96,10.75),(271.65,275,26.65)]
    length=24 if vertical else 30
    mix=np.zeros((samples(length),2))
    q=[]
    for a,b,c in cuts:
        z=s[samples(a):samples(b)]
        for k in range(2):mix[samples(c):samples(c)+len(z),k]=fades(z[:,k],.05,.045)
        for u,v,t in src_cues:
            if u>=a-.025 and v<=b+.025:q.append((u-a+c,min(b,v)-a+c,t))
    assert len(q)==(4 if vertical else 6),(l,q)
    write(where.with_suffix('.wav'),mix);subs(where.with_suffix('.srt'),q)
    return mix,q

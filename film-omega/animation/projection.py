"""Conform and examine the actual release files. The language soundtracks come from the approved earlier cut."""
import json, os, sys, hashlib, subprocess as sp, shutil
from pathlib import Path as P
import numpy as np
out=P('output/prints')
master=P('master')
for folder in (out,master): folder.mkdir(parents=True,exist_ok=True)
def digest(p):
    with open(p,'rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def ff(*args):
    return sp.check_output(['ffmpeg','-nostdin','-v','error','-xerror','-y',*args])
def probe(p):
    return json.loads(sp.check_output(['ffprobe','-v','error','-show_format','-show_chapters','-show_streams','-of','json',p]))
def hashstream(p,st):
    return ff('-i',p,'-map',st,'-c','copy','-f','hash','-hash','sha256','-').decode().strip()
def captions(p,i=0):
    return ff('-i',p,'-map','0:s:'+str(i),'-f','srt','-').decode().strip()
def ident(p):
    print(p,p.stat().st_size,flush=True)
    return dict(name=p.name,bytes=p.stat().st_size,sha256=digest(p))
previous=P('../screening')
legacy=json.loads((previous/'Verification.json').read_text())
art=legacy['negative']['sources']
assert len(art)==48 and all(digest(P('..')/x)==v for x,v in art.items())
assert digest('../cut.txt')==legacy['negative']['cut']
edl=[]
for line in P('../cut.txt').read_text().splitlines():
    if not line.strip(): continue
    t,i,title=line.split(maxsplit=2)
    edl.append((round(float(t)*24),i,title))
assert len(edl)==49 and edl[-1][0]==6600
langs=['EN','FR-QC']
src=[previous/f'Constitution-Omega-{j}-4K.mp4' for j in langs]
assert [digest(x) for x in src]==[f['sha256'] for f in legacy['files'][:2]]
checks={'source_revision':os.getenv("GITHUB_SHA","local"),'paintings_verified':len(art),'picture_edit_sha256':digest('../cut.txt'),'animation_source_sha256':digest('cinema.cpp'),'base_files':[ident(p) for p in src],'delivery':[]}
for k in ['web','art']:
    L=P(k+'.txt')
    bounds=[0,1296,2577,3936,5238,6600]
    L.write_text(''.join(f"file 'reel/{k}-{i}.mp4'\nduration {(b-a)/24:.9f}\n" for i,(a,b) in enumerate(zip(bounds,bounds[1:]))))
    ff('-f','concat','-safe','0','-i',L,'-map','0:v','-c','copy','-video_track_timescale','24000',k+'.mp4')
    ident(P(k+'.mp4'))
def mux(video,ids,target):
    cmd=['-i',video]
    for j in ids: cmd+=['-i',src[j]]
    cmd+=['-map','0:v:0']+sum([['-map',str(k+1)+':a:0'] for k in range(len(ids))],[])+sum([['-map',str(k+1)+':s:0'] for k in range(len(ids))],[])
    cmd+=['-map_chapters','1','-map_metadata','1','-metadata','comment=R3.18 · Animated fiction / Fiction animée · Unsigned / Non signé','-c','copy','-disposition:a:0','default','-movflags','+faststart','-video_track_timescale','24000']
    if len(ids)==2:cmd+=['-disposition:a:1','0','-metadata','title=CONSTITUTION Ω   •   The Detour   /   Le Détour']
    ff(*cmd,target)
    return target
deliver=[(mux('web.mp4',[i],out/f'The-Detour-{lang}-4K.mp4'),[i]) for i,lang in enumerate(langs)]
deliver.append((mux('art.mp4',[0,1],master/'The-Detour-EN-FR-QC-UHD.mp4'),[0,1]))
def chapters(p):
    return [(c['start_time'],c['end_time'],c['tags'].get('title','')) for c in probe(p)['chapters']]
def pcm(p,i=0):
    return ff('-i',p,'-map','0:a:'+str(i),'-ac','2','-ar','48000','-f','s16le','-')
def samples(p):
    # Every frame is decoded, downsampled and analyzed in presentation order.
    data=ff('-threads','4','-i',p,'-map','0:v:0','-vf','scale=160:90:flags=area,format=gray','-fps_mode','passthrough','-f','rawvideo','-')
    return np.frombuffer(data,dtype='u1').reshape(-1,90,160)
def measure(xs):
    assert len(xs)==6600
    answer=[]
    for (a,i,title),(b,_,_) in zip(edl,edl[1:]):
        m=xs[a:b]
        dif=np.abs(np.diff(m.astype('i2'),axis=0))
        varied=(dif.max(axis=(1,2))>0)
        peak=dif.max(axis=0)
        area=(np.ptp(m,axis=0)>15).mean()
        answer.append(dict(shot=i,label=title,start=a,stop_exclusive=b,changing_pairs=int(varied.sum()),frame_pairs=len(varied),fraction_changing_over_shot=round(float(area),4),mean_abs_change=round(float(dif.mean()),5),peak_change=int(peak.max())))
    return answer
def pts(p):
    v=sp.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_packets','-show_entries','packet=pts_time','-of','csv=p=0',p]).decode()
    a=sorted(float(l.split(',')[0]) for l in v.splitlines() if l.strip())
    assert len(a)==6600 and max(abs(x-i/24) for i,x in enumerate(a))<.001
    return len(a)
for idx,(p,idxs) in enumerate(deliver):
    d=ident(p)
    v=probe(p)
    video=v['streams'][0]
    assert [video['width'],video['height'],video['avg_frame_rate'],video['sample_aspect_ratio']]==[3840,2160,'24/1','1:1']
    assert video['pix_fmt']=='yuv420p' and video['codec_name']=='h264'
    assert abs(float(v['format']['duration'])-275)<.06
    assert len(chapters(p))==14 and chapters(p)==chapters(src[idxs[0]])
    d.update(fps=24,chapters=len(chapters(p)),resolution=[3840,2160],duration=float(v['format']['duration']),picture_hash=hashstream(p,'0:v:0'),timestamps_verified=pts(p),tracks=[])
    if idx==1:assert d['picture_hash']==checks['delivery'][0]['picture_hash']
    if idx<2:assert d['bytes']<104857600
    for n,j in enumerate(idxs):
        snd=[s for s in v['streams'] if s['codec_type']=='audio'][n]
        lang=snd['tags']['language']
        assert lang==['eng','fra'][j] and int(snd['sample_rate'])==48000 and snd['channels']==2
        mix=pcm(p,n)
        assert mix==pcm(src[j]),'The soundtrack has changed'
        peak=int(np.abs(np.frombuffer(mix,dtype='<i2').astype('i4')).max())
        assert 0<peak<32768 and abs(len(mix)/192000-275)<.055
        sub=captions(p,n)
        assert sub==captions(src[j]),'The caption edit has changed'
        assert sub.count('-->')==[63,65][j]
        d['tracks'].append(dict(language=lang,channels=2,rate=48000,pcm_sha256=hashlib.sha256(mix).hexdigest(),pcm_equal=True,peak_s16=peak,subtitle_cues=sub.count('-->'),identical_subtitles_and_timings=True))
        if idx<2: shutil.copyfile(src[j].with_suffix('.srt'),p.with_suffix('.srt'))
    print('Full decode',p,flush=True)
    m=samples(p)
    d['shots']=measure(m)
    d['decoded_frames']=len(m)
    d['unique_reduced_frames']=len(set(hashlib.sha256(x).digest() for x in m))
    d['shots_with_visible_change']=sum(1 for x in d['shots'] if x['peak_change']>=12)
    print('Decoded frames, varying shots, unique samples',len(m),d['shots_with_visible_change'],d['unique_reduced_frames'],flush=True)
    assert d['shots_with_visible_change']==48
    if idx==0:
        web=m
    elif idx==1:
        assert np.array_equal(m,web)
    else:
        errs=[float(np.abs(web[a:a+60].astype('i2')-m[a:a+60]).mean(axis=(1,2)).max()) for a in range(0,6600,60)]
        checks['max_downsampled_luma_MAE_vs_master']=round(max(errs),3)
    checks['delivery'].append(d)
# Three exposure samples from every scene of the finished compact copy.
v=[]
for (a,i,_),(b,_,_) in zip(edl,edl[1:]):
    for z in (.15,.48,.8):v.append(a+int((b-a)*z))
(out/'proof').mkdir(exist_ok=True)
ff('-i',deliver[0][0],'-vf',"select='"+'+'.join('eq(n,'+str(z)+')' for z in v)+"',scale=448:252:flags=lanczos,tile=3x4:nb_frames=12:padding=2:margin=2:color=0x0a0711",'-fps_mode','passthrough','-q:v','2',out/'proof'/'sequence-%02d.jpg')
assert len(list((out/'proof').glob('*.jpg')))==12
for f in ['Chapters.md','Index-R318.csv']:shutil.copyfile(previous/f,out/f)
for f in ['Transcript-EN.md','Transcript-FR.md']:shutil.copyfile(P('..')/f,out/f)
checks['method']='All 6600 output timestamps within 1 ms of 24 fps. Complete H.264 decodes, spatial measurements on 160 x 90 luma. Stereo PCM compared to source at 48 kHz. Embedded timed captions and chapter tables compared to the earlier cut. Frame differences measure change, not performance quality.'
for dest in [out,master]:
    (dest/'Verification.json').write_text(json.dumps(checks,indent=2,ensure_ascii=False)+'\n')
    (dest/'SHA256SUMS').write_text(''.join(digest(x)+'  '+str(x.relative_to(dest))+'\n' for x in sorted(dest.rglob('*')) if x.is_file() and x.name!='SHA256SUMS'))
    sp.run(['sha256sum','-c','SHA256SUMS'],cwd=dest,check=True)

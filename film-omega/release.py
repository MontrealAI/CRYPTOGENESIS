"""Verify what the audience receives, including every frame in both languages."""
from negative import *
from sound import *
from guide import makeguide,chapters
import shutil
out=P('screening'); tmp=P('work')
def probe(p):
    return json.loads(sp.check_output(['ffprobe','-v','error','-show_format','-show_chapters','-show_streams','-of','json',p]))
def decode(p,args):
    return sp.check_output(['ffmpeg','-nostdin','-v','error','-xerror','-threads','4','-i',p,*args,'-'])
def mux(track,root,lang,target,feature):
    src=['-i',track,'-i',root.with_suffix('.wav'),'-i',root.with_suffix('.srt')]
    title='Constitution Ω v8.8.8 ∞   |   '+('The Detour' if lang=='en' else 'Le Détour')
    iso='eng' if lang=='en' else 'fra'
    label='English' if lang=='en' else 'Français (Québec)'
    if feature:src.extend(['-f','ffmetadata','-i',root.with_suffix('.meta')])
    run([*src,'-map','0:v:0','-map','1:a:0','-map','2:s:0','-map_metadata','-1','-map_chapters','3' if feature else '-1','-metadata','title='+title,'-metadata','comment=R3.18 • Unsigned proposal / Projet non signé • Fiction','-c:v','copy','-c:a','aac','-ar','48000','-b:a','192k','-c:s','mov_text','-metadata:s:a:0','language='+iso,'-metadata:s:s:0','language='+iso,'-metadata:s:a:0','handler_name='+label,'-metadata:s:s:0','handler_name='+label+' CC','-disposition:s:0','default' if not feature else '0','-movflags','+faststart',target])
def verify(target,edit,lang,shape,reference,cues,feature,show):
    print('Verify',target,flush=True)
    info=probe(target)
    video,sound,subs=info['streams'][:3]
    expected=edit[-1][0]
    duration=expected/FPS
    assert target.stat().st_size<100000000
    assert video['codec_name']=='h264' and video['avg_frame_rate']=='24/1' and video['pix_fmt']=='yuv420p'
    assert (video['width'],video['height'])==shape and video['sample_aspect_ratio']=='1:1'
    assert int(video['nb_frames'])==expected and abs(float(info['format']['duration'])-duration)<.06
    assert sound['codec_name']=='aac' and sound['channels']==2 and sound['sample_rate']=='48000'
    iso='eng' if lang=='en' else 'fra'
    assert sound['tags']['language']==iso and subs['tags']['language']==iso
    if feature:
        assert [round(float(ch['start_time'])) for ch in info['chapters']]==chapters[:-1]
    s=list(parse_srt(decode(target,['-map','0:s:0','-f','srt']).decode()))
    assert len(s)==len(cues),(len(s),len(cues))
    sync=[]
    for (a,b,t),(c,d,l) in zip(cues,s):
        assert ' '.join(t.split())==' '.join(l.split()),(l,t)
        sync+= [abs(a-c),abs(b-d)]
    assert max(sync)<.005 and s[-1][1]<=duration+.001,max(sync)
    y=np.frombuffer(decode(target,['-map','0:a:0','-ar',str(FS),'-ac','2','-f','f32le']),dtype='<f4').reshape(-1,2)
    assert np.isfinite(y).all() and abs(len(reference)-len(y))<.05*FS
    def corr(a,b):
        a=a.astype(float).ravel();b=b.astype(float).ravel()
        return float((a*b).sum()/(1.e-12+np.sqrt((a*a).sum()*(b*b).sum())))
    ac=corr(reference,y[:len(reference)]) if len(y)>=len(reference) else corr(reference[:len(y)],y)
    assert ac>.955,ac
    asec=[]
    for j in range(0,len(reference),FS):
        z=reference[j:j+FS]
        zy=y[j:j+len(z)]
        if np.mean(z**2)>1e-8:asec.append(corr(z[:len(zy)],zy))
    print('Audio',len(y),ac,min(asec),abs(y).max())
    assert min(asec)>.82 and np.max(np.abs(y))<1.0
    # Decode every frame of each final deliverable to an RGB fingerprint, compare
    # to the expected painting and save a representative frame from each exposure.
    W,H=(64,36) if shape[0]>shape[1] else (36,64)
    scale=f'scale={W}:{H}:flags=area,format=rgb24'
    args=['-map','0:v:0','-vf',scale,'-fps_mode','passthrough','-f','rawvideo']
    pixels=np.frombuffer(decode(target,args),dtype=np.uint8).reshape((-1,H,W,3))
    assert len(pixels)==expected,len(pixels)
    errors=[];shotlog=[];centers=[];changes=[]
    for (a,i,name),(b,_,_) in zip(edit,edit[1:]):
        f=next(P('images').glob(i+'.*'))
        orig=np.frombuffer(decode(f,args),dtype=np.uint8).reshape(H,W,3)
        delta=np.abs(pixels[a:b].astype(np.float32)-orig)
        mae=delta.mean(axis=(1,2,3))
        errors.extend(mae)
        if a:changes.append(float(np.abs(pixels[a].astype(float)-pixels[a-1]).mean()))
        assert float(mae.max())<13,(i,float(mae.max()))
        centers.append((a+b)//2)
        shotlog.append([a,b-1,i,name,round(float(mae.max()),3)])
    assert min(changes)>1,changes
    if show:
        f=out/(target.stem+'-frames.jpg')
        cols=4 if feature else 3
        h=153 if feature else (448 if W<H else 180)
        w=272 if feature else (252 if W<H else 320)
        v='select='+'+'.join('eq(n\\,'+str(i)+')' for i in centers)
        v+=f',scale={w}:{h}:flags=lanczos,tile={cols}x{math.ceil(len(centers)/cols)}:padding=3:margin=3:color=0x0b091a'
        run(['-threads','4','-i',target,'-map','0:v:0','-vf',v,'-an','-frames:v','1','-update','1','-q:v','3',f])
    result=dict(file=target.name,bytes=target.stat().st_size,sha256=digest(target),codec=video['codec_name'],dimensions=shape,fps=24,play_seconds=duration,chapter_count=len(info['chapters']),AAC=iso,sample_rate=48000,stereo=True,audio_peak_dBFS=round(20*math.log10(float(np.max(abs(y)))),2),audio_correlation=round(ac,5),minimum_one_second_correlation=round(min(asec),5),compared_seconds=len(asec),subtitle_cues=len(s),max_subtitle_error_ms=round(max(sync)*1000,2),decoded_frames=len(pixels),max_frame_mean_abs_RGB_error_8bit=round(float(max(errors)),3),min_picture_change=round(min(changes),2),shot_columns=['frame_in','last_frame','painting','scene','worst_RGB_MAE'],shots=shotlog)
    print('Verified',result['file'],result['bytes'],result['decoded_frames'],result['max_frame_mean_abs_RGB_error_8bit'])
    return result
def main():
    tmp.mkdir(exist_ok=True);out.mkdir(exist_ok=True)
    makeguide(out)
    meta=json.loads(P('negative/identity.json').read_text())
    assert digest('cut.txt')==meta['cut']
    assert all(digest(p)==d for p,d in meta['sources'].items())
    assert digest('negative/positive.mp4')==meta['picture']
    data=dict(negative=meta,verification_commit=os.getenv('GITHUB_SHA','local'),files=[])
    shutil.copy('edition/reference.json',out/'source-identities.json')
    paths={'en':'EN','fr':'FR-QC'}
    for variant,shape,edit in [('Constitution-Omega',(3840,2160),parse()),('Trailer',(1920,1080),[(0,'09','Light'),(63,'10','The question'),(114,'03','The offer'),(148,'05','The refusal'),(192,'06','A detour'),(258,'29','One sail'),(381,'30','One star'),(507,'31','The drop'),(574,'32','The view'),(639,'33','Title'),(720,'00','End')]),('Vertical',(1080,1920),[(0,'51','Spark'),(114,'52','One star'),(371,'51','One decision'),(496,'53','The Detour'),(576,'00','End')])]:
        feature=variant=='Constitution-Omega'
        if feature:track=P('negative/positive.mp4')
        else:
            track=tmp/(variant+'.mp4')
            conform(edit,*shape,track,17)
        for lang,tag in paths.items():
            root=tmp/(lang if feature else f'{lang}-{variant}')
            target=out/(variant+'-'+tag+('-4K' if feature else '')+'.mp4')
            mix,cues=master(lang,root) if feature else teaser(lang,root,variant=='Vertical')
            mux(track,root,lang,target,feature)
            shutil.copy(root.with_suffix('.srt'),target.with_suffix('.srt'))
            data['files'].append(verify(target,edit,lang,shape,mix,cues,feature,lang=='en'))
    # Two short listening reels cut from final AAC, exclusively for checkback.
    for l in ('EN','FR-QC'):
        groups=['atrim=start='+str(a)+':end='+str(b)+',asetpts=PTS-STARTPTS' for a,b in [(66.5,85.7),(156.45,164.7),(271.05,275)]]
        flt='[0:a]asplit=3[x0][x1][x2];'+';'.join('[x'+str(i)+']'+f+'[y'+str(i)+']' for i,f in enumerate(groups))+';[y0][y1][y2]concat=n=3:v=0:a=1[listen]'
        run(['-i',out/('Constitution-Omega-'+l+'-4K.mp4'),'-filter_complex',flt,'-map','[listen]','-ar','14000','-ac','1','-c:a','pcm_s16le',out/('QC-'+l+'.wav')])
    (out/'Verification.json').write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n')
    (out/'SHA256SUMS').write_text(''.join(f'{digest(p)}  {p.name}\n' for p in sorted(out.iterdir()) if p.is_file() and p.name!='SHA256SUMS'))
if __name__=='__main__':main()

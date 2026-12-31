"""Conform full paintings to a locked frame and encode one shared picture track."""
from pathlib import Path as P
import json, subprocess as sp, tempfile, hashlib, time, os
FPS=24
def digest(p):return hashlib.sha256(P(p).read_bytes()).hexdigest()
def run(cmd):
    sp.run(['ffmpeg','-v','error','-xerror','-y','-nostdin',*map(str,cmd)],check=True)
def parse():
    x=[i.split(' ',2) for i in P('cut.txt').read_text().strip().splitlines()]
    assert all(float(t)*FPS==round(float(t)*FPS) for t,_,_ in x)
    return [(round(float(t)*FPS),i,n) for t,i,n in x]
def conform(edit,width,height,where,crf=17):
    with tempfile.TemporaryDirectory() as d:
        d=P(d)
        lines=['ffconcat version 1.0']
        src={}
        begins=[]
        for j,((start,i,n),(end,_,_)) in enumerate(zip(edit,edit[1:])):
            assert end>start
            f=next(P('images').glob(i+'.*'))
            dest=d/(i+'.png')
            if not dest.is_file():
                run(['-i',f,'-vf',f'scale={width}:{height}:force_original_aspect_ratio=increase:flags=lanczos+accurate_rnd,crop={width}:{height},setsar=1,format=rgb24','-compression_level','1','-frames:v','1','-update','1',dest])
            lines.extend([f"file '{dest}'",'option framerate 24',f'duration {(end-start)/FPS:.9f}'])
            src[str(f)]=digest(f)
            begins.append(f'{start/FPS:.8f}')
            print(start,end,i,n,flush=True)
        lines+=lines[-3:-1]
        (d/'list.txt').write_text('\n'.join(lines)+'\n')
        for quality in [crf,crf+3,crf+6]:
            run(['-f','concat','-safe','0','-i',d/'list.txt','-vf','scale=in_range=full:out_range=tv:out_color_matrix=bt709:flags=accurate_rnd+full_chroma_int,format=yuv420p,setsar=1,fps=24','-color_range','tv','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-frames:v',edit[-1][0],'-an','-c:v','libx264','-threads','4','-preset','veryfast','-tune','stillimage','-crf',quality,'-x264-params','bframes=0:scenecut=0:rc-lookahead=4:weightp=0:keyint=500:ref=1','-force_key_frames',','.join(begins),'-video_track_timescale','24000',where])
            print('Picture bytes',where.stat().st_size,'crf',quality)
            if where.stat().st_size<88000000:break
        assert where.stat().st_size<88000000
        probe=json.loads(sp.check_output(['ffprobe','-v','error','-show_streams','-of','json',where]))['streams'][0]
        print('Track',probe['width'],probe['height'],probe['nb_frames'],probe['avg_frame_rate'])
        assert int(probe['nb_frames'])==edit[-1][0] and probe['avg_frame_rate']=='24/1'
        return dict(picture=digest(where),crf=quality,sources=src)
if __name__=='__main__':
    edit=parse()
    assert sorted(int(i) for f,i,n in edit)==list(range(49))
    P('negative').mkdir(exist_ok=True)
    t=time.time()
    meta=conform(edit,3840,2160,P('negative/positive.mp4'))
    meta.update(cut=digest('cut.txt'),source_commit=os.getenv('GITHUB_SHA','local'))
    P('negative/identity.json').write_text(json.dumps(meta,indent=2)+'\n')
    print('Conform time',round(time.time()-t),'s')

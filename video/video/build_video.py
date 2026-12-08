"""Assemble master visuals, actual browser video, neural narration and timed captions."""
import json, math, subprocess, wave, sys
from pathlib import Path
import imageio_ffmpeg
P=Path(__file__).resolve().parent
FF=imageio_ffmpeg.get_ffmpeg_exe()
LEAD=.35
def run(args):
    subprocess.run([FF,'-hide_banner','-loglevel','error','-y',*args],check=True,cwd=P)
def stamp(t,ass=False):
    units=100 if ass else 1000; n=round(t*units)
    h,n=divmod(n,3600*units);m,n=divmod(n,60*units);s,sub=divmod(n,units)
    return f'{h}:{m:02}:{s:02}.{sub:02}' if ass else f'{h:02}:{m:02}:{s:02},{sub:03}'
def captions(s):
    events=json.loads((P/'audio'/f"scene-{s['id']:02}.words.json").read_text())
    normalize=lambda text:''.join(c.lower() for c in text if c.isalnum())
    original=s['narration'].split()
    assert normalize(s['narration'])==normalize(''.join(e['text'] for e in events))
    positions=[];cursor=0
    for e in events:
        end=cursor+len(normalize(e['text']));positions.append((cursor,end,e));cursor=end
    words=[];cursor=0
    for text in original:
        end=cursor+len(normalize(text))
        matching=[e for a,b,e in positions if a<end and b>cursor]
        first,last=matching[0],matching[-1]
        words.append({'text':text,'offset':first['offset'],'duration':last['offset']+last['duration']-first['offset']})
        cursor=end
    groups=[];current=[]
    for w in words:
        if current and (len(current)>=9 or len(' '.join(x['text'] for x in current))+len(w['text'])>63):
            groups.append(current);current=[]
        current.append(w)
    if current:groups.append(current)
    result=[]
    for i,g in enumerate(groups):
        a=LEAD+g[0]['offset']/1e7
        end=LEAD+(g[-1]['offset']+g[-1]['duration'])/1e7+.17
        if i+1<len(groups):end=min(end,LEAD+groups[i+1][0]['offset']/1e7-.015)
        b=min(s['duration']-.15,end)
        assert 0<=a<b<=s['duration'],(s['id'],a,b)
        result.append((a,b,' '.join(w['text'] for w in g)))
    return result
def write_ass(file,rows):
    header='''[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
WrapStyle: 0
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Arial,37,&H00FFFFFF,&H00FFFFFF,&H0009090B,&H0009090B,0,0,0,0,100,100,0,0,1,2,0,2,80,80,22,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
'''
    file.write_text(header+'\n'.join(f'Dialogue: 0,{stamp(a,True)},{stamp(b,True)},Default,,0,0,0,,{t}' for a,b,t in rows),encoding='utf-8')
def main():
    scenes=json.loads((P/'scenes.json').read_text())
    receipts=json.loads((P/'audio/narration_receipt.json').read_text())
    for s,r in zip(scenes,receipts):
        assert s['id']==r['id']
        s['duration']=max(s['duration'],math.ceil((r['audio_seconds']+LEAD+.35)*30)/30)
    # Preserve a 4:50 target by taking excess from the longest existing pauses.
    excess=sum(s['duration'] for s in scenes)-290
    for s,r in sorted(zip(scenes,receipts),key=lambda pair:pair[0]['duration']-pair[1]['audio_seconds'],reverse=True):
        if excess<=0:break
        take=min(excess,max(0,s['duration']-r['audio_seconds']-1.05))
        take=math.floor(take*30)/30;s['duration']-=take;excess-=take
    assert 280<=sum(s['duration'] for s in scenes)<=295
    offset=0;allsubs=[];raw=P/'.build/narration-raw.wav'
    with wave.open(str(raw),'wb') as out:
        out.setparams((1,2,48000,0,'NONE','not compressed'))
        for s in scenes:
            s['start']=round(offset,6);rows=captions(s)
            write_ass(P/'rendered'/f"scene-{s['id']:02}.ass",rows)
            allsubs.extend((a+offset,b+offset,t) for a,b,t in rows)
            frames=round(s['duration']*48000);lead=round(LEAD*48000)
            with wave.open(str(P/'audio'/f"scene-{s['id']:02}.wav")) as a:
                assert a.getframerate()==48000 and a.getnchannels()==1 and a.getsampwidth()==2
                data=a.readframes(a.getnframes())
            assert len(data)//2+lead<=frames
            out.writeframes(bytes(lead*2)+data+bytes((frames-lead-len(data)//2)*2))
            offset+=s['duration']
    (P/'rendered/timeline.json').write_text(json.dumps(scenes,indent=2))
    (P/'NeuroRoute_Subtitles.srt').write_text('\n\n'.join(f'{i}\n{stamp(a)} --> {stamp(b)}\n{t}' for i,(a,b,t) in enumerate(allsubs,1))+'\n',encoding='utf-8')
    run(['-i',str(raw),'-af','loudnorm=I=-16:TP=-1.5:LRA=11','-ar','48000','-ac','1',str(P/'NeuroRoute_Narration.wav')])
    for s in scenes:
        id=s['id'];dur=s['duration'];out=P/'rendered'/f'scene-{id:02}.mp4'
        selected=next((arg.split('=')[1] for arg in sys.argv if arg.startswith('--scene=')),None)
        if selected and str(id)!=selected:
            assert out.exists(),f'Existing rendered scene {id} required for targeted replacement'
            continue
        args=[];filters=[]
        if s['visual']=='browser':
            args=['-i',str(P/'recordings'/f'scene-{id}.webm')]
            filters.append('[0:v]crop=1280:640:320:0,scale=1920:960:flags=lanczos,pad=1920:1080:0:48:color=0x09090b,fps=30,tpad=stop_mode=clone:stop_duration=6,setsar=1[base]')
            label=f'LOCAL APPLICATION  |  SIMULATED  |  {s["title"]}'
        else:
            files=[P/'assets/title.png'] if id==1 else [P/'assets'/f'slide_{n:02}.png' for n in s['slides']]
            for f in files:args+=['-loop','1','-framerate','30','-i',str(f)]
            if len(files)==2:
                filters.append(f'[0:v][1:v]xfade=transition=fade:duration=0.4:offset={dur/2-.2},setsar=1[base]')
            elif id==1:
                filters.append(f"[0:v]scale=3840:2160,zoompan=z='1+0.008*on/{dur*30}':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d=1:s=1920x1080:fps=30,setsar=1[base]")
            else:filters.append('[0:v]setsar=1[base]')
            label='NEUROROUTE  |  AI-synthesized male narration' if id in [1,9] else 'NEUROROUTE  |  SpectoV National Hackathon 2026'
        labelpath=P/'rendered'/f'label-{id}.txt';labelpath.write_text(label,encoding='utf-8')
        # A dedicated subtitle strip protects source content; master footnotes remain in original deck.
        filters.append(f"[base]drawbox=x=0:y=1008:w=1920:h=72:color=0x09090b:t=fill,drawbox=x=0:y=0:w=1920:h=40:color=0x09090b:t=fill,drawtext=fontfile='C\\:/Windows/Fonts/arial.ttf':textfile=rendered/label-{id}.txt:fontcolor=0xa1a1aa:fontsize=20:x=38:y=12,ass=rendered/scene-{id:02}.ass,fade=t=in:st=0:d=0.18:color=0x09090b,fade=t=out:st={dur-.18}:d=0.18:color=0x09090b,format=yuv420p[v]")
        run([*args,'-filter_complex_threads','2','-filter_complex',';'.join(filters),'-map','[v]','-t',str(dur),'-an','-c:v','libx264','-preset','fast','-crf','19','-maxrate','4M','-bufsize','8M','-threads','4','-r','30','-pix_fmt','yuv420p',str(out)])
        print(f'Scene {id} encoded: {dur:.2f}s',flush=True)
    listing=P/'rendered/concat.txt';listing.write_text('\n'.join(f"file 'scene-{s['id']:02}.mp4'" for s in scenes))
    run(['-f','concat','-safe','0','-i',str(listing),'-i',str(P/'NeuroRoute_Narration.wav'),'-map','0:v:0','-map','1:a:0','-c:v','copy','-c:a','aac','-b:a','160k','-ar','48000','-movflags','+faststart','-t',str(offset),str(P/'NeuroRoute_Demo_Video.mp4')])
    print(json.dumps({'seconds':offset,'subtitles':len(allsubs),'browser_seconds':sum(s['duration'] for s in scenes if s['visual']=='browser'),'bytes':(P/'NeuroRoute_Demo_Video.mp4').stat().st_size}),flush=True)
if __name__=='__main__':main()

"""Decode the actual final output, measure streams/audio, inspect sampled frames."""
import hashlib,json,re,subprocess,wave
from pathlib import Path
import cv2,numpy as np,imageio_ffmpeg
from PIL import Image,ImageDraw,ImageFont
P=Path(__file__).resolve().parent
def main():
    video=P/'NeuroRoute_Demo_Video.mp4';assert video.stat().st_size>1000000
    atoms=[]
    with video.open('rb') as f:
        while f.tell()<video.stat().st_size:
            head=f.read(8);assert len(head)==8
            size=int.from_bytes(head[:4],'big');kind=head[4:].decode('ascii');atoms.append(kind)
            header=8
            if size==1:size=int.from_bytes(f.read(8),'big');header=16
            assert size>=header
            f.seek(size-header,1)
    assert atoms.index('moov')<atoms.index('mdat')
    ff=imageio_ffmpeg.get_ffmpeg_exe()
    decoded=subprocess.run([ff,'-hide_banner','-nostats','-i',str(video),'-f','null','-'],capture_output=True,text=True)
    (P/'rendered/decode.log').write_text(decoded.stderr)
    assert decoded.returncode==0 and 'Video: h264' in decoded.stderr and 'Audio: aac' in decoded.stderr
    assert not re.search(r'corrupt|Error while|Invalid data',decoded.stderr,re.I)
    cap=cv2.VideoCapture(str(video));w=int(cap.get(cv2.CAP_PROP_FRAME_WIDTH));h=int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT));fps=cap.get(cv2.CAP_PROP_FPS);frames=int(cap.get(cv2.CAP_PROP_FRAME_COUNT));duration=frames/fps
    assert (w,h)==(1920,1080) and abs(fps-30)<.001 and 280<=duration<=295
    timeline=json.loads((P/'rendered/timeline.json').read_text());samples=[];images=[]
    times=[]
    for s in timeline:
        local=[3,s['duration']*.6] if s['visual']!='browser' else ([3,12,32,42] if s['id']==5 else [4,15,26,38] if s['id']==6 else [4,14,25,34,46,54])
        for t in local:
            if t>s['duration']-.4:continue
            times.append((s['id'],s['start']+t))
    for scene,t in times:
        cap.set(cv2.CAP_PROP_POS_MSEC,t*1000);ok,frame=cap.read();assert ok
        f=P/'validation_frames'/f'scene-{scene:02}-{t:06.2f}.png';cv2.imwrite(str(f),frame)
        variance=float(frame.var());assert variance>5
        samples.append({'scene':scene,'seconds':t,'variance':variance,'file':str(f.relative_to(P))});images.append((scene,t,Image.fromarray(cv2.cvtColor(frame,cv2.COLOR_BGR2RGB))))
    edges=[s['start'] for s in timeline]+[duration];blank=[]
    for second in range(1,int(duration)):
        if min(abs(second-e) for e in edges)<.35:continue
        cap.set(cv2.CAP_PROP_POS_MSEC,second*1000);ok,frame=cap.read();assert ok
        if frame.var()<1:blank.append(second)
    cap.release();assert not blank,blank
    with wave.open(str(P/'NeuroRoute_Narration.wav')) as a:
        rate=a.getframerate();data=np.frombuffer(a.readframes(a.getnframes()),dtype='<i2').astype(np.float64)/32768
    peak=float(np.max(np.abs(data)));clipped=int(np.sum(np.abs(data)>=.999));assert clipped==0
    pcm=subprocess.run([ff,'-v','error','-i',str(video),'-vn','-ac','1','-ar','48000','-f','s16le','-'],capture_output=True,check=True).stdout
    decoded_audio=np.frombuffer(pcm,dtype='<i2').astype(np.float64)/32768
    aac_peak=float(np.max(np.abs(decoded_audio)));aac_clipped=int(np.sum(np.abs(decoded_audio)>=.999));assert aac_clipped==0
    silent=[];block=int(rate*.1);active=[]
    for i in range(0,len(data)-block,block):active.append(np.sqrt(np.mean(data[i:i+block]**2))>.001)
    begin=None
    for i,v in enumerate(active+[True]):
        if not v and begin is None:begin=i*.1
        if v and begin is not None:
            if i*.1-begin>1:silent.append({'start':round(begin,2),'duration':round(i*.1-begin,2)})
            begin=None
    srt=(P/'NeuroRoute_Subtitles.srt').read_text(encoding='utf-8');blocks=srt.strip().split('\n\n');last=-1
    def seconds(st):
        h,m,s,ms=map(int,re.split('[:,]',st));return h*3600+m*60+s+ms/1000
    for b in blocks:
        lines=b.splitlines();a,z=map(seconds,lines[1].split(' --> '));assert 0<=a<z<=duration and a>=last-.001;last=z
    cols=4;cw,ch=480,300;sheet=Image.new('RGB',(cols*cw,((len(images)+cols-1)//cols)*ch),'#09090b');d=ImageDraw.Draw(sheet);font=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',18)
    for i,(scene,t,img) in enumerate(images):
        x=(i%cols)*cw;y=(i//cols)*ch;sheet.paste(img.resize((480,270)),(x,y));d.text((x+8,y+275),f'Scene {scene:02} | {t:.2f}s',font=font,fill='white')
    sheet.save(P/'validation_frames/contact-sheet.jpg',quality=93)
    result={'duration_seconds':duration,'width':w,'height':h,'fps':fps,'frame_count':frames,'video_codec':'h264','pixel_format':'yuv420p' if 'yuv420p' in decoded.stderr else 'unknown','audio_codec':'aac','audio_rate':rate,'size_bytes':video.stat().st_size,'size_MiB':video.stat().st_size/1024**2,'full_decode_exit_code':decoded.returncode,'sampled_blank_seconds':blank,'representative_frames':samples,'subtitle_count':len(blocks),'subtitle_validation':'ordered, nonoverlapping, within timeline; real Edge word boundaries','audio_peak_dbfs':20*np.log10(peak),'clipped_samples':clipped,'silences_over_one_second':silent,'audio_duration_seconds':len(data)/rate,'sha256':hashlib.sha256(video.read_bytes()).hexdigest(),'browser_seconds':sum(s['duration'] for s in timeline if s['visual']=='browser'),'subjective_audio_review':'Not available to agent; participant listening review required'}
    assert result['pixel_format']=='yuv420p' and abs(result['audio_duration_seconds']-duration)<.1
    result.update({'decoded_aac_peak_dbfs':20*np.log10(aac_peak),'decoded_aac_clipped_samples':aac_clipped,'mp4_atoms':atoms,'faststart_verified':True})
    (P/'rendered/validation.json').write_text(json.dumps(result,indent=2))
    print(json.dumps({k:v for k,v in result.items() if k not in ['representative_frames','silences_over_one_second']},indent=2))
if __name__=='__main__':main()

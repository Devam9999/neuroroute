"""Free Edge neural TTS with actual word timing; no participant voice cloning."""
import asyncio, hashlib, json, subprocess, sys, wave
from pathlib import Path
P = Path(__file__).resolve().parent
sys.path.insert(0, str(P / '.build' / 'tools'))
sys.path.insert(0, 'B:/SpectoVX/.tmp/video-tools')
import edge_tts, imageio_ffmpeg
FF = imageio_ffmpeg.get_ffmpeg_exe()
VOICE = 'en-IN-PrabhatNeural'
RATE = '+4%'

async def synth(text, file, voice=VOICE):
    words = []
    with file.open('wb') as output:
        async for chunk in edge_tts.Communicate(text, voice, rate=RATE, boundary='WordBoundary').stream():
            if chunk['type'] == 'audio': output.write(chunk['data'])
            elif chunk['type'] == 'WordBoundary': words.append(chunk)
    assert file.stat().st_size > 1000 and words
    file.with_suffix('.words.json').write_text(json.dumps(words, indent=2), encoding='utf-8')

async def main():
    voices = await edge_tts.list_voices()
    selected = next(v for v in voices if v['ShortName'] == VOICE)
    assert selected['Gender'] == 'Male'
    (P/'audio/voice_metadata.json').write_text(json.dumps(selected, indent=2))
    if '--probe' in sys.argv:
        sample = 'NeuroRoute makes every inference decision visible. A simple fact takes the fast path. An uncertain policy question can escalate to a stronger route.'
        for name in [VOICE, 'en-US-GuyNeural']:
            await synth(sample, P/'audio'/f'sample-{name}.mp3', name)
            print(f'Generated male neural sample: {name}', flush=True)
        return
    receipt = []
    for s in json.loads((P/'scenes.json').read_text(encoding='utf-8')):
        f = P/'audio'/f"scene-{s['id']:02}.mp3"
        digest = hashlib.sha256((VOICE+RATE+s['narration']).encode()).hexdigest()
        key = f.with_suffix('.sha256')
        if not (f.exists() and key.exists() and key.read_text() == digest):
            for attempt in range(3):
                try:
                    await asyncio.wait_for(synth(s['narration'], f), timeout=75)
                    break
                except Exception:
                    if attempt == 2: raise
                    await asyncio.sleep(2)
            key.write_text(digest)
        wav = f.with_suffix('.wav')
        subprocess.run([FF,'-v','error','-y','-i',str(f),'-ar','48000','-ac','1',str(wav)],check=True)
        with wave.open(str(wav)) as audio: duration=audio.getnframes()/audio.getframerate()
        receipt.append({'id':s['id'],'audio_seconds':duration,'allocated_seconds':s['duration'],'voice':VOICE,'rate':RATE})
        print(f"Scene {s['id']}: {duration:.2f}s / {s['duration']}s", flush=True)
    (P/'audio/narration_receipt.json').write_text(json.dumps(receipt,indent=2))

if __name__ == '__main__': asyncio.run(main())

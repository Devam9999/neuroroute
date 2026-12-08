"""Reuse actual master renders; create a disclosed video-only identity-safe title."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import shutil,json
P=Path(__file__).resolve().parent
def font(size,bold=False): return ImageFont.truetype('C:/Windows/Fonts/arial'+('bd' if bold else '')+'.ttf',size)
def main():
    for number in [2,4,5,8,10,17,19,20]:
        shutil.copy2(P.parent/f'presentation/rendered/slide_{number:02}.png',P/'assets'/f'slide_{number:02}.png')
    title=Image.open(P.parent/'presentation/rendered/slide_01.png').convert('RGB')
    d=ImageDraw.Draw(title)
    # Only the video title variant omits unavailable private registration fields.
    d.rectangle((90,790,1140,1010),fill=(9,9,11))
    d.text((98,810),'Genuine local demo  /  built-in simulation engine',font=font(29),fill='#a1a1aa')
    d.text((98,868),'AI-synthesized male narration',font=font(27),fill='#10b981')
    d.text((98,945),'Text inference  |  evidence  |  bounded escalation',font=font(25),fill='#a1a1aa')
    title.save(P/'assets/title.png')
    thumb=title.resize((1280,720),Image.Resampling.LANCZOS)
    d=ImageDraw.Draw(thumb);d.rectangle((55,510,780,680),fill=(9,9,11))
    d.text((65,535),'WATCH THE PATHWAY CHANGE',font=font(29,True),fill='#10b981')
    d.text((65,590),'Real application demo  /  SNH\u201926',font=font(25),fill='#d4d4d8')
    thumb.save(P/'NeuroRoute_Thumbnail.png')
    assert title.size==(1920,1080) and thumb.size==(1280,720)
    print('Prepared master-derived visuals and thumbnail')
if __name__=='__main__': main()

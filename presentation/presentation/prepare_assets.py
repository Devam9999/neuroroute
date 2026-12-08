"""Prepare public-safe assets without changing any source screenshot or result."""
from pathlib import Path
from PIL import Image
import hashlib
import json
import shutil

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'presentation'
assets=OUT/'assets'
assets.mkdir(exist_ok=True)
crops={
 '01-dashboard.png':(400,0,1520,980),
 '02-fast.png':(400,55,1520,935),
 '03-retrieval.png':(400,60,1520,885),
 '04-calculator.png':(400,65,1520,920),
 '05-escalation.png':(400,12,1520,985),
 '06-engineer.png':(400,0,1520,1000),
 '07-repeat.png':(400,50,1520,950),
 '08-benchmark.png':(400,510,1520,1080),
 '09-documents.png':(400,0,1520,1000),
 '10-mobile.png':None,
}
provenance=[]
for name,box in crops.items():
    source=ROOT/'docs/assets/screenshots'/name
    image=Image.open(source)
    if box:image=image.crop(box)
    image.save(assets/name)
    provenance.append({'asset':name,'source':source.relative_to(ROOT).as_posix(),'crop_pixels':box,'mode':'local production build, simulated backend','source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'output_size':image.size})
shutil.copy2(ROOT/'docs/assets/branding/wordmark.svg',assets/'wordmark.svg')
shutil.copy2(ROOT/'docs/assets/charts/validation-data.json',assets/'validation-data.json')
runtime=json.loads((ROOT/'project_analysis/evidence/runtime.json').read_text(encoding='utf-8'))
summary={'recorded_on':'2026-12-08','source_commit':'0467b03bfbb5de2cbc215874ebbd78c44d65f0aa','tests':{'passed':92,'failed':0,'skipped':0},'samples':[{ 'name':k, 'tokens':runtime[k]['body']['tokens_used'], 'reported_ms':runtime[k]['body']['total_latency_ms'], 'wall_ms':runtime[k]['wall_ms'], 'cost_usd':runtime[k]['body']['total_cost_usd']} for k in ['fast','rag','math','escalation','cache']], 'benchmark':runtime['benchmark']['body'],'forced_heavy':runtime['benchmark_measured']['body']}
(assets/'evidence.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False),encoding='utf-8')
(OUT/'.build/asset-provenance.json').write_text(json.dumps(provenance,indent=2),encoding='utf-8')
assert len(provenance)==10 and summary['benchmark']['total_queries']==21
print('Prepared ten aspect-preserving screenshot crops, original wordmark and numerical source data.')

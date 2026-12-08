"""Validate actual PPTX/PDF structure, editability, provenance, QR codes and source preservation."""
from pathlib import Path
from zipfile import ZipFile
from io import BytesIO
import hashlib
import json
import re
import subprocess
import xml.etree.ElementTree as ET
from PIL import Image, ImageDraw
from pypdf import PdfReader
import cv2
import pypdfium2 as pdfium

R=Path(__file__).resolve().parent
ROOT=R.parent
NS={'a':'http://schemas.openxmlformats.org/drawingml/2006/main','p':'http://schemas.openxmlformats.org/presentationml/2006/main','c':'http://schemas.openxmlformats.org/drawingml/2006/chart'}
results={'slides':[],'qr':[],'issues':[],'checks':{}}
meta=json.loads((R/'content.json').read_text(encoding='utf-8'))
with ZipFile(R/'NeuroRoute_Master_Presentation.pptx') as z:
    assert z.testzip() is None
    for n in z.namelist():
        if n.endswith(('.xml','.rels')):ET.fromstring(z.read(n))
    paths=sorted([n for n in z.namelist() if re.fullmatch(r'ppt/slides/slide\d+\.xml',n)],key=lambda x:int(re.search(r'(\d+)\.xml',x)[1]))
    assert len(paths)==25
    alltext=[]
    for i,p in enumerate(paths,1):
        root=ET.fromstring(z.read(p));txt='\n'.join(x.text or '' for x in root.findall('.//a:t',NS));alltext.append(txt)
        assert meta[i-1]['title'] in txt or i==1
        assert not any(x in txt for x in ['Task 01','Task 02','Task 03','WebIntentOS','DataShadow'])
        neg=[x.attrib for x in root.findall('.//a:ext',NS) if int(x.get('cx','0'))<0 or int(x.get('cy','0'))<0]
        assert not neg,(i,neg)
        notes=ET.fromstring(z.read(f'ppt/notesSlides/notesSlide{i}.xml'))
        note_text='\n'.join(x.text or '' for x in notes.findall('.//a:t',NS))
        assert 'What to say:' in note_text and 'Sources' in note_text and 'Potential judge question:' in note_text
        result={'slide':i,'editable_shapes':len(root.findall('.//p:sp',NS)),'native_tables':len(root.findall('.//a:tbl',NS)),'native_charts':len(root.findall('.//c:chart',NS)),'images':len(root.findall('.//p:pic',NS)),'notes_characters':len(note_text)}
        results['slides'].append(result)
    combined='\n'.join(alltext)
    for pattern in [r'AIza[0-9A-Za-z_-]{30,}',r'gh[pousr]_[A-Za-z0-9]{20,}',r'sk-(?:proj-)?[A-Za-z0-9_-]{30,}',r'-----BEGIN .*PRIVATE KEY',r'[A-Z]:[\\/](?:Users|neuroroute)']:
        assert not re.search(pattern,combined),pattern
    results['checks']['native_chart_count']=sum(x['native_charts'] for x in results['slides'])
    results['checks']['native_table_count']=sum(x['native_tables'] for x in results['slides'])
    assert results['checks']['native_chart_count']==2
    for name in [n for n in z.namelist() if n.endswith('.xlsx')]:
        with ZipFile(BytesIO(z.read(name))) as wb:
            assert b'Source: NeuroRoute' in wb.read('xl/worksheets/sheet1.xml')
            assert b'Geneva' not in wb.read('xl/styles.xml')
    # Verify the cached plotted values, not only the chart's existence.
    c1=ET.fromstring(z.read('ppt/charts/chart1.xml'))
    values=[float(x.text) for x in c1.findall('.//c:val/c:numRef/c:numCache/c:pt/c:v',NS)]
    expected=[4.37961,5.79726]
    assert len(values)==2 and all(abs(x-y)<1e-9 for x,y in zip(values,expected)),values
    results['checks']['chart1_values_musd']=values
    results['checks']['identity_placeholders']=[i for i,t in enumerate(alltext,1) if '[owner to complete]' in t]
    assert results['checks']['identity_placeholders']==[1]

pdf=PdfReader(R/'NeuroRoute_Master_Presentation.pdf')
assert len(pdf.pages)==25
assert '24.45%' in pdf.pages[16].extract_text()
results['checks']['pdf_pages']=len(pdf.pages)
results['checks']['pdf_links']=sum(len(p.get('/Annots',[])) for p in pdf.pages)
pngs=sorted((R/'rendered').glob('slide_*.png'))
assert len(pngs)==25
for p in pngs:
    with Image.open(p) as im:assert im.size==(1920,1080)

# Actual final PDF rendering for review, separate from PowerPoint's PNG exports.
pdfdir=R/'.build/pdf_rendered';pdfdir.mkdir(exist_ok=True)
doc=pdfium.PdfDocument(str(R/'NeuroRoute_Master_Presentation.pdf'))
for i in range(len(doc)):
    page=doc[i];bitmap=page.render(scale=2);im=bitmap.to_pil();im.save(pdfdir/f'slide_{i+1:02d}.png');bitmap.close();page.close()
doc.close()
def contact(paths,out):
    im=Image.new('RGB',(2000,1250),'#dbe2ea');draw=ImageDraw.Draw(im)
    for i,p in enumerate(paths):
        with Image.open(p) as src:im.paste(src.resize((384,216)),((i%5)*400+8,(i//5)*250+8))
        draw.text(((i%5)*400+12,(i//5)*250+228),p.stem,fill='#142b49')
    im.save(out)
contact(pngs,R/'NeuroRoute_Slide_Contact_Sheet.png')
contact(sorted(pdfdir.glob('slide_*.png')),R/'.build/PDF_Contact_Sheet.png')

detector=cv2.QRCodeDetector()
for name,url in [('qr-repository.png','https://github.com/Devam9999/neuroroute'),('qr-live-demo.png','https://neuroroute-virid.vercel.app')]:
    decoded,_,_=detector.detectAndDecode(cv2.imread(str(R/'assets'/name)))
    assert decoded==url,(name,decoded)
    results['qr'].append({'asset':name,'decoded':decoded,'valid':True})

geometry=json.loads((R/'.build/powerpoint-geometry.json').read_text(encoding='utf-8-sig'))
overflows=[{'slide':s['slide'],'text':x['text'][:90],'bound_height':x['bound_height'],'box_height':x['height']} for s in geometry for x in s['shapes'] if x['bound_height']>x['height']+3 or x['bound_width']>x['width']+4]
results['checks']['powerpoint_text_overflow_candidates']=overflows
assert not overflows,overflows

inventory=json.loads((ROOT/'project_analysis/evidence/source-inventory.json').read_text())
changed=[]
for x in inventory:
    if x['path']=='README.md':continue
    if hashlib.sha256((ROOT/x['path']).read_bytes()).hexdigest()!=x['sha256']:changed.append(x['path'])
assert not changed,changed
results['checks']['original_tracked_files_preserved']=len(inventory)-1
status=subprocess.check_output(['git','status','--short'],cwd=ROOT,text=True)
(R/'.build/final-git-status.txt').write_text(status)
results['checks']['original_notebook_bytes']=(ROOT/'a.ipynb').stat().st_size
results['checks']['rendered_pngs']=len(pngs)
results['checks']['slide_size']='16:9, 1920x1080 exports'
results['checks']['notes_count']=25
(R/'.build/validation.json').write_text(json.dumps(results,indent=2),encoding='utf-8')
print(json.dumps(results['checks'],indent=2))

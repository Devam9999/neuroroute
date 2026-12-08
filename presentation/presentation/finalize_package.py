"""Format native notes and add a source note outside each editable chart's data range."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from io import BytesIO
import json
from lxml import etree as ET

R=Path(__file__).resolve().parent
PPTX=R/'NeuroRoute_Master_Presentation.pptx'
meta=json.loads((R/'content.json').read_text(encoding='utf-8'))
NS={'a':'http://schemas.openxmlformats.org/drawingml/2006/main','p':'http://schemas.openxmlformats.org/presentationml/2006/main'}
A='{'+NS['a']+'}'
def paragraph(text='',bold=False,bullet=False):
    p=ET.Element(A+'p');pr=ET.SubElement(p,A+'pPr')
    if bullet:
        pr.set('marL','228600');pr.set('indent','-114300');ET.SubElement(pr,A+'buChar',char='•')
    else:ET.SubElement(pr,A+'buNone')
    r=ET.SubElement(p,A+'r');rp=ET.SubElement(r,A+'rPr',lang='en-IN',sz='1400')
    if bold:rp.set('b','1')
    ET.SubElement(rp,A+'latin',typeface='Arial');ET.SubElement(r,A+'t').text=text
    ET.SubElement(p,A+'endParaRPr',lang='en-IN',sz='1400')
    return p

with ZipFile(PPTX) as src:
    parts={n:src.read(n) for n in src.namelist()}
for i,m in enumerate(meta,1):
    name=f'ppt/notesSlides/notesSlide{i}.xml'
    root=ET.fromstring(parts[name])
    body=None
    for sp in root.findall('.//p:sp',NS):
        ph=sp.find('.//p:ph',NS)
        if ph is not None and ph.get('type')=='body':body=sp.find('p:txBody',NS);break
    assert body is not None
    for p in body.findall('a:p',NS):body.remove(p)
    body.append(paragraph('Notes',bold=True))
    for cue in [f"What to say: {m['speech']}",f"Demonstrates: {m['demonstrates']}",f"Visual to highlight: {m['highlight']}",f"Simple terminology: {m['term']}",f"Transition: {m['transition']}",f"Potential judge question: {m['question']}"]:
        body.append(paragraph(cue,bullet=True))
    body.append(paragraph());body.append(paragraph());body.append(paragraph('Sources',bold=True))
    for s in m['sources']:body.append(paragraph(s,bullet=True))
    parts[name]=ET.tostring(root,encoding='UTF-8',xml_declaration=True,standalone=True)

S='{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
for name in [n for n in parts if n.endswith('.xlsx')]:
    with ZipFile(BytesIO(parts[name])) as wb:wp={n:wb.read(n) for n in wb.namelist()}
    sheet='xl/worksheets/sheet1.xml'
    root=ET.fromstring(wp[sheet]);data=root.find(S+'sheetData')
    for old in list(data):
        if old.get('r')=='20':data.remove(old)
    row=ET.SubElement(data,S+'row',r='20');cell=ET.SubElement(row,S+'c',r='A20',t='inlineStr')
    note='Source: NeuroRoute saved post-development validation, 8 December 2026. '
    note+=('21 simulated cases; approximate modeled token cost in mUSD (USD x1000).' if 'Worksheet1' in name else 'One local simulated HTTP wall-time observation per scenario, milliseconds.')
    ET.SubElement(ET.SubElement(cell,S+'is'),S+'t').text=note
    dim=root.find(S+'dimension')
    if dim is not None:dim.set('ref','A1:F20')
    wp[sheet]=ET.tostring(root,encoding='UTF-8',xml_declaration=True,standalone=True)
    styles=ET.fromstring(wp['xl/styles.xml'])
    for face in styles.findall('.//'+S+'font/'+S+'name'):face.set('val','Arial')
    wp['xl/styles.xml']=ET.tostring(styles,encoding='UTF-8',xml_declaration=True,standalone=True)
    bio=BytesIO()
    with ZipFile(bio,'w',ZIP_DEFLATED) as wb:
        for n,v in wp.items():wb.writestr(n,v)
    parts[name]=bio.getvalue()
temp=R/'.build/finalized.pptx'
with ZipFile(temp,'w',ZIP_DEFLATED) as out:
    for n,v in parts.items():out.writestr(n,v)
PPTX.write_bytes(temp.read_bytes())
assert len(meta)==25
print('Formatted 25 native speaker-note bodies and sourced two embedded editable chart workbooks.')

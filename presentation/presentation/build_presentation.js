/* Reproducible editable PowerPoint. Run from presentation/ after npm install. */
const fs=require('node:fs');
const path=require('node:path');
function dependency(name){try{return require(name)}catch{return require(path.join(__dirname,'.build','tools','node_modules',name))}}
const pptxgen=dependency('pptxgenjs');
const QRCode=dependency('qrcode');
const pptx=new pptxgen();
const C={dark:'09090B',panel:'151519',ink:'142B49',muted:'64748B',light:'F8FAFC',line:'D9E2EC',white:'FFFFFF',emerald:'10B981',sky:'0EA5E9',purple:'8B5CF6',amber:'D97706',red:'C00000'};
const W=13.333333,H=7.5,FONT='Arial';
const meta=JSON.parse(fs.readFileSync(path.join(__dirname,'content.json'),'utf8'));
const evidence=JSON.parse(fs.readFileSync(path.join(__dirname,'assets/evidence.json'),'utf8'));
const asset=n=>path.join(__dirname,'assets',n);
const layoutLog=[];
pptx.layout='LAYOUT_WIDE';
pptx.author='Devam';pptx.subject='Adaptive AI inference architecture, SNH-AI-02';
pptx.title='NeuroRoute Master Presentation';pptx.company='NeuroRoute';pptx.lang='en-IN';
pptx.theme={headFontFace:FONT,bodyFontFace:FONT,lang:'en-IN'};
for(const [name,dark] of [['LIGHT',false],['DARK',true]]){
  pptx.defineSlideMaster({title:name,background:{color:dark?C.dark:C.light},objects:[
    {line:{x:.55,y:7.00,w:12.23,h:0,line:{color:dark?'27272A':C.line,width:.6}}},
    {text:{text:'NR',options:{x:.55,y:7.10,w:.30,h:.18,fontFace:FONT,fontSize:10,bold:true,color:C.emerald,margin:0}}},
  ],slideNumber:{x:12.2,y:7.10,w:.55,h:.18,fontFace:FONT,fontSize:10,color:dark?'A1A1AA':C.muted,align:'right',margin:0}});
}
function text(s,str,x,y,w,h,size=20,color=C.ink,opts={}){
  if(typeof str==='string') layoutLog.push({slide:s._slideNum,text:str,x,y,w,h,fontSize:size});
  s.addText(str,{x,y,w,h,fontFace:FONT,fontSize:size,color,margin:0,breakLine:false,vertAnchor:'mid',...opts});
}
function rect(s,x,y,w,h,fill,line=fill,radius=false){s.addShape(radius?pptx.ShapeType.roundRect:pptx.ShapeType.rect,{x,y,w,h,rectRadius:.12,fill:{color:fill},line:{color:line,width:.8},radius:.1});}
function line(s,x1,y1,x2,y2,color=C.muted,width=1.7,arrow=false,dash=false){
  const opt={color,width};if(arrow)opt.endArrowType='triangle';if(dash)opt.dashType='dash';
  s.addShape(pptx.ShapeType.line,{x:Math.min(x1,x2),y:Math.min(y1,y2),w:Math.abs(x2-x1),h:Math.abs(y2-y1),flipH:x2<x1,flipV:y2<y1,line:opt});
}
function dot(s,x,y,r,color){s.addShape(pptx.ShapeType.ellipse,{x:x-r,y:y-r,w:r*2,h:r*2,line:{color,width:1},fill:{color}});}
function node(s,label,x,y,w=2,h=.6,color=C.ink,dark=false){rect(s,x,y,w,h,dark?C.panel:'FFFFFF',color,true);text(s,label,x+.12,y+.06,w-.24,h-.12,17,dark?C.white:color,{align:'center',bold:true});}
function source(s,str,dark=false){text(s,'Source: '+str,.98,7.08,10.95,.23,9.5,dark?'A1A1AA':C.muted,{italic:true});}
function slide(n,dark=false,subtitle=''){
  const m=meta[n-1];const s=pptx.addSlide({masterName:dark?'DARK':'LIGHT'});
  text(s,m.section,.55,.32,12.1,.22,10.5,dark?'A1A1AA':C.muted,{charSpacing:1.5});
  text(s,m.title,.55,.78,12.2,.6,31.5,dark?C.white:C.ink,{bold:true});
  if(subtitle)text(s,subtitle,.58,1.47,12.08,.55,17.5,dark?'D4D4D8':C.muted,{valign:'top'});
  s.addNotes(`Notes\nWhat to say: ${m.speech}\n\nDemonstrates: ${m.demonstrates}\nVisual to highlight: ${m.highlight}\nSimple terminology: ${m.term}\nTransition: ${m.transition}\nPotential judge question: ${m.question}\n\n\nSources\n${m.sources.map(x=>'- '+x).join('\n')}`);
  return s;
}
function para(s,title,body,x,y,w,color=C.ink,dark=false){text(s,title,x,y,w,.35,21,color,{bold:true});text(s,body,x,y+.52,w,1.45,19,dark?'D4D4D8':C.muted,{valign:'top',breakLine:false});}
function label(s,str,x,y,w,color=C.emerald,dark=false){text(s,str,x,y,w,.35,13,color,{bold:true});}
function screenshot(s,file,x,y,w,h){
  const data=fs.readFileSync(asset(file));
  const iw=data.readUInt32BE(16),ih=data.readUInt32BE(20),scale=Math.min(w/iw,h/ih);
  s.addImage({path:asset(file),x:x+(w-iw*scale)/2,y:y+(h-ih*scale)/2,w:iw*scale,h:ih*scale,altText:`Genuine local simulated NeuroRoute screen: ${file}`});
}
function table(s,rows,x,y,w,colW,size=17,rowH=.5){
  const formatted=rows.map((r,i)=>r.map((v,j)=>({text:String(v),options:{bold:i===0,color:i===0?C.white:C.ink,fill:i===0?C.ink:(i%2?'FFFFFF':'EDF2F7'),align:i>0&&/^-?\d+(\.\d+)?%?$/.test(String(v))?'right':'left'}})));
  s.addTable(formatted,{x,y,w,colW,rowH,fontFace:FONT,fontSize:size,border:{type:'solid',pt:.7,color:C.line},margin:[8,10,8,10],autoPage:false,verbose:false});
}
function titleAndBody(s,number,title,body,x,y,w,color=C.emerald,dark=false){
  text(s,number,x,y,.6,.55,27,color,{bold:true});text(s,title,x+.8,y,w-.8,.45,21,dark?C.white:C.ink,{bold:true});text(s,body,x+.8,y+.6,w-.8,.85,18.5,dark?'D4D4D8':C.muted,{valign:'top'});
}

async function build(){
  await QRCode.toFile(asset('qr-repository.png'),'https://github.com/Devam9999/neuroroute',{width:600,margin:3,errorCorrectionLevel:'H',color:{dark:'#142B49',light:'#FFFFFF'}});
  await QRCode.toFile(asset('qr-live-demo.png'),'https://neuroroute-virid.vercel.app',{width:600,margin:3,errorCorrectionLevel:'H',color:{dark:'#142B49',light:'#FFFFFF'}});
  // 01. Cover: editable identity and original computational-path artwork.
  let s=pptx.addSlide();s.background={color:C.dark};
  text(s,'SPECTOV NATIONAL HACKATHON 2026',.65,.52,7,.25,11,'A1A1AA',{charSpacing:1.5});
  text(s,'NeuroRoute',.62,1.34,7.6,.95,54,C.white,{bold:true});
  text(s,'Adaptive AI inference,\nwith every decision visible.',.67,2.60,7.2,1.22,27,'D4D4D8',{breakLine:false});
  text(s,'AI track  /  SNH-AI-02',.68,4.23,6,.38,18,C.emerald,{bold:true});
  text(s,'Devam',.68,4.94,4,.4,22,C.white,{bold:true});
  text(s,'Full registered name: [owner to complete]',.68,5.50,7.6,.34,15,'D4D4D8');
  text(s,'Project ID / registered email: [owner to complete]',.68,5.96,7.8,.34,15,'D4D4D8');
  text(s,'[Complete identity fields before submission.]',.68,6.70,9,.25,10,C.red);
  text(s,'github.com/Devam9999/neuroroute',.68,7.08,8,.2,11,'A1A1AA',{hyperlink:{url:'https://github.com/Devam9999/neuroroute'}});
  const center={x:8.64,y:3.52};
  for(let j=0;j<3;j++){
    const cy=1.9+j*1.6,col=[C.emerald,C.sky,C.purple][j];
    line(s,center.x,center.y,9.45,cy,col,3);line(s,9.45,cy,11.78,cy,col,3);
    for(let k=0;k<4;k++)dot(s,9.48+k*.75,cy,k===3?.15:.075,col);
    line(s,11.78,cy,12.22,cy+.35,col,1.2);dot(s,12.22,cy+.35,.06,col);
  }
  dot(s,8.64,3.52,.27,'FFFFFF');
  text(s,'COMPUTATIONAL PATHWAYS',8.7,6.15,4,.35,10.5,'71717A',{charSpacing:1.4});
  const m=meta[0];s.addNotes(`Notes\nWhat to say: ${m.speech}\nDemonstrates: ${m.demonstrates}\nHighlight: ${m.highlight}\nTerminology: ${m.term}\nTransition: ${m.transition}\nJudge question: ${m.question}\n\n\nSources\n${m.sources.join('\n')}`);

  // 02. Conceptual problem, not a fabricated competitor benchmark.
  s=slide(2,false,'A short fact and a policy conflict enter the same fixed sequence.');
  rect(s,.65,2.3,4.8,1.25,'FFFFFF',C.line);text(s,'“What is the capital of France?”',.9,2.52,4.25,.83,23,C.ink,{bold:true});
  rect(s,.65,3.95,4.8,1.58,'FFFFFF',C.line);text(s,'“Can I get a refund after the deadline if the product was faulty?”',.9,4.12,4.25,1.22,22,C.ink,{bold:true});
  line(s,5.5,2.92,6.35,2.92,C.muted,2,true);line(s,5.5,4.7,6.35,4.7,C.muted,2,true);
  rect(s,6.65,2.35,3.0,3.18,C.ink);text(s,'Same heavy\nmodel sequence',6.95,3.02,2.4,1.55,28,C.white,{bold:true,align:'center'});
  line(s,9.68,3.93,10.26,3.93,C.muted,2,true);
  text(s,'Wasted effort\non easy inputs',10.52,2.67,2.2,1.1,22,C.amber,{bold:true});
  text(s,'Extra evidence\nneeded for\nconflicting inputs',10.52,4.15,2.2,1.5,21,C.ink,{bold:true});
  text(s,'Conceptual motivation. No competitor statistics or guaranteed per-request savings.',.7,6.22,11.9,.42,17,C.muted);
  source(s,'NeuroRoute challenge brief and authored example prompts');

  // 03. Stakeholder mapping.
  s=slide(3,false,'Intended users connect to concrete outputs. No customer adoption is claimed.');
  const users=[['AI application engineer','Inspect component choices','Route, tokens and trace',C.emerald],['Internal knowledge assistant','Answer from local company rules','Cited document and coverage',C.sky],['Hackathon evaluator','Reproduce a visible decision','Presets and evidence',C.purple]];
  users.forEach((v,i)=>{const y=2.25+i*1.36;dot(s,.88,y+.29,.15,v[3]);text(s,v[0],1.22,y,3.3,.86,22,C.ink,{bold:true});line(s,4.75,y+.32,5.28,y+.32,v[3],2,true);text(s,v[1],5.55,y,3.2,.7,20,C.muted);line(s,8.95,y+.32,9.45,y+.32,v[3],2,true);text(s,v[2],9.72,y,2.9,.8,20,C.ink,{bold:true});});
  text(s,'Challenge mapping: AI / SNH-AI-02. Participant registration remains unverified.',.75,6.52,11.8,.3,15,C.muted);
  source(s,'Project understanding and official AI challenge');

  // 04. Native comparison table.
  s=slide(4,false,'Conceptual execution comparison, followed later by a defined local benchmark.');
  table(s,[['Decision','Fixed heavy comparator','NeuroRoute'],['Model sequence','Complex + verifier each time','Selected by input and policy'],['Retrieval and tool use','Defined heavy sequence','Conditional documents and math'],['Upgrade from a weaker tier','No cheaper starting tier','Confidence / ambiguity / schema gate'],['What the user can inspect','Comparator metrics','Route, sources, tool result and trace']],.7,2.24,11.94,[3.3,4.15,4.49],19,.66);
  text(s,'Escalation can add cost. The adaptive route does not win on every question.',.76,6.36,11.7,.4,20,C.amber,{bold:true});
  source(s,'Inference generator, benchmark comparator and central pricing');

  // 05. Three route lanes.
  s=slide(5,true,'A budget preference and question signals choose the initial component sequence.');
  const routes=[['fast','Fast model or built-in answer','Short facts',C.emerald],['moderate','Local retrieval + answer','Company rules',C.sky],['high_risk','Complex model + verifier path','Complex or escalated',C.purple]];
  routes.forEach((v,i)=>{const y=2.28+i*1.12;line(s,.85,y+.33,1.36,y+.33,v[3],2,true);text(s,v[0],1.6,y,2.2,.5,25,v[3],{bold:true});text(s,v[1],4.05,y,5.0,.65,23,C.white);text(s,v[2],9.65,y,2.9,.72,19,'A1A1AA');});
  rect(s,1.6,6.03,10.8,.6,C.panel,'3F3F46');text(s,'Supported math can use the AST calculator before any route.',1.85,6.15,10.2,.3,18,'D4D4D8');
  source(s,'Typed route contracts and conditional pathway implementation',true);

  // 06. Genuine product overview.
  s=slide(6,true,'Local production build with the built-in engine. No external model call.');
  screenshot(s,'01-dashboard.png',.7,2.05,7.1,4.75);
  titleAndBody(s,'01','Choose a question','Use a preset or enter your own text.',8.15,2.34,4.4,C.emerald,true);
  titleAndBody(s,'02','Express a preference','Adjust the budget control before running.',8.15,3.83,4.4,C.sky,true);
  titleAndBody(s,'03','Inspect the pathway','Read the completed stages and answer evidence.',8.15,5.32,4.4,C.purple,true);
  source(s,'Genuine NeuroRoute dashboard capture, local simulated mode',true);

  // 07. Six features, explicitly requested card layout used once.
  s=slide(7,false,'Core capabilities are implemented. Validation scope differs between local logic and live providers.');
  const feats=[['Cited policies','Retrieve local rules and expose snippets.',C.sky],['Exact math','Evaluate supported expressions through AST.',C.emerald],['Bounded escalation','Upgrade when confidence or coverage is weak.',C.purple],['Labeled fallback','Distinguish live, built-in and mixed execution.',C.amber],['Repeat-query reuse','Return eligible cached answers with usage labels.',C.sky],['Adaptive starts','Promote categories from recent escalations.',C.emerald]];
  feats.forEach((v,i)=>{let x=.7+(i%3)*4.08,y=2.25+Math.floor(i/3)*2.1;rect(s,x,y,3.83,1.78,'FFFFFF',C.line);rect(s,x,y,.06,1.78,v[2]);text(s,v[0],x+.25,y+.25,3.3,.4,22,C.ink,{bold:true});text(s,v[1],x+.25,y+.86,3.25,.7,19,C.muted,{valign:'top'});});
  source(s,'Implemented feature inventory and backend/frontend source');

  // 08. Editable architecture.
  s=slide(8,false,'One Next.js frontend and one modular FastAPI backend with local state.');
  node(s,'Browser UI',.7,2.3,2.0,.72);node(s,'Next.js /backend',3.2,2.3,2.7,.72);node(s,'FastAPI',6.45,2.3,2.25,.72);
  line(s,2.73,2.66,3.17,2.66,C.sky,2,true);line(s,5.94,2.66,6.4,2.66,C.sky,2,true);
  node(s,'Inference generator',6.0,3.65,3.2,.72,C.emerald);line(s,7.58,3.07,7.58,3.61,C.emerald,2,true);
  node(s,'Estimator + policy',.75,4.66,2.55,.68);node(s,'Local retrieval',3.62,4.66,2.4,.68);node(s,'AST calculator',6.35,4.66,2.55,.68);node(s,'LLM client',9.25,4.66,2.7,.68);
  [2.03,4.82,7.62,10.60].forEach(x=>{line(s,7.58,4.4,x,4.4,C.muted,1);line(s,x,4.4,x,4.63,C.muted,1.5,true);});
  node(s,'SQLite',.75,5.94,2.55,.62,C.ink);node(s,'Markdown files',3.62,5.94,2.4,.62,C.sky);node(s,'Built-in engine',9.25,5.94,2.7,.62,C.emerald);
  line(s,2.03,5.37,2.03,5.9,C.muted,1.3,true);line(s,4.82,5.37,4.82,5.9,C.sky,1.3,true);line(s,10.6,5.37,10.6,5.9,C.emerald,1.3,true);
  node(s,'Gemini / configured\nprovider fallback',9.45,2.28,3.13,1.08,C.purple);line(s,10.6,4.61,10.6,3.41,C.purple,1.8,true);
  text(s,'External API in live mode',9.5,3.61,3,.4,14,C.muted);
  source(s,'Next.js rewrite, FastAPI routes, orchestrator and local storage modules');

  // 09. Editable workflow, two rows and clear loop label.
  s=slide(9,false,'Both JSON and SSE use the same generator. Final uncertainty is allowed.');
  const top=[['Validate input',.7],['Exact cache?',3.74],['Estimate + policy',6.78],['Execute route',9.82]];
  top.forEach(([t,x])=>node(s,t,x,2.42,2.8,.78,C.ink));
  for(let i=0;i<3;i++)line(s,3.52+i*3.04,2.81,3.7+i*3.04,2.81,C.sky,2,true);
  node(s,'Eligible similarity cache\ncan also short-circuit',.75,3.67,4.0,.86,C.sky);line(s,8.18,3.25,8.18,3.43,C.sky,1.2);line(s,8.18,3.43,2.75,3.43,C.sky,1.2);line(s,2.75,3.43,2.75,3.63,C.sky,1.5,true);
  node(s,'Confidence / schema /\nambiguity gate',9.82,4.5,2.8,1.0,C.purple);line(s,11.22,3.24,11.22,4.45,C.purple,1.8,true);
  node(s,'Budget + hop limit',6.42,4.62,2.8,.76,C.amber);line(s,9.76,5.0,9.27,5.0,C.amber,1.8,true);
  node(s,'Finalize + persist',.7,5.64,3.15,.75,C.emerald);line(s,9.82,5.6,9.82,6.03,C.emerald,1.3);line(s,9.82,6.03,3.9,6.03,C.emerald,1.8,true);
  text(s,'Upgrade if allowed. Maximum two hops.',5.2,6.39,7.0,.3,17,C.amber,{bold:true});
  line(s,7.82,4.56,7.82,3.5,C.amber,1.2);line(s,7.82,3.5,11.22,3.5,C.amber,1.2,true);
  text(s,'Cache hit returns directly. Final answer text chunks follow completed processing.',.73,6.72,11.8,.2,11,C.muted);
  source(s,'Inference generator, cache branches and bounded escalation loop');

  // 10. Dark technical innovation, separate two adaptation mechanisms.
  s=slide(10,true,'The contribution is observable orchestration using established components.');
  text(s,'0.75',.82,2.4,3.2,1.1,64,C.emerald,{bold:true});text(s,'Default global confidence gate',.86,3.7,4.0,.8,22,C.white);
  line(s,5.0,2.28,5.0,6.6,'3F3F46',1);
  para(s,'Within this request','Use evidence, inspect confidence, then upgrade within a two-hop limit.',5.55,2.34,6.78,C.white,true);
  para(s,'Across later requests','Category escalation history can promote the next starting route. An optional classifier predicts route labels.',5.55,4.47,6.78,C.white,true);
  text(s,'Category policy threshold and the execution gate are separate values.',.86,6.33,11.3,.36,17,C.amber);
  source(s,'Global gate, policy EMA and optional learned route classifier',true);

  // 11. Readable implemented equations.
  s=slide(11,false,'Heuristics choose effort. The calculator supplies an exact supported numeric result.');
  label(s,'INITIAL ROUTING',.75,2.2,5);text(s,'s = clamp(s₀ + 0.42(b − 0.5))',.75,2.7,7,.6,28,C.ink,{bold:true});
  text(s,'b: budget preference in [0,1]     s₀: weighted query signals',.79,3.41,8.1,.4,17,C.muted);
  text(s,'fast < 0.36      moderate < 0.68      otherwise high_risk',.79,4.01,8.5,.5,21,C.ink);
  label(s,'RETRIEVAL',.75,4.88,4,C.sky);text(s,'score = min(0.99, 0.7c + 0.3o)',.75,5.34,7.5,.55,26,C.ink,{bold:true});text(s,'c: TF-IDF cosine similarity     o: unique-term overlap fraction',.79,6.05,8.7,.38,17,C.muted);
  rect(s,9.24,2.28,3.35,4.18,'FFFFFF',C.line);text(s,'COMPOUND AMOUNT A',9.52,2.65,2.82,.45,12,C.emerald,{bold:true});
  text(s,'A = P(1 + r/100)ⁿ',9.5,3.35,2.82,.7,23,C.ink,{bold:true});
  text(s,'P = 10,000\nr = 8 (percent)\nn = 5 years',9.54,4.25,2.7,1.1,21,C.muted);text(s,'14,693.280768',9.5,5.72,2.82,.5,24,C.emerald,{bold:true});
  source(s,'Estimator rules, local retrieval scorer and supported compound-growth translator');

  // 12. Editable data flow and native summary table.
  s=slide(12,false,'The supplied knowledge corpus is fictional. No external training dataset is claimed.');
  node(s,'5 Markdown files\n4,448 bytes',.75,2.3,2.55,1.0,C.sky);node(s,'11 lexical chunks\nTF-IDF + overlap',4.0,2.3,3.0,1.0,C.sky);node(s,'Answer with sources',7.75,2.3,4.75,1.0,C.emerald);
  line(s,3.35,2.8,3.94,2.8,C.sky,2,true);line(s,7.05,2.8,7.7,2.8,C.sky,2,true);
  table(s,[['Persisted state','Purpose'],['Traces + benchmark runs','Inspect outputs and comparison records'],['Policy + feedback + history','Adapt future starting routes'],['Cache + model health + sessions','Reuse results and maintain context']],.75,3.91,11.75,[4.0,7.75],19,.55);
  text(s,'Nine SQLite tables. Logical references, without SQL foreign keys or tenant ownership.',.8,6.55,11.6,.3,16,C.muted);
  source(s,'Knowledge-file inventory, retriever and SQLite schema');

  // 13. Demonstration: original screenshot crop plus editable exact input and interpretation.
  s=slide(13,true,'Local simulated run. The extra live verifier did not run.');
  screenshot(s,'05-escalation.png',.68,2.03,7.1,4.75);
  label(s,'EXACT QUESTION',8.1,2.15,4.55,C.amber,true);
  text(s,'Can I get a refund if I cancelled after the deadline but the product was faulty?',8.1,2.65,4.55,1.48,23,C.white,{bold:true,valign:'top'});
  text(s,'moderate  →  high_risk',8.1,4.38,4.55,.5,24,C.amber,{bold:true});
  text(s,'The final answer marks uncovered conditions and remains partial.',8.1,5.2,4.55,.97,20,'D4D4D8',{valign:'top'});
  text(s,'Final heuristic confidence: 0.70',8.1,6.4,4.55,.3,16,'A1A1AA');
  source(s,'Genuine refund-conflict capture and saved local inference response',true);

  // 14. Two distinct original screenshots with visible supported evidence.
  s=slide(14,true,'Calculator output and a document citation support two different kinds of answer.');
  label(s,'SUPPORTED COMPOUND GROWTH',.75,2.12,5.7,C.emerald,true);label(s,'LOCAL POLICY RETRIEVAL',7.0,2.12,5.7,C.sky,true);
  screenshot(s,'04-calculator.png',.75,2.64,5.58,3.36);screenshot(s,'03-retrieval.png',7.0,2.64,5.58,3.36);
  text(s,'14,693.280768',.82,6.16,5.48,.42,27,C.emerald,{bold:true});text(s,'5 carryover days, with citation',7.07,6.16,5.48,.42,23,C.sky,{bold:true});
  source(s,'Genuine local calculator and leave-policy captures, simulated mode',true);

  // 15. Security control/limit distinction.
  s=slide(15,false,'Use synthetic data in the public demo. No end-user authentication is implemented.');
  para(s,'Implemented safeguards','Typed input limits\nAST allow-list and numeric bounds\nParameterized SQL\nConfigured admin checks and rate limits',.75,2.3,5.5,C.ink);
  para(s,'Before private or shared use','Protect document uploads and traces\nRequire admin configuration\nBind sessions to authenticated users\nStrengthen cache isolation',7.0,2.3,5.55,C.ink);
  // Lists above use taller editable boxes instead of squeezed text.
  text(s,'Provider errors fall back with mode labels.',.78,5.35,5.4,.85,20,C.emerald,{bold:true});
  text(s,'Thread timeout does not kill running work.',7.02,5.35,5.4,.85,20,C.amber,{bold:true});
  source(s,'Security source review and existing local safety/error tests');

  // 16. Methodology, source date and no hidden accuracy inference.
  s=slide(16,false,'Post-development validation on 8 December 2026. No live-provider experiment.');
  table(s,[['Evidence layer','What it establishes','Scope'],['Automated tests','92 existing backend tests pass','Unit/API logic and mocked provider behavior'],['Build and TypeScript','Frontend compiles and typechecks','Not a standalone lint pass'],['HTTP + browser smoke','Important local flows run','Simulated backend, safe sample inputs'],['21-case benchmark','Built-in conditions and comparison','Deterministic modeled accounting']],.72,2.25,11.9,[2.65,4.2,5.05],17.5,.7);
  text(s,'21/21 checks is not general factual accuracy. Both benchmark modes force simulation.',.8,6.45,11.6,.4,19,C.amber,{bold:true});
  source(s,'Saved tests, build/typecheck, runtime responses and benchmark implementation');

  // 17. Native editable chart with saved numerical evidence.
  s=slide(17,false,'21 authored cases, deterministic inference, approximate configured token prices.');
  s.addChart(pptx.ChartType.bar,[{name:'NeuroRoute',labels:['21-case workload'],values:[evidence.benchmark.neuroroute_total_cost_usd*1000]},{name:'Fixed heavy',labels:['21-case workload'],values:[evidence.benchmark.fixed_total_cost_usd*1000]}],{
    x:.72,y:2.35,w:7.45,h:3.80,barDir:'col',catAxisLabelFontFace:FONT,catAxisLabelFontSize:15,valAxisLabelFontFace:FONT,valAxisLabelFontSize:14,legendFontFace:FONT,legendFontSize:16,showLegend:true,legendPos:'b',showTitle:false,showValue:true,dataLabelPosition:'outEnd',dataLabelFormatCode:'0.00',dataLabelColor:C.ink,dataLabelBkgrdColor:C.white,dataLabelFontFace:FONT,dataLabelFontSize:17,
    chartColors:[C.emerald,C.purple],valAxisMinVal:0,valAxisMaxVal:7,valAxisMajorUnit:1,showCatName:false,showBorder:false,showCatName:false,showSerName:false,showCatName:false,
    valAxisTitle:'Modeled total cost (mUSD)',showValAxisTitle:true,valAxisTitleFontFace:FONT,valAxisTitleFontSize:14,showCatName:false,catAxisLineShow:false,valAxisLineShow:false,showPlotArea:true,showChartArea:false,showMarker:false,showLegend:true,showTitle:false,layout:{x:.15,y:.12,w:.80,h:.7},
  });
  text(s,'24.45%',8.7,2.45,3.8,1.0,52,C.emerald,{bold:true});text(s,'lower modeled token cost',8.74,3.6,3.6,.9,23,C.ink,{bold:true});
  text(s,'92 backend tests passed\nBuild and typecheck passed',8.75,4.82,3.6,.8,20,C.muted);
  text(s,'Escalation cases can cost more.',8.75,6.02,3.7,.6,19,C.amber,{bold:true});
  text(s,'Modeled mean latency: 562.60 vs 669.40 ms (15.96% lower). 1 mUSD = $0.001.',.84,6.49,7.5,.3,14,C.muted);
  source(s,'Saved 21-case simulated benchmark. Costs are estimates, not provider invoices.');

  // 18. Stack and documented deployment.
  s=slide(18,false,'Existing public frontend and backend. Health availability does not prove live inference.');
  const stack=[['Interface','Next.js 15 / React 19 / TypeScript'],['API','FastAPI / Pydantic / Uvicorn'],['State','SQLite + local Markdown / JSON'],['AI and tools','Google GenAI / AST / sklearn + NumPy']];
  stack.forEach((v,i)=>{text(s,v[0],.8,2.25+i*.82,1.8,.35,16,C.muted);text(s,v[1],2.8,2.25+i*.82,5.45,.45,21,C.ink,{bold:true});});
  node(s,'Browser',9.2,2.2,3.1,.62);node(s,'Vercel / Next.js',9.2,3.35,3.1,.62,C.sky);node(s,'Render / FastAPI',9.2,4.5,3.1,.62,C.purple);node(s,'SQLite + local files',9.2,5.65,3.1,.62,C.emerald);
  [2.87,4.02,5.17].forEach(y=>line(s,10.75,y,10.75,y+.4,C.muted,1.7,true));
  text(s,'Public health initially timed out, then returned 200. Local simulation is reproducible.',.82,6.20,7.5,.68,17,C.muted);
  source(s,'Dependency manifests, Next.js rewrite, Render blueprint and saved health observations');

  // 19. Three-part requested roadmap with distinct rows, no duplicate card grid.
  s=slide(19,false,'Potential efficiency is demonstrated through component selection. Customer impact is unmeasured.');
  const roadmap=[['TODAY','Inspectable routes, document citations, exact supported math and bounded escalation.',C.emerald],['LIMITS','Heuristic confidence, simulated benchmarks, small corpus and public data boundaries.',C.amber],['NEXT','Secure shared data, correct cache boundaries, then evaluate a held-out live workload.',C.sky]];
  roadmap.forEach((v,i)=>{const y=2.35+i*1.38;rect(s,.75,y,1.65,.8,v[2]);text(s,v[0],.84,y+.18,1.47,.37,16,C.white,{bold:true,align:'center'});text(s,v[1],2.82,y+.02,9.45,.9,23,C.ink,{valign:'top'});});
  source(s,'Verified feature inventory, security review and proposed future evaluation');

  // 20. Closing and functional QR destinations.
  s=slide(20,true,'NeuroRoute chooses the processing path and makes its evidence inspectable.');
  text(s,'Fact   /   Policy   /   Math   /   Conflict',.75,2.37,11.8,.5,25,C.white,{bold:true});
  text(s,'Thank you. Questions are welcome.',.78,3.22,7.2,.72,29,'D4D4D8');
  text(s,'Devam',.8,4.27,6,.5,24,C.emerald,{bold:true});
  text(s,'Local screenshots use simulated inference.\nLive backend availability can vary.',.8,5.17,6.3,.9,19,'A1A1AA');
  s.addImage({path:asset('qr-repository.png'),x:8.0,y:3.1,w:1.9,h:1.9,hyperlink:{url:'https://github.com/Devam9999/neuroroute'},altText:'QR code for NeuroRoute GitHub repository'});
  s.addImage({path:asset('qr-live-demo.png'),x:10.6,y:3.1,w:1.9,h:1.9,hyperlink:{url:'https://neuroroute-virid.vercel.app'},altText:'QR code for documented NeuroRoute live frontend'});
  text(s,'SOURCE CODE',7.75,5.24,2.4,.3,13,C.white,{bold:true,align:'center'});text(s,'LIVE FRONTEND',10.35,5.24,2.4,.3,13,C.white,{bold:true,align:'center'});
  text(s,'github.com/Devam9999/neuroroute',.8,6.38,6.7,.3,15,C.sky,{hyperlink:{url:'https://github.com/Devam9999/neuroroute'}});
  text(s,'neuroroute-virid.vercel.app',7.8,6.38,4.7,.3,15,C.sky,{hyperlink:{url:'https://neuroroute-virid.vercel.app'},align:'right'});
  source(s,'Demo runbook and existing documented public URLs',true);

  // 21. Editable pseudocode and thresholds.
  s=slide(21,false,'Explicit control flow. Category promotion and the global gate serve different purposes.');
  text(s,'INPUT  query + preference + optional schema/history\n\nbuild context; check exact cache\nestimate route; apply classifier/policy\ncheck eligible similarity cache\nevaluate math; run route; hop = 0\n\nwhile gate needs upgrade and hop < 2:\n    check caps; run next route; hop += 1\n\nfinalize; update policy; persist trace',.8,2.2,7.1,4.48,19,C.ink,{valign:'top',breakLine:false});
  para(s,'Category policy','20 recent events, EMA α = 0.2. After 5 events, adjust by 0.05 within [0.45, 0.85].',8.25,2.35,4.15,C.ink);
  para(s,'Optional classifier','261 features. Predict after ≥50 samples with class probability ≥0.70.',8.25,4.65,4.15,C.ink);
  source(s,'Orchestrator, online category policy and sklearn LogisticRegression router');

  // 22. Native API/data model table with logical links.
  s=slide(22,false,'Request preference is budget_preference. Response route IDs are fast, moderate and high_risk.');
  table(s,[['API / state','Implemented contract or contents'],['POST /api/infer','Complete JSON response with answer, evidence and metrics'],['POST /api/infer/stream','SSE step, token and result events from same generator'],['GET /api/telemetry + /api/traces/{id}','Stored counters and full trace payloads'],['traces / benchmark_runs','Results, steps, comparison payloads'],['policy_stats / events / history + feedback','Category thresholds, outcomes and ratings'],['query_cache / model_health / session_messages','TTL responses, provider health and context']],.75,2.25,11.8,[4.8,7.0],17,.55);
  text(s,'No declared SQL foreign keys. Public trace/session access has no tenant ownership boundary.',.82,6.61,11.5,.25,15,C.amber);
  source(s,'Pydantic/TypeScript contracts, FastAPI routes and nine-table SQLite schema');

  // 23. Detailed measured versus modeled evidence.
  s=slide(23,false,'One local simulated HTTP observation per case. No percentiles or production speed claim.');
  const sampleRows=[['Case','Tokens','API ms¹','HTTP ms²','USD¹'],...evidence.samples.map(v=>[v.name,String(v.tokens),v.reported_ms.toFixed(1),v.wall_ms.toFixed(2),v.cost_usd.toFixed(8)])];
  table(s,sampleRows,.7,2.27,7.15,[1.35,1.15,1.2,1.25,2.2],15.5,.56);
  s.addChart(pptx.ChartType.bar,[{name:'HTTP wall ms',labels:evidence.samples.map(x=>x.name),values:evidence.samples.map(x=>x.wall_ms)}],{x:8.15,y:2.35,w:4.5,h:3.8,barDir:'bar',chartColors:[C.sky],showLegend:false,showValue:true,dataLabelPosition:'outEnd',dataLabelFormatCode:'0',dataLabelColor:C.ink,dataLabelFontFace:FONT,dataLabelFontSize:13,catAxisLabelFontFace:FONT,catAxisLabelFontSize:13,valAxisLabelFontFace:FONT,valAxisLabelFontSize:12,valAxisMinVal:0,valAxisMaxVal:1100,valAxisMajorUnit:500,showTitle:false,catAxisLineShow:false,valAxisLineShow:false,showChartArea:false,showPlotArea:false});
  text(s,'¹ Modeled API step timing / token cost.  ² Actual elapsed local HTTP request time.',.78,6.18,11.8,.3,14,C.muted);
  text(s,'Both benchmark modes simulate. Standalone lint is unconfigured. Live model behavior uses mocks in tests.',.78,6.62,11.8,.23,12,C.amber);
  source(s,'Saved local runtime responses and separate HTTP stopwatch observations');

  // 24. Official track checklist after the five main sections.
  s=slide(24,false,'AI checklist from the official format. Status describes evidence, not marketing completeness.');
  table(s,[['Checklist item','Implementation / evidence','Status'],['Models / provider','Gemini 3.5 Flash-Lite / Flash, configured via SDK','Implemented, mocked tests'],['Data / fine-tuning','5 fictional docs, 21 cases, no LLM fine-tuning','Data verified / tuning N/A'],['Training time','Optional CPU route classifier; no saved duration','Unknown'],['Tokens / end-to-end time','Representative rows on A03, distinct timing bases','Verified local simulation'],['GPU + VRAM','External model service; no local GPU allocation','N/A locally'],['Embedding / vector DB','Cache hash/API vectors; lexical RAG; no vector DB','Implemented / no DB'],['RAG / agent / multimodal','Conditional orchestration and tools; text only','Verified locally / multimodal absent']],.7,2.2,11.95,[2.6,6.2,3.15],15.5,.48);
  text(s,'Registration record: owner confirmation required. Identity fields on slide 1 remain editable.',.8,6.58,11.5,.27,13,C.red);
  source(s,'SpectoV presentation format and verified implementation/evaluation evidence');

  // 25. Sources, scope and disclosures.
  s=slide(25,false,'Source code, original captures and saved data support the technical narrative.');
  para(s,'Project evidence','Repository modules\nSaved tests and local runtime outputs\nGenuine simulated application captures',.8,2.34,5.55,C.ink);
  para(s,'Third-party technologies','Google GenAI, FastAPI, Pydantic, SQLite\nNext.js, React, Tailwind and Lucide\nNumPy, sklearn, joblib and supporting tools',7.0,2.34,5.55,C.ink);
  text(s,'AI coding assistants helped write and review code and documentation.\nThe participant remains responsible for understanding the implementation.',.8,5.26,11.7,.85,20,C.ink,{bold:true});
  text(s,'No invented research citations, dataset license, project license or customer claims.',.8,6.42,11.7,.32,16,C.muted);
  source(s,'Repository acknowledgments, official challenge, rules and presentation format');

  // Fixed canvas validation is independent of PowerPoint's actual text metrics.
  const outside=layoutLog.filter(b=>b.x<0||b.y<0||b.x+b.w>W+.02||b.y+b.h>H+.02);
  if(outside.length)throw new Error('Authored text outside slide: '+JSON.stringify(outside));
  fs.writeFileSync(path.join(__dirname,'.build','layout.json'),JSON.stringify(layoutLog,null,2));
  fs.writeFileSync(path.join(__dirname,'.build','chart-sources.json'),JSON.stringify({slide17:{source:'assets/evidence.json benchmark',units:'mUSD (USD multiplied by 1000)',values:[evidence.benchmark.neuroroute_total_cost_usd*1000,evidence.benchmark.fixed_total_cost_usd*1000]},slide23:{source:'assets/evidence.json samples',units:'actual local HTTP milliseconds, one simulated observation per case',values:evidence.samples.map(x=>x.wall_ms)}},null,2));
  await pptx.writeFile({fileName:path.join(__dirname,'NeuroRoute_Master_Presentation.pptx'),compression:true});
  console.log('Created 25 slides with native text, shapes, tables, charts and notes.');
}
build().catch(e=>{console.error(e);process.exit(1)});

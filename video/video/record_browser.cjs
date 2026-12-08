// Genuine 1920x1080 browser capture. Only supported UI actions; no response mocking.
const {chromium}=require('../project_analysis/tools/node_modules/playwright');
const fs=require('fs'),path=require('path'),assert=require('assert/strict');
const P=__dirname, sleep=ms=>new Promise(r=>setTimeout(r,ms));
const only=process.argv.find(x=>x.startsWith('--scene='))?.split('=')[1];
const log={source:'Unchanged local Next.js production frontend; isolated actual FastAPI backend; FORCE_SIMULATION=1',url:'http://127.0.0.1:3001',viewport:'1920x1080',started:new Date().toISOString(),scenarios:[],errors:[]};
let page,context,browser,start;
async function at(seconds){await sleep(Math.max(0,seconds*1000-(Date.now()-start)));}
async function focus(locator){await locator.first().evaluate(el=>window.scrollTo({top:window.scrollY+el.getBoundingClientRect().top-45,behavior:'smooth'}));await sleep(700);}
async function begin(id){
 context=await browser.newContext({viewport:{width:1920,height:1080},deviceScaleFactor:1,recordVideo:{dir:path.join(P,'recordings'),size:{width:1920,height:1080}}});
 page=await context.newPage();page.on('pageerror',e=>log.errors.push(e.message));
 start=Date.now();await page.goto(log.url,{waitUntil:'networkidle'});
 await page.getByRole('button',{name:'Ask',exact:true}).waitFor({state:'visible'});
 await page.screenshot({path:path.join(P,`recordings/scene-${id}-start.png`)});
}
async function infer(label,name,expected){
 await focus(page.getByRole('button',{name:label,exact:true}));
 await page.getByRole('button',{name:label,exact:true}).click();
 const input=await page.locator('textarea').first().inputValue();
 const waiting=page.waitForResponse(r=>r.url().includes('/api/infer/stream')&&r.request().method()==='POST');
 await page.getByRole('button',{name:'Ask',exact:true}).click();
 const response=await waiting; await response.finished();
 const raw=await response.text();fs.writeFileSync(path.join(P,`recordings/${name}.sse`),raw);
 const match=raw.match(/event: result\ndata: (.+)/);assert(match,'Final SSE response must finish before moving on');
 const result=JSON.parse(match[1]);assert.equal(result.route,expected);assert.equal(result.execution_mode,'simulated');
 await page.getByRole('button',{name:'Run again',exact:true}).waitFor();
 assert((await page.locator('body').innerText()).includes(result.answer.slice(0,25)));
 log.scenarios.push({name,input,result,received_at:new Date().toISOString(),clip_second:(Date.now()-start)/1000});
 fs.writeFileSync(path.join(P,`recordings/${name}.json`),JSON.stringify(result,null,2));
 return result;
}
async function finish(id,seconds){
 await at(seconds+1);const video=page.video();
 fs.writeFileSync(path.join(P,`recordings/scene-${id}-ui.txt`),await page.locator('body').innerText());
 await page.screenshot({path:path.join(P,`recordings/scene-${id}-end.png`)});
 await context.close();await video.saveAs(path.join(P,`recordings/scene-${id}.webm`));await video.delete();
 console.log(`Scene ${id} genuine browser capture complete`);
}
(async()=>{
 browser=await chromium.launch({headless:true});
 try {
 if(!only || only==='5'){
 await begin(5);
 await at(2);await infer('A simple fact','fast','fast');
 await focus(page.getByText(/^Execution Pathway$/i));
 await at(9);await focus(page.getByText(/^Final Answer$/i).last());
 await at(21);await focus(page.getByRole('button',{name:'A company-rule question',exact:true}));
 await at(23);await infer('A company-rule question','retrieval','moderate');
 await focus(page.getByText(/^Final Answer$/i).last());
 await at(38);await page.getByRole('button',{name:'Engineer',exact:true}).click();
 await focus(page.getByText(/^Evidence & Verification$/i));
 await page.getByRole('button',{name:/leave_policy\.md/}).first().click();
 await at(47);await focus(page.getByText(/^Final Answer$/i).last());
 await finish(5,55);
 }
 if(!only || only==='6'){
 await begin(6);await at(2);const math=await infer('A money calculation','calculator','high_risk');
 assert(JSON.stringify(math).includes('14693.280768'));
 await focus(page.getByText(/^Final Answer$/i).last());
 await at(21);await page.getByRole('button',{name:'Engineer',exact:true}).click();
 await focus(page.getByText(/^Evidence & Verification$/i));
 await at(34);await focus(page.getByText(/^Final Answer$/i).last());
 await finish(6,45);
 }
 if(!only || only==='7'){
 await begin(7);await at(2);const refund=await infer('A vague question','escalation','high_risk');assert(refund.escalated && refund.route_path.length>1);
 await focus(page.getByText(/^Execution Pathway$/i));
 await at(10);await page.getByRole('button',{name:'Engineer',exact:true}).click();
 await focus(page.getByText(/^Execution Pathway$/i));
 await at(20);await focus(page.getByText(/^Final Answer$/i).last());
 await at(31);await focus(page.getByRole('button',{name:'JSON schema',exact:true}));
 await page.getByRole('button',{name:'JSON schema',exact:true}).click();
 await page.locator('textarea').first().fill('{ invalid json }');
 await page.getByRole('button',{name:'Run Inference',exact:true}).click();
 await page.getByText('Invalid JSON syntax in schema editor.',{exact:true}).waitFor();
 log.scenarios.push({name:'validation',input:'{ invalid json }',observed:'Invalid JSON syntax in schema editor.',clip_second:(Date.now()-start)/1000});
 await at(39);await page.getByRole('button',{name:'Clear',exact:true}).click();
 const benchmark=page.waitForResponse(r=>r.url().includes('/api/benchmark')&&r.request().method()==='POST');
 await page.getByRole('button',{name:'Run Benchmark',exact:true}).click();
 const r=await benchmark;await r.finished();const b=await r.json();fs.writeFileSync(path.join(P,'recordings/benchmark.json'),JSON.stringify(b,null,2));
 await page.getByRole('heading',{name:/21-Query Modeled Benchmark/}).waitFor();
 await focus(page.getByRole('heading',{name:/21-Query Modeled Benchmark/}));
 log.scenarios.push({name:'benchmark',status:r.status(),clip_second:(Date.now()-start)/1000});
 await finish(7,60);
 }
 }catch(e){log.failure=e.stack;if(page)await page.screenshot({path:path.join(P,'recordings/error.png')}).catch(()=>{});throw e;}
 finally {fs.writeFileSync(path.join(P,'recordings/browser_receipt.json'),JSON.stringify(log,null,2));await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1});

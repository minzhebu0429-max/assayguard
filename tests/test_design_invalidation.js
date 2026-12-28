// Dependency-free JS behavior regression; run: node tests/test_design_invalidation.js
// Audit replies are mocked; Python core and HTTP tests remain separate.
const fs=require("node:fs"),path=require("node:path");
const run=
async (html, patched)=>{
 const js=html.match(/<script>([\s\S]*?)<\/script>/)[1];
 class Elem {
  constructor(t='div'){this.tag=t;this.value='';this.checked=false;this.disabled=false;this.children=[];this.listeners={};this.textContent='';}
  append(...items){this.children.push(...items)}
  replaceChildren(...items){this.children=items}
  addEventListener(name,fn){(this.listeners[name] ||= []).push(fn)}
  fire(name){for(const f of this.listeners[name]||[])f()}
 }
 const ids={};for(const m of html.matchAll(/\bid="([^"]+)"/g))ids[m[1]]=new Elem();
 const asserts=[];
 const check=(cond,msg)=>{if(!cond)throw Error(msg);asserts.push(msg)};
 const pending=[];
 const source='sample bytes';
 const design={experimental_unit_confirmed:true,expected_groups:['control','treated'],reference_group:'control',expected_technical_reps:2,minimum_biological_n:3};
 const response=(obj)=>({ok:true,json:async()=>obj});
 const fetch=async(path,options)=>{
  if(path==='/clean.csv')return{ok:true,arrayBuffer:async()=>Uint8Array.from([1,2,3]).buffer};
  if(path==='/design.json')return response(design);
  if(path==='/audit')return new Promise(resolve=>pending.push({resolve,req:JSON.parse(options.body)}));
  throw Error('Unexpected path '+path);
 };
 const dom={getElementById:id=>ids[id],createElement:t=>new Elem(t)};
 const runtime=new Function('document','fetch','btoa',js+'\nreturn {sample,design,getReport:()=>lastReport};')(dom,fetch,()=>source);
 await runtime.sample('/clean.csv');
 check(ids.confirm.checked===true,'clean sample loads declared design');
 const audit=()=>ids.run.onclick();
 const resolve=()=>{
  const q=pending.shift(),spec=q.req.spec;
  let blockers=spec.experimental_unit_confirmed?0:1;
  if(spec.expected_technical_reps===3)blockers++;
  q.resolve(response({status:blockers?'blocked':'pass',spec,blockers,warnings:0,measurement_rows_read:12,counts_are_provisional:!!blockers,group_summary:[],findings:[],input_sha256:'synthetic mock'}));
 };
 let request=audit();resolve();await request;
 check(ids.download.disabled===false&&runtime.getReport().status==='pass','completed clean audit has downloadable PASS');
 ids.confirm.checked=false;ids.confirm.fire('change');
 check(patched ? ids.download.disabled&&runtime.getReport()===null : !ids.download.disabled&&runtime.getReport().status==='pass','unchecking independence '+(patched?'invalidates':'leaves stale PASS'));
 if(!patched)return asserts;
 request=audit();resolve();await request;
 check(!ids.download.disabled&&runtime.getReport().status==='blocked'&&runtime.getReport().spec.experimental_unit_confirmed===false,'fresh rerun reflects unconfirmed independent unit');
 ids.confirm.checked=true;ids.confirm.fire('change');
 request=audit();ids.reps.value='3';ids.reps.fire('input');resolve();await request;
 check(ids.download.disabled&&runtime.getReport()===null,'in-flight old report suppressed after repeat edit');
 request=audit();resolve();await request;
 check(!ids.download.disabled&&runtime.getReport().spec.expected_technical_reps===3&&runtime.getReport().status==='blocked','fresh rerun reflects 3 planned repeats');
 for(const id of ['grp','ref','minn','pair','batch']){
  const e=ids[id];if(id==='batch')e.checked=true;else e.value=id==='minn'?'4':'changed';e.fire(id==='batch'?'change':'input');
  check(ids.download.disabled&&runtime.getReport()===null,'control '+id+' invalidates report');
  // Avoid relying on equivalent design conditions in mock, merely complete audit.
  request=audit();resolve();await request;
 }
 for (const [id,key] of [['reps','expected_technical_reps'],['minn','minimum_biological_n']]) {
  await runtime.sample('/clean.csv');
  const e=ids[id];
  let focused=false;
  e.focus=()=>{focused=true};
  e.value='';e.validity={badInput:true};e.fire('input');
  request=audit();
  check(!pending.length,id+' unfinished input never starts an audit');
  await request;
  check(focused&&ids.report.children[0].textContent.includes('No audit was run.')&&
        ids.download.disabled&&runtime.getReport()===null&&!ids.run.disabled,id+' invalid input focuses field and leaves no report');
  e.validity={badInput:false};e.fire('input');
  request=audit();check(!Object.hasOwn(pending[0].req.spec,key),id+' intentionally blank remains optional');
  resolve();await request;
  for (const invalid of ['0','1.5','9007199254740993']) {
   e.value=invalid;e.fire('input');request=audit();
   check(!pending.length&&ids.download.disabled,id+' rejects '+invalid+' before submission');
   await request;
  }
  e.value='4';e.fire('input');request=audit();
  check(pending[0].req.spec[key]===4,id+' corrected integer reaches the audit');
  resolve();await request;
 }
 return asserts;
}
;
const original=process.argv.includes("--expect-original");
const filename=process.argv[2] && !original ? process.argv[2] : original && process.argv[3] ? process.argv[3] : path.resolve(__dirname,"../web/index.html");
run(fs.readFileSync(filename,"utf8"),!original).then(results=>{for(const line of results)console.log("PASS: "+line);}).catch(err=>{console.error(err);process.exitCode=1;});

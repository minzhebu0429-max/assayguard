// Dependency-free bilingual UI regression: node tests/test_bilingual_ui.js
const fs=require("node:fs"),path=require("node:path");
const run=async html=>{
 const js=html.match(/<script>([\s\S]*?)<\/script>/)[1], all=[];
 class Elem {
  constructor(t='div'){this.tag=t;this.value='';this.checked=false;this.disabled=false;this.children=[];this.listeners={};this.textContent='';this.dataset={};all.push(this)}
  append(...items){this.children.push(...items)}
  replaceChildren(...items){this.children=items}
  addEventListener(n,f){(this.listeners[n]||=[]).push(f)}
  fire(n){for(const f of this.listeners[n]||[])f()}
  setAttribute(k,v){if(k.startsWith('data-'))this.dataset[k.slice(5).replace(/-([a-z])/g,(_,x)=>x.toUpperCase())]=v;else this[k]=v;}
 }
 class Option extends Elem{constructor(text,value){super('option');this.textContent=text;this.value=value}}
 const ids={};for(const m of html.matchAll(/\bid="([^"]+)"/g))ids[m[1]]=new Elem();
 const staticNode=new Elem();staticNode.dataset={en:"Audit data",zh:"审计数据"};staticNode.textContent="Audit data";
 const dom={documentElement:{lang:"en"},title:"AssayGuard | Research data preflight",getElementById:id=>ids[id],createElement:t=>new Elem(t),querySelectorAll(s){if(s==='*')return all;let k=s.slice(6,-1).replace(/-([a-z])/g,(_,x)=>x.toUpperCase());return all.filter(x=>Object.hasOwn(x.dataset,k))}};
 let pending=[];
 const spec={experimental_unit_confirmed:true,expected_groups:["control","treated"],reference_group:"control",expected_technical_reps:2,minimum_biological_n:3};
 const fetch=async(path,opts)=>{if(path==="/clean.csv")return{ok:true,arrayBuffer:async()=>Uint8Array.from([1,2,3]).buffer};if(path==="/design.json")return{ok:true,json:async()=>spec};if(path==="/headers")return{ok:true,json:async()=>({headers:["真实样本","raw group"]})};if(path==="/audit")return new Promise(resolve=>pending.push({resolve,body:JSON.parse(opts.body)}));throw Error(path)};
 const runtime=new Function('document','fetch','btoa','Option',js+'\nreturn {sample,design,getReport:()=>lastReport,getFields:()=>fieldControls,getEpoch:()=>reportEpoch};')(dom,fetch,()=> 'bytes',Option);
 const checks=[];function check(v,m){if(!v)throw Error(m);checks.push(m)}
 const lang=v=>{ids["ui-language"].value=v;ids["ui-language"].fire("change")};
 check(dom.documentElement.lang==="en","English default");
 await runtime.sample("/clean.csv");
 const oldDesign=JSON.stringify(runtime.design()),epoch=runtime.getEpoch();
 lang("zh-CN");check(staticNode.textContent==="审计数据"&&dom.documentElement.lang==="zh-CN","static UI toggle");
 check(ids.fileInfo.textContent==="合成示例：clean.csv","dynamic source feedback localized");
 check(JSON.stringify(runtime.design())===oldDesign&&runtime.getEpoch()===epoch,"language switch preserves design and epoch");
 let request=ids.run.onclick();let q=pending.shift();lang("en");
 const report={status:"pass",spec:q.body.spec,blockers:0,warnings:0,measurement_rows_read:12,counts_are_provisional:false,group_summary:[{analyte:"raw analyte",group:"raw group",candidate_n:2,measurement_rows:4,technical_repeats_per_sample:[2,2]}],findings:[],input_sha256:"synthetic"};
 q.resolve({ok:true,json:async()=>report});await request;
 check(ids.report.children[0].textContent==="No structural blockers","in-flight language toggle yields current-language report");
 lang("zh-CN");check(ids.report.children[0].textContent==="无结构性阻断问题"&&!ids.download.disabled,"existing report localized and downloadable");
 check(runtime.getReport()===report&&JSON.stringify(report.spec)===oldDesign,"report and design remain unchanged");
 check(all.some(x=>x.textContent==="raw group"),"source group stays untranslated");
 ids.confirm.checked=false;ids.confirm.fire("change");check(ids.download.disabled&&ids.report.children[0].textContent==="就绪","design invalidation preserved in Chinese");
 await ids.headers.onclick();const fields=runtime.getFields();fields.sample_id.select.value="0";check(fields.sample_id.select.children[0].textContent==="选择原始字段","dynamic mapping option localized");
 check(fields.sample_id.select.children[1].textContent==="真实样本","raw header unchanged");
 lang("en");check(fields.sample_id.select.value==="0"&&fields.sample_id.select.children[0].textContent==="Choose source column","language toggle preserves chosen mapping");
 check(ids["map-confirm"].checked===false&&ids["confirm"].checked===false,"language toggle cannot confirm mapping or independence");
 let req=ids.run.onclick(), p=pending.shift();p.resolve({ok:false,json:async()=>({error:"Raw backend error"})});await req;lang("zh-CN");check(ids.report.children[0].textContent==="审计失败（原始错误）：Raw backend error","backend error preserved with Chinese context");check(ids.download.disabled,"failed report remains non-downloadable");
 const finding={code:"paired_groups_not_observed",severity:"blocker",groups:["control","treated"]};
 const blocked={...report,status:"blocked",blockers:1,counts_are_provisional:true,findings:[finding]};
 let pairReq=ids.run.onclick(),pairResponse=pending.shift();pairResponse.resolve({ok:true,json:async()=>blocked});await pairReq;
 check(all.some(x=>x.textContent==="未观察到任何声明的配对组别 · 阻断"),"missing declared paired groups shown in Chinese");
 lang("en");check(all.some(x=>x.textContent==="None of the declared paired groups observed · blocker"),"missing declared paired groups shown in English");
 check(runtime.getReport()===blocked&&JSON.stringify(blocked.findings[0])===JSON.stringify(finding),"new finding preserved unchanged in JSON report");
 return checks;
};
run(fs.readFileSync(process.argv[2]||path.resolve(__dirname,"../web/index.html"),"utf8")).then(results=>{for(const line of results)console.log("PASS: "+line)}).catch(e=>{console.error(e);process.exitCode=1});

// Dependency-free converter GUI regression: node tests/test_plate96_ui.js
// Uses mock DOM and backend replies, does not assert HTTP/server conversion.
const fs=require("node:fs"),path=require("node:path");
const run=async html=>{
 const js=html.match(/<script>([\s\S]*?)<\/script>/)[1],all=[];
 let downloads=[],pending=[],currentBlob;
 class Elem{
  constructor(t='div'){this.tag=t;this.value='';this.checked=false;this.disabled=false;this.children=[];this.listeners={};this.textContent='';this.dataset={};this.files=[];all.push(this)}
  append(...items){this.children.push(...items)} replaceChildren(...items){this.children=items}
  addEventListener(n,f){(this.listeners[n]||=[]).push(f)} fire(n){for(const f of this.listeners[n]||[])f()}
  setAttribute(k,v){this[k]=v} click(){if(this.tag==='a')downloads.push({name:this.download,parts:currentBlob.parts})}
 }
 const ids={};for(const m of html.matchAll(/\bid="([^"]+)"/g))ids[m[1]]=new Elem();
 ids["plate96-delimiter"].value="comma";for(const id of ["plate96-confirm","plate96-run","plate96-csv","plate96-manifest"])ids[id].disabled=true;
 const dom={documentElement:{lang:"en"},title:"AssayGuard",getElementById:id=>ids[id],createElement:t=>new Elem(t),querySelectorAll(s){return s==="*"?all:[]}};
 const spec={experimental_unit_confirmed:true,expected_groups:["control","treated"],reference_group:"control",expected_technical_reps:2,minimum_biological_n:3};
 const fetch=async(path,opts)=>{if(path==="/clean.csv")return{ok:true,arrayBuffer:async()=>Uint8Array.from([3]).buffer};if(path==="/design.json")return{ok:true,json:async()=>spec};return new Promise(resolve=>pending.push({path,resolve,body:JSON.parse(opts.body)}))};
 class FakeBlob{constructor(parts){this.parts=parts}}
 const runtime=new Function("document","fetch","btoa","atob","Blob","URL","setTimeout",js+"\nreturn {sample,design,getReport:()=>lastReport,getEpoch:()=>reportEpoch,getResult:()=>plateResult};")(dom,fetch,s=>s,s=>s,FakeBlob,{createObjectURL(b){currentBlob=b;return"mock"},revokeObjectURL(){}},f=>f());
 const checks=[];function check(v,m){if(!v)throw Error(m);checks.push(m)}
 const e=id=>ids["plate96-"+id],lang=v=>{ids["ui-language"].value=v;ids["ui-language"].fire("change")};
 const upload=async(kind,name,a)=>{e(kind).files=[{name,size:a.length,arrayBuffer:async()=>Uint8Array.from(a).buffer}];await e(kind).onchange()};
 const set=(id,v)=>{e(id).value=v;e(id).fire("input")},confirm=()=>{e("confirm").checked=true;e("confirm").fire("change")};
 const report={status:"pass",spec,blockers:0,warnings:0,measurement_rows_read:12,counts_are_provisional:false,group_summary:[],findings:[],input_sha256:"mock"};
 const manifest={experimental_unit_confirmed:false,total_wells:96,retained:4,excluded:2,unplanned_blank:90,wells:[]};
 const reply=()=>({ok:true,json:async()=>({mapped_b64:"mapped",manifest})});
 await runtime.sample("/clean.csv");let a=ids.run.onclick(),q=pending.shift();q.resolve({ok:true,json:async()=>report});await a;
 const design=JSON.stringify(runtime.design()),epoch=runtime.getEpoch();
 check(e("confirm").disabled&&e("run").disabled,"converter disabled without inputs");
 await upload("matrix","<raw matrix>",[65]);await upload("map","mapping.csv",[66]);set("exp","exp1");set("analyte","OD");set("unit","AU");
 check(!e("confirm").disabled&&e("run").disabled,"both files/constants require explicit confirmation");
 confirm();let p=e("run").onclick();q=pending.shift();check(q.path==="/plate96"&&JSON.stringify(q.body)===JSON.stringify({matrix_b64:"A",map_b64:"B",experiment_id:"exp1",analyte:"OD",unit:"AU",delimiter:"comma",mapping_confirmed:true}),"exact endpoint and payload; no independent-unit confirmation");
 lang("zh-CN");check(e("confirm").checked&&e("run").disabled&&e("matrix-info").textContent.includes("<raw matrix>"),"switch language during request preserves state and raw filename");
 q.resolve(reply());await p;
 check(e("counts").children.map(c=>c.children[0].textContent).join(",")==="4,2,90"&&e("counts").children[0].children[1].textContent==="保留孔","localized counts from actual manifest");
 check(runtime.getReport()===report&&runtime.getEpoch()===epoch&&JSON.stringify(runtime.design())===design&&!ids.download.disabled,"main audit state untouched");
 check(!e("csv").disabled&&!e("manifest").disabled,"converter downloads enabled");
 e("csv").onclick();e("manifest").onclick();check(downloads[0].name==="plate96-mapped.csv"&&String.fromCharCode(...downloads[0].parts[0])==="mapped"&&JSON.parse(downloads[1].parts[0]).experimental_unit_confirmed===false,"download exact mapped bytes and raw manifest");
 lang("en");check(e("counts").children[0].children[1].textContent==="Retained wells"&&e("confirm").checked&&!e("csv").disabled,"toggle preserves completed converter result");
 set("unit","mAU");check(e("run").disabled&&e("csv").disabled&&e("manifest").disabled&&!e("confirm").checked,"constant change invalidates only converter");
 confirm();p=e("run").onclick();q=pending.shift();set("exp","exp2");q.resolve(reply());await p;
 check(runtime.getResult()===null&&e("csv").disabled&&!e("confirm").checked,"stale response ignored after edit");
 let resolveRead;e("matrix").files=[{name:"old",size:1,arrayBuffer:()=>new Promise(r=>resolveRead=r)}];let old=e("matrix").onchange();await upload("matrix","new matrix",[90]);resolveRead(Uint8Array.from([88]).buffer);await old;
 check(e("matrix-info").textContent.includes("new matrix"),"late file read ignored");
 confirm();p=e("run").onclick();q=pending.shift();check(q.body.matrix_b64==="Z"&&q.body.experiment_id==="exp2","fresh conversion uses current file and constants");
 q.resolve({ok:false,json:async()=>({error:"raw <error>"})});await p;lang("zh-CN");
 check(e("status").textContent.includes("raw <error>")&&e("csv").disabled,"raw backend error shown safely; no stale downloads");
 e("map").files=[{name:"oversize",size:1048577,arrayBuffer:async()=>{throw Error("must not read")}}];await e("map").onchange();
 check(e("confirm").disabled&&e("run").disabled&&e("map-info").textContent.includes("1 MiB"),"oversize input rejected before read");
 return checks;
};
run(fs.readFileSync(process.argv[2]||path.resolve(__dirname,"../web/index.html"),"utf8")).then(results=>{for(const line of results)console.log("PASS: "+line)}).catch(e=>{console.error(e);process.exitCode=1});

import { spawn } from 'node:child_process';
const CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const URL = "file:///Users/wangtianqing/Project/finance/ai-industry-analysis/dashboard/index.html?cdp=3#scenario";
const proc = spawn(CHROME, ["--remote-debugging-port=9333","--user-data-dir=/tmp/cdp_profile3","--no-first-run","--window-size=1400,900",URL],{stdio:"ignore"});
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
let wsUrl=null;
for(let i=0;i<20;i++){await sleep(500);try{const l=await(await fetch("http://127.0.0.1:9333/json/list")).json();const pg=l.find(t=>t.type==="page"&&t.url.includes("index.html"));if(pg){wsUrl=pg.webSocketDebuggerUrl;break;}}catch{}}
const ws=new WebSocket(wsUrl);
await new Promise(r=>ws.onopen=r);
let id=0;const send=(m,p={})=>ws.send(JSON.stringify({id:++id,method:m,params:p}));
const logs=[];
ws.onmessage=ev=>{const m=JSON.parse(ev.data);
 if(m.method==="Runtime.exceptionThrown"){const d=m.params.exceptionDetails;logs.push("[EXC] "+d.text+" | "+(d.exception?.description||"").slice(0,500)+" | line "+d.lineNumber);}
 if(m.method==="Runtime.consoleAPICalled"&&m.params.type==="error"){logs.push("[console.error] "+m.params.args.map(a=>a.value??a.description??"").join(" ").slice(0,300));}
 if(m.method==="Log.entryAdded"){logs.push("[log] "+m.params.entry.text.slice(0,200));}};
send("Runtime.enable");send("Page.enable");send("Log.enable");
send("Page.reload",{ignoreCache:true});
await sleep(6000);
const evalReq=(expr)=>new Promise(res=>{send("Runtime.evaluate",{expression:expr,returnByValue:true});const h=ev=>{const m=JSON.parse(ev.data);if(m.id===id){res(m.result.result.value);ws.removeEventListener("message",h);}};ws.addEventListener("message",h);});
console.log("_sdLog:", JSON.stringify(await evalReq("window._sdLog||'无'")));
console.log("canvas:", await evalReq("(()=>{const c=document.querySelector('#sdllmtkChart canvas');return c?c.width+'x'+c.height:'无'})()"));
console.log("=== 捕获的异常 ===");
console.log(logs.length?logs.slice(0,10).join("\n"):"（无）");
ws.close();proc.kill();

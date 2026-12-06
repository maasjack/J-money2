// Run: node tests/ledger-persistence.mjs (Node 22+, Python 3)
import fs from 'node:fs';
import vm from 'node:vm';
import os from 'node:os';
import path from 'node:path';
import net from 'node:net';
import {spawn} from 'node:child_process';
import assert from 'node:assert/strict';
const root=path.resolve(import.meta.dirname,'..');
const html=fs.readFileSync(path.join(root,'goldnest/app/www/pages/index.html'),'utf8');
const source=html.slice(html.indexOf('// ============ 全局状态'),html.lastIndexOf('</script>'));
const fn=name=>{const a=source.indexOf('function '+name+'(');assert(a>=0);return (source.slice(a-6,a)==='async '?'async ':'')+source.slice(a,source.indexOf('\n}',a)+2);};
const dir=fs.mkdtempSync(path.join(os.tmpdir(),'jam-regression-'));
const socket=net.createServer();await new Promise(r=>socket.listen(0,'127.0.0.1',r));
const port=socket.address().port;await new Promise(r=>socket.close(r));
const base=`http://127.0.0.1:${port}`;
const fixture='id,date,account,balance,diff,note,holder,category\n1,2026-11-01,TEST_ACCOUNT,12345,0,,TEST_MEMBER,现金类\n\n#MEMBERS\n[{"name":"TEST_MEMBER"}]\n#SILENT\n[]\n\n';
const empty='id,date,account,balance,diff,note,holder,category\n\n#MEMBERS\n[]\n#SILENT\n[]';
const file=path.join(dir,'data.csv');
const server=spawn('python3',[path.join(root,'goldnest/app/server/server.py'),'--port',String(port),'--data-dir',dir],{stdio:'ignore'});
let token='';
const authed=(url,opts={})=>fetch(url,{...opts,headers:{...(opts.headers||{}),'X-Goldnest-Token':token}});
function client(cache,mode='ok'){
 const local=new Map(cache?[['family_asset_data',cache]]:[]),calls=[],events={},status={};
 const c=vm.createContext({console:{log(){},error(){}},document:{getElementById:()=>status},localStorage:{getItem:k=>local.get(k)||null,setItem:(k,v)=>local.set(k,v)},appUrl:x=>x,normalizeDate:x=>x,renderAll(){},window:{addEventListener:(name,fn)=>events[name]=fn},fetch:(url,opts)=>{
  calls.push({url,method:opts?.method||'GET'});
  if(url==='/api/load'){
   if(mode==='network')return Promise.reject(Error('simulated network failure'));
   if(mode==='http')return Promise.resolve(new Response('error',{status:503}));
   if(mode==='json')return Promise.resolve(new Response('{"ok":false,"error":"read failed"}',{headers:{'Content-Type':'application/json','X-Ledger-Revision':'test'}}));
   if(mode==='invalid')return Promise.resolve(new Response('<html>error</html>',{headers:{'X-Ledger-Revision':'test'}}));
   if(mode==='old-server')return Promise.resolve(new Response(fixture));
  }
  return authed(base+url,opts);
 }});
 vm.runInContext('let records=[],familyMembers=[];\n'+source.slice(source.indexOf('let ledgerReady='),source.indexOf('// 沉默账户'))+'\n'+['backgroundRemoteLoad','recordsToCsv','saveToCSV','parseCsvContent','loadFromCSV','parseCSVLine','csvEscape'].map(fn).join('\n')+'\n'+source.match(/window.addEventListener\('beforeunload',e=>\{[\s\S]*?\n\}\);/)[0],c);
 return {c,calls,events,local,status,run:code=>vm.runInContext(code,c)};
}
const post=async(content,revision)=>{const r=await authed(base+'/api/save',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({content,revision})});return {status:r.status,...await r.json()};};
try{
 for(let i=0;i<100;i++){try{await fetch(base+'/api/auth/status');break;}catch{await new Promise(r=>setTimeout(r,50));}}
 const unauth=await fetch(base+'/api/load');
 assert.equal(unauth.status,401);
 console.log('PASS unauthenticated /api/load returns 401');
 const setupRes=await fetch(base+'/api/auth/setup',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({pin:'1234'})});
 const setupJson=await setupRes.json();
 assert.equal(setupJson.ok,true);
 token=setupJson.token;
 for(const cache of [null,fixture.replace('12345','100')]){
  for(const mode of ['network','http','json','invalid','old-server']){
   fs.writeFileSync(file,fixture);const p=client(cache,mode);
   p.run('loadFromCSV();saveToCSV();');
   assert.equal(p.calls.length,0);
   await p.run('backgroundRemoteLoad()');p.run('saveToCSV()');p.events.beforeunload({});
   assert.equal(p.run('ledgerReady'),false);assert.equal(p.calls.filter(c=>c.method==='POST').length,0);
   assert.equal(fs.readFileSync(file,'utf8'),fixture);
  }
 }
 console.log('PASS failed/untrusted loads + empty/stale caches never save');
 fs.writeFileSync(file,fixture);
 const p=client(null);await p.run('backgroundRemoteLoad()');p.events.beforeunload({});
 assert.equal(p.run('records.length'),1);assert.equal(fs.readFileSync(file,'utf8'),fixture);
 assert.equal(p.calls.length,1);console.log('PASS successful load/unload does not rewrite or remove blank lines');
 p.run('records[0].balance=200;saveToCSV();records[0].balance=300;saveToCSV()');
 let prevented=false;p.events.beforeunload({preventDefault(){prevented=true;}});assert(prevented);
 await p.run('ledgerSaveQueue');assert(fs.readFileSync(file,'utf8').includes(',300,'));assert.equal(p.run('ledgerReady'),true);
 console.log('PASS queued edits save in order, revision advances, pending writes warn on unload');
 const stale=client(fixture);await stale.run('backgroundRemoteLoad()');
 p.run('records[0].balance=400;saveToCSV()');await p.run('ledgerSaveQueue');
 stale.run('records[0].balance=500;saveToCSV()');await stale.run('ledgerSaveQueue');
 assert.equal(stale.run('ledgerReady'),false);assert(fs.readFileSync(file,'utf8').includes(',400,'));
 assert.equal((await post(empty)).status,409);
 console.log('PASS stale pages and old clients cannot overwrite newer ledger');
 fs.writeFileSync(file,empty);const clean=client(fixture);clean.run('loadFromCSV()');await clean.run('backgroundRemoteLoad()');
 assert.equal(clean.run('records.length'),0);assert.equal(clean.run('familyMembers.length'),0);
 console.log('PASS valid empty remote ledger clears stale cached records and members');
 fs.unlinkSync(file);const first=client(fixture);await first.run('backgroundRemoteLoad()');
 assert.equal(first.run('ledgerReady'),true);assert.equal(first.run('records.length'),0);
 first.run('records.push({id:1,date:"2026-11-07",account:"FIRST",balance:1});saveToCSV()');await first.run('ledgerSaveQueue');
 assert(fs.readFileSync(file,'utf8').includes('FIRST'));
 console.log('PASS first use can create a ledger after confirmed no-file response');
}finally{server.kill();fs.rmSync(dir,{recursive:true,force:true});}

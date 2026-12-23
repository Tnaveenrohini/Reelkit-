const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');
const {JSDOM,VirtualConsole}=require('jsdom');
const root=path.resolve(__dirname,'..');
const stamp=1766505600;
const sleep=()=>new Promise(r=>setTimeout(r,45));

function report(some=false){
  return {storage:true,checked_at:some?stamp:null,stale:some,samples:some?2:0,checks:[
    {id:'api',name:'Public API health',path:'/api/health',latest:some?{ok:true,status:200,latency_ms:86,reason:''}:null,passed:some?1:0,samples:some?2:0},
    {id:'motion',name:'Motion Studio',path:'/motion-studio',latest:some?{ok:false,status:503,latency_ms:120,reason:'HTTP error'}:null,passed:0,samples:some?2:0}
  ],history:some?[{checked_at:stamp,passed:1,checked:2}]:[],tool_metrics:{available:true,day:'2026-12-23',rows:some?[{name:'Ringtone',requests:3,success:2,failures:1,average_ms:150}]:[]},
  reports:{available:true,day:'2026-12-23',counts:{server:1,browser:0,visitor:2,ai:0,check:0}},
  wavi:{checked_at:stamp,open_groups:2,eligible:1},ran:some};
}
async function init(role='owner'){
  const errors=[],calls=[],console=new VirtualConsole();
  console.on('jsdomError',e=>errors.push(e));
  const dom=new JSDOM(fs.readFileSync(path.join(root,'templates/admin.html'),'utf8'),{url:'https://testserver/admin#live-health',runScripts:'outside-only',pretendToBeVisual:true,virtualConsole:console});
  const w=dom.window;
  w.scrollTo=()=>{};
  w.fetch=async(url,opt={})=>{
    calls.push({url,opt});
    let d={};
    if(url==='/api/admin/state')d={email:'owner@example.com',csrf:'test-token',role,sections:role==='owner'?['*']:['overview','health'],store:{ok:true},google:{connected:false},settings:{visibility:true},pages:[],redirects:{},n404:0,site_url:'https://testserver'};
    else if(url==='/api/admin/live-health/run')d=report(true);
    else if(url==='/api/admin/live-health')d=report(false);
    else if(url==='/api/admin/manage/alerts')d={rows:[]};
    else if(url==='/api/admin/messages')d={unread:0,rows:[]};
    return {ok:true,status:200,json:async()=>d};
  };
  for(const f of ['admin.js','admin-manage.js','admin-live-health.js'])
    vm.runInContext(fs.readFileSync(path.join(root,'templates',f),'utf8'),dom.getInternalVMContext(),{filename:f});
  await sleep();
  return {dom,w,calls,errors};
}

test('live health direct route is honest before any check, button posts protected and renders actual samples',async()=>{
  const {dom,w,calls,errors}=await init();
  try{
    const main=w.document.querySelector('#main');
    assert.equal(main.querySelector('h1').textContent,'Live Health Monitor');
    assert.match(main.textContent,/No check yet/);
    assert.match(main.textContent,/Not sampled/);
    assert.match(main.textContent,/Not continuous uptime/);
    assert.match(main.textContent,/No recorded tool\/API operations today/);
    assert.ok(!main.textContent.includes('null'));
    assert.ok(!calls.some(c=>c.url==='/api/admin/live-health/run'));
    const button=[...main.querySelectorAll('button')].find(b=>b.textContent==='Run live check');
    button.click();await sleep();
    const call=calls.find(c=>c.url==='/api/admin/live-health/run');
    assert.equal(call.opt.method,'POST');
    assert.equal(call.opt.headers['X-CSRF-Token'],'test-token');
    assert.deepEqual(JSON.parse(call.opt.body),{});
    assert.match(main.textContent,/50\.0%/);
    assert.match(main.textContent,/86 ms/);
    assert.match(main.textContent,/HTTP 503/);
    assert.match(main.textContent,/observation is stale/);
    assert.match(main.textContent,/Ringtone/);
    assert.match(main.textContent,/2 open groups · 1 eligible/);
    assert.ok(main.querySelector('a[href="#errors"]'));
    assert.deepEqual(errors,[]);
  }finally{dom.window.close();}
});

test('editor cannot open owner Live Health section directly',async()=>{
  const {dom,w,calls}=await init('editor');
  try{
    assert.equal(w.document.querySelector('a[data-s="live-health"]').hidden,true);
    assert.ok(!calls.some(c=>c.url.startsWith('/api/admin/live-health')));
  }finally{dom.window.close();}
});

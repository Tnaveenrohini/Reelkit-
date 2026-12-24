const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const {JSDOM,VirtualConsole}=require('jsdom');
const root=path.resolve(__dirname,'..'), stamp=1798000000;
const wait=()=>new Promise(r=>setTimeout(r,60));
async function init(role='owner'){
  const calls=[],errors=[],vc=new VirtualConsole();
  vc.on('jsdomError',e=>errors.push(e));
  const dom=new JSDOM(fs.readFileSync(path.join(root,'templates/admin.html'),'utf8'),{url:'https://testserver/admin#mission-control',runScripts:'outside-only',pretendToBeVisual:true,virtualConsole:vc});
  const w=dom.window;w.scrollTo=()=>{};
  let checks=0;
  w.fetch=async(url,opt={})=>{
    calls.push({url,opt}); let d={};
    if(url==='/api/admin/state')d={email:'owner@example.com',csrf:'token',role,sections:role==='owner'?['*']:['overview','health'],store:{ok:true},google:{connected:false},settings:{visibility:true},pages:[],redirects:{},n404:0,site_url:'https://testserver'};
    if(url==='/api/admin/messages')d={rows:[]};
    if(url==='/api/admin/mission-control'){
      checks++;d=checks===1?{observed_at:stamp,storage:true,continuity:{state:'not-observed'},operations:null,health:null}:{observed_at:stamp,storage:true,continuity:{state:'partial',last:{started_at:stamp-10,finished_at:stamp,stages:{seo:'passed',operations:'failed',growth:'skipped'}}},operations:{checked_at:stamp,stale:false,drafts_prepared:0,open_groups:3,eligible:0,needs_review:2,developer_state:'no-eligible-repair'},health:{checked_at:stamp,available:5,checked:6,stale:false}};
    }
    return {ok:true,status:200,json:async()=>d};
  };
  for(const f of ['admin.js','admin-manage.js','admin-mission-control.js'])vm.runInContext(fs.readFileSync(path.join(root,'templates',f),'utf8'),dom.getInternalVMContext(),{filename:f});
  await wait();return {dom,w,calls,errors};
}
test('mission control reads recorded status and refreshes without running jobs',async()=>{
  const {dom,w,calls,errors}=await init();
  try{
    const main=w.document.querySelector('#main');
    assert.equal(main.querySelector('h1').textContent,'Wavi Mission Control');
    assert.match(main.textContent,/Awaiting first run/);
    assert.match(main.textContent,/Not recorded/);
    assert.doesNotMatch(main.textContent,/null|undefined/);
    assert.match(main.textContent,/not continuous live staffing/);
    assert.ok(main.querySelector('a[href$="wavi-safe-repair.yml"]'));
    [...main.querySelectorAll('button')].find(x=>x.textContent==='Refresh report').click();
    await wait();
    assert.match(main.textContent,/Partial result/);
    assert.match(main.textContent,/Failed/);
    assert.match(main.textContent,/5 \/ 6/);
    assert.match(main.textContent,/No eligible repair/);
    assert.equal(calls.filter(c=>c.url==='/api/admin/mission-control').length,2);
    assert.ok(calls.every(c=>!c.opt.method||c.opt.method==='GET'));
    assert.deepEqual(errors,[]);
  }finally{dom.window.close()}
});
test('editor cannot view mission control or request its report',async()=>{
  const {dom,w,calls}=await init('editor');
  try{assert.equal(w.document.querySelector('a[data-s="mission-control"]').hidden,true);assert.ok(!calls.some(c=>c.url==='/api/admin/mission-control'))}finally{dom.window.close()}
});

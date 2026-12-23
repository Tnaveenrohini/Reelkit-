const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');
const {JSDOM,VirtualConsole}=require('jsdom');
const root=path.resolve(__dirname,'..');
const wait=()=>new Promise(r=>setTimeout(r,40));
async function page({connected=true,error=false,missing=false,zeroBaseline=false,late=false}={}){
  const errors=[],calls=[],console=new VirtualConsole();
  console.on('jsdomError',e=>errors.push(e));
  const dom=new JSDOM(fs.readFileSync(path.join(root,'templates/admin.html'),'utf8'),{url:'https://testserver/admin#growth-dashboard',runScripts:'outside-only',pretendToBeVisual:true,virtualConsole:console});
  const w=dom.window; w.scrollTo=()=>{};
  w.fetch=async(url,options={})=>{
    calls.push({url,options});
    let data={},ok=true,status=200;
    if(url==='/api/admin/state')data={email:'test@example.com',csrf:'test',role:'editor',sections:['overview','growth-dashboard','gsc','mini-ai','health','guides','meta'],store:{ok:true,kind:'memory'},google:{configured:true,connected},settings:{visibility:true,gsc_site:'sc-domain:waverise.in'},pages:[],redirects:{},n404:0,site_url:'https://testserver',cron:false};
    else if(url.startsWith('/api/admin/gsc/growth?')){
      if(error){ok=false;status=502;data={detail:'Google unavailable'}}
      else data={site:'sc-domain:waverise.in',days:Number(url.split('=')[1]),start:'2026-11-23',end:'2026-12-20',previous_start:'2026-10-26',previous_end:'2026-11-22',totals:missing?null:{clicks:25,impressions:2000,ctr:.0125,position:12},previous:zeroBaseline?{clicks:0,impressions:0,ctr:null,position:null}:{clicks:5,impressions:1000,ctr:.005,position:24},series:[{date:'2026-12-20',clicks:2,impressions:50,position:8}],queries:3,pages:4,row_limit:100,opportunities:[{kind:'query',value:'<img src=x onerror=alert(1)>',clicks:2,impressions:300,ctr:.00667,position:9,reason:'Visible but few clicks',action:'Review matching landing pages.'}],guide_report:'Guide inventory: 25 published, 2 drafts.',checked_at:1798000000};
    }
    return {ok,status,json:async()=>data};
  };
  const load=f=>vm.runInContext(fs.readFileSync(path.join(root,'templates',f),'utf8'),dom.getInternalVMContext(),{filename:f});
  load('admin.js');load('admin-manage.js');if(late)await wait();load('admin-growth-dashboard.js');
  await wait();return {dom,w,calls,errors};
}
test('shows measured periods, candidate safely as text, and refresh without writes',async()=>{
  const {dom,w,calls,errors}=await page();
  try{
    const main=w.document.querySelector('#main');
    assert.equal(main.querySelector('h1').textContent,'SEO Growth Dashboard');
    assert.match(main.textContent,/2026-11-23.*2026-12-20/);
    assert.match(main.textContent,/400% vs previous/);
    assert.match(main.textContent,/Better by 12 positions/);
    assert.match(main.textContent,/Guide inventory: 25 published, 2 drafts/);
    assert.match(main.textContent,/<img src=x onerror=alert\(1\)>/);
    assert.equal(main.querySelector('img'),null);
    assert.match(main.textContent,/missing dates are not treated as zero/);
    [...main.querySelectorAll('button')].find(b=>b.textContent==='7 days').click();await wait();
    assert.ok(calls.some(c=>c.url==='/api/admin/gsc/growth?days=7'));
    assert.ok(calls.every(c=>c.options.method==='GET'));
    assert.deepEqual(errors,[]);
  }finally{dom.window.close()}
});
test('no connection or absent report never fakes counts',async()=>{
  const no=await page({connected:false}),missing=await page({missing:true}),bad=await page({error:true});
  try{
    assert.match(no.w.document.querySelector('#main').textContent,/not connected/);
    assert.ok(!no.calls.some(c=>c.url.startsWith('/api/admin/gsc/growth')));
    assert.match(missing.w.document.querySelector('#main').textContent,/unavailable metrics are shown as dashes, not zero/);
    assert.match(bad.w.document.querySelector('#main').textContent,/No traffic or opportunity numbers were inferred/);
    assert.deepEqual([...no.errors,...missing.errors,...bad.errors],[]);
  }finally{no.dom.window.close();missing.dom.window.close();bad.dom.window.close()}
});

test('late script registration and zero baseline remain correct',async()=>{
  const {dom,w,calls,errors}=await page({late:true,zeroBaseline:true});
  try{
    const main=w.document.querySelector('#main');
    assert.equal(main.querySelector('h1').textContent,'SEO Growth Dashboard');
    assert.match(main.textContent,/Previously 0 · change \+25/);
    assert.ok(!main.textContent.includes('Infinity'));
    assert.deepEqual(errors,[]);
  }finally{dom.window.close()}
});

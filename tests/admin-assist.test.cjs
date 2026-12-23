const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');
const {JSDOM,VirtualConsole}=require('jsdom');
const root=path.resolve(__dirname,'..'),wait=()=>new Promise(r=>setTimeout(r,40));

const trends={checked:1,note:'Public feeds only.',sources:[{source:'Product Hunt',ok:true,detail:'2 read, 1 tool-related'},{source:'Reddit',ok:false,detail:'HTTP 403'}],
  items:[{title:'<img src=x onerror=alert(1)> photo tool',link:'javascript:alert(1)',source:'Product Hunt',categories:['photo'],existing:[{name:'Photo MB to KB',path:'/photo-mb-to-kb'}],idea:'Refresh its guide.',score:30}]};

async function page(role){
  const errors=[],calls=[],vc=new VirtualConsole();vc.on('jsdomError',e=>errors.push(e));
  const dom=new JSDOM(fs.readFileSync(path.join(root,'templates/admin.html'),'utf8'),{url:'https://testserver/admin#assist',runScripts:'outside-only',pretendToBeVisual:true,virtualConsole:vc});
  const w=dom.window;w.scrollTo=()=>{};
  const sections=role==='owner'?['*']:['overview','assist','mini-ai'];
  w.fetch=async(url,o={})=>{
    const body=o.body?JSON.parse(o.body):undefined;calls.push({url,body,headers:o.headers});let data={};
    if(url==='/api/admin/state')data={email:role+'@example.com',csrf:'csrf-value',role,sections,store:{ok:true,kind:'memory'},google:{configured:true,connected:false},settings:{visibility:true}};
    else if(url==='/api/admin/assist')data={version:'mini-wavi-assistant-6',role,can:{watch:role==='owner',analyser:role==='owner',writer:true,trends:true},
      tools:[{id:'reduce',label:'Photo MB to KB'}],kinds:[{id:'instagram',label:'Instagram caption'}],langs:[{id:'en',label:'English'},{id:'te',label:'Telugu-English'}],
      ...(role==='owner'?{watch:{available:true,open_24h:2,open_7d:3,by_source:{server:2},ops_last:1,ops_priority:'Fix server errors first.'}}:{})};
    else if(url==='/api/admin/assist/tools')data={available:true,attention:1,seo_checked:null,note:'Recorded data only.',rows:[{id:'reduce',name:'Photo MB to KB',path:'/photo-mb-to-kb',enabled:true,errors:2,error_hits:4,seo_errors:1,seo_warnings:0,steps:4,faqs:3,guides:1,requests_7d:null,failures_7d:null,score:55,notes:['2 open error group(s).']}]};
    else if(url==='/api/admin/assist/write')data={ok:true,answer:'Draft ready. Nothing was saved.',draft:{title:'Photo MB to KB: Instagram caption',body:'Caption text',kind:'instagram',lang:'en',path:'/photo-mb-to-kb'}};
    else if(url==='/api/admin/assist/trends')data=body?trends:{last:null};
    return {ok:true,status:200,json:async()=>data};
  };
  for(const f of ['admin.js','admin-manage.js','admin-assist.js'])vm.runInContext(fs.readFileSync(path.join(root,'templates',f),'utf8'),dom.getInternalVMContext(),{filename:f});
  await wait();await wait();return {dom,w,calls,errors};
}
const btn=(w,label)=>[...w.document.querySelectorAll('#main button')].find(b=>b.textContent===label);

test('owner sees bug watch, analyser, writer and trends; actions send CSRF',async()=>{
  const {dom,w,calls,errors}=await page('owner');
  try{
    const main=w.document.querySelector('#main');
    assert.equal(main.querySelector('h1').textContent,'Mini Wavi Assistant');
    for(const t of ['Bug watch','Tools analyser','Editor & content writer','Trending tools finder'])assert.ok([...main.querySelectorAll('h2')].some(h=>h.textContent===t),t);
    btn(w,'Analyse all tools').click();await wait();
    assert.ok(main.textContent.includes('2 open error group(s).'));
    w.document.querySelector('select[aria-label="Tool to write about"]').value='reduce';
    btn(w,'Write draft').click();await wait();
    const write=calls.find(c=>c.url==='/api/admin/assist/write');
    assert.deepEqual(write.body,{tool:'reduce',kind:'instagram',lang:'en',variant:0});assert.equal(write.headers['X-CSRF-Token'],'csrf-value');
    assert.equal(main.querySelector('textarea[aria-label="Draft text"]').value,'Caption text');
    btn(w,'Find trending tools now').click();await wait();
    assert.ok(main.textContent.includes('<img src=x onerror=alert(1)> photo tool'));
    assert.equal(main.querySelector('img[src="x"]'),null);
    assert.equal([...main.querySelectorAll('a')].filter(a=>a.href.startsWith('javascript:')).length,0);
    assert.deepEqual(errors,[]);
  }finally{dom.window.close();}
});

test('editor gets writer and trends only',async()=>{
  const {dom,w,calls,errors}=await page('editor');
  try{
    const heads=[...w.document.querySelectorAll('#main h2')].map(h=>h.textContent);
    assert.ok(!heads.includes('Bug watch')&&!heads.includes('Tools analyser'));
    assert.ok(heads.includes('Editor & content writer')&&heads.includes('Trending tools finder'));
    assert.ok(!calls.some(c=>c.url==='/api/admin/assist/tools'));
    assert.deepEqual(errors,[]);
  }finally{dom.window.close();}
});

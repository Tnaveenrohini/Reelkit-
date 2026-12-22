const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');
const {JSDOM,VirtualConsole}=require('jsdom');
const root=path.resolve(__dirname,'..'),wait=()=>new Promise(resolve=>setTimeout(resolve,35));
const tools={video:{name:'Instagram Video',path:'/instagram-video-downloader'},batch:{name:'Batch downloads',path:'/batch-downloads'}};
const config=()=>({tools:{},batch:{max_links:10,concurrency:1,cooldown:0,requests_per_minute:120},announcement:{enabled:false,text:'',start:0,end:0,pause_downloads:false},
  alerts:{enabled:true,window_minutes:15,min_requests:10,failure_percent:50},ads:{enabled:true,client:'',slot:'',pages:['home'],placements:['hub']}});

async function adminPage(section,role='owner'){
  const errors=[],calls=[],cfg=config(),console=new VirtualConsole();console.on('jsdomError',e=>errors.push(e));
  const dom=new JSDOM(fs.readFileSync(path.join(root,'templates/admin.html'),'utf8'),{url:'https://testserver/admin#'+section,runScripts:'outside-only',pretendToBeVisual:true,virtualConsole:console});
  const w=dom.window;w.confirm=()=>true;w.scrollTo=()=>{};
  w.URL.createObjectURL=()=> 'blob:backup';w.URL.revokeObjectURL=()=>{};
  w.HTMLAnchorElement.prototype.click=function(){};
  const permissions=role==='owner'?['*']:role==='editor'?['overview','mini-ai','guides','announcements','meta','schema','gsc','ga','sitemap','indexing','health','e404','redirects']:['overview','messages','downloadstats','alerts'];
  w.fetch=async(url,options={})=>{
    const body=options.body?JSON.parse(options.body):undefined;calls.push({url,body,headers:options.headers});
    let data={};
    if(url==='/api/admin/state')data={email:role+'@example.com',csrf:'csrf-value',role,sections:permissions,store:{ok:true,kind:'memory'},google:{configured:true,connected:false},settings:{visibility:true},pages:[],redirects:{},n404:0,site_url:'https://testserver',cron:false};
    else if(url==='/api/admin/manage/config')data={config:cfg,tools,storage:true};
    else if(url.startsWith('/api/admin/manage/config/')){cfg[url.split('/').at(-1)]=body;data={ok:true,config:cfg};}
    else if(url.startsWith('/api/admin/manage/stats'))data={available:true,platforms:{instagram:{requests:2,success:1,failure:1,milliseconds:400,bytes:1024}},rows:[{day:'2026-11-04',platform:'instagram',operation:'download',requests:2,success:1,failure:1}]};
    else if(url==='/api/admin/manage/alerts')data={rows:[],settings:cfg.alerts};
    else if(url==='/api/admin/manage/roles')data={rows:[{email:'owner@example.com',role:'owner',bootstrap:true}]};
    else if(url==='/api/admin/manage/guides')data=body?{ok:true}:{rows:{},categories:[['photos','Photos']],tools};
    else if(url==='/api/admin/manage/history')data={rows:[]};
    else if(url==='/api/admin/manage/backups')data={version:1,created:1,payload:{},signature:'test-signature'};
    else if(url==='/api/admin/messages')data={rows:[],unread:0};
    else if(url==='/api/admin/health')data={report:null,history:[]};
    else if(url==='/api/admin/bot/operations')data=body?{version:'wavi-ops-5',checked_at:1,support:{drafts_prepared:1},repair:{open_groups:2},developer:{state:'no-eligible-repair'},priority:'Review draft',report:'Actual report'}:{available:true,last:null};
    else if(url==='/api/admin/bot/repair')data={available:true,version:'wavi-repair-4',samples:53,safe_guard:'already-present',draftable:0,categories:{'Admin configuration':1},rows:[{id:'abc',category:'Admin configuration',state:'Configuration check only',count:2,instruction:'Check deployment; do not change secrets.',draftable:false}]};
    else if(url==='/api/admin/mini-ai')data=body?{answer:'Draft only',draft:{title:'SEO title',description:'Original description',path:'/photo-mb-to-kb'},next_section:'meta'}:
      {version:'wavi-admin-mini-3',role,samples:92,actions:[{id:'metadata',label:'Draft SEO text'},...(role==='owner'?[{id:'inbox',label:'Visitor inbox count'}]:[])],tools:[{id:'reduce',label:'Photo MB to KB'}]};
    return {ok:true,status:200,json:async()=>data};
  };
  vm.runInContext(fs.readFileSync(path.join(root,'templates/admin.js'),'utf8'),dom.getInternalVMContext(),{filename:'admin.js'});
  vm.runInContext(fs.readFileSync(path.join(root,'templates/admin-manage.js'),'utf8'),dom.getInternalVMContext(),{filename:'admin-manage.js'});
  if(section==='mini-ai')vm.runInContext(fs.readFileSync(path.join(root,'templates/admin-bot.js'),'utf8'),dom.getInternalVMContext(),{filename:'admin-bot.js'});
  await wait();return {dom,w,calls,errors};
}

for(const [section,title] of [['tools','Tool manager'],['downloadstats','Download statistics'],['batchsettings','Batch settings'],['announcements','Announcements'],['guides','Guide editor'],['roles','Admin roles'],['backups','Settings backup & restore'],['alerts','Error alerts'],['ads','Ads manager']]){
  test('admin screen renders '+section,async()=>{
    const {dom,w,errors}=await adminPage(section);
    try{assert.equal(w.document.querySelector('#main h1')?.textContent,title);assert.deepEqual(errors,[]);assert.ok(!w.document.querySelector('#main').textContent.includes('null'));}
    finally{dom.window.close();}
  });
}

test('saving tool availability includes CSRF and persists the chosen switch',async()=>{
  const {dom,w,calls}=await adminPage('tools');
  try{
    w.document.querySelector('input[aria-label="Batch downloads"]').checked=false;
    [...w.document.querySelectorAll('#main button')].find(b=>b.textContent==='Save tool availability').click();await wait();
    const call=calls.find(c=>c.url==='/api/admin/manage/config/tools');assert.equal(call.body.batch,false);assert.equal(call.headers['X-CSRF-Token'],'csrf-value');
  }finally{dom.window.close();}
});

test('ads manager switches providers and saves both Adsterra formats',async()=>{
  const {dom,w,calls}=await adminPage('ads');
  try{
    const picker=w.document.querySelector('select[aria-label="Ad provider"]');
    const code=w.document.querySelector('textarea[aria-label="Adsterra Native Banner code"]');
    const direct=w.document.querySelector('input[aria-label="Adsterra Direct Link"]');
    assert.equal(picker.value,'adsense');
    picker.value='adsterra';
    picker.dispatchEvent(new w.Event('change'));
    assert.equal(code.closest('div').hidden,false);
    code.value='<script src="https://example.com/21/00000000000000000000000000000000"></script><div id="container-00000000000000000000000000000000"></div>';
    direct.value='https://example.com/4/00000000000000000000000000000000';
    [...w.document.querySelectorAll('#main button')].find(b=>b.textContent==='Save ad settings').click();
    await wait();
    const call=calls.find(c=>c.url==='/api/admin/manage/config/ads');
    assert.equal(call.body.provider,'adsterra');
    assert.equal(call.body.native_code,code.value);
    assert.equal(call.body.direct_url,direct.value);
    assert.equal(call.headers['X-CSRF-Token'],'csrf-value');
  }finally{dom.window.close();}
});

test('support navigation hides owner settings and rejects manual owner-section navigation',async()=>{
  const {dom,w,errors}=await adminPage('downloadstats','support');
  try{
    assert.equal(w.document.querySelector('a[data-s="roles"]').hidden,true);
    assert.equal(w.document.querySelector('a[data-s="messages"]').hidden,false);
    w.location.hash='roles';await wait();await wait();
    assert.equal(w.document.querySelector('#main h1').textContent,'Support overview');assert.deepEqual(errors,[]);
  }finally{dom.window.close();}
});

test('editor can save an announcement without seeing owner-only settings',async()=>{
  const {dom,w,calls}=await adminPage('announcements','editor');
  try{
    const text=w.document.querySelector('textarea[aria-label="Announcement text"]');text.value='Scheduled maintenance';text.dispatchEvent(new w.Event('input'));
    w.document.querySelector('input[aria-label="Show announcement"]').checked=true;
    [...w.document.querySelectorAll('#main button')].find(b=>b.textContent==='Save announcement').click();await wait();
    const call=calls.find(c=>c.url==='/api/admin/manage/config/announcement');assert.equal(call.body.text,'Scheduled maintenance');assert.equal(call.body.enabled,true);
    assert.equal(w.document.querySelector('a[data-s="roles"]').hidden,true);
  }finally{dom.window.close();}
});

test('guide editor previews text safely and submits a publish action',async()=>{
  const {dom,w,calls,errors}=await adminPage('guides');
  try{
    const fill=(selector,value)=>{const el=w.document.querySelector(selector);el.value=value;el.dispatchEvent(new w.Event('input'));};
    fill('input[aria-label="Guide address"]','new-guide');fill('input[aria-label="Guide title"]','A helpful guide');
    fill('textarea[aria-label="Short description"]','A helpful guide description.');fill('textarea[aria-label="Introduction"]','An introduction to this tool.');
    fill('textarea[aria-label="Section 1 text"]','<img src=x onerror=alert(1)>');
    [...w.document.querySelectorAll('#main button')].find(b=>b.textContent==='Preview').click();await wait();
    assert.equal(w.document.querySelector('.manage-preview img'),null);
    [...w.document.querySelectorAll('#main button')].find(b=>b.textContent==='Publish').click();await wait();
    const call=calls.find(c=>c.url==='/api/admin/manage/guides'&&c.body);assert.equal(call.body.action,'publish');assert.equal(call.body.guide.slug,'new-guide');assert.deepEqual(errors,[]);
  }finally{dom.window.close();}
});

test('workspace overview exposes useful shortcuts only to the allowed roles',async()=>{
  for(const role of ['owner','editor','support']){
    const {dom,w,errors}=await adminPage('overview',role);
    try{
      const d=w.document;
      assert.equal(d.querySelector('#roleBadge').textContent,role);
      assert.equal(d.querySelector('[aria-current="page"]').dataset.s,'overview');
      assert.deepEqual([...d.querySelectorAll('.quick-link')].map(a=>a.hash),
        role==='owner'?['#health','#guides','#messages','#tools']:role==='editor'?['#health','#guides']:[]);
      assert.deepEqual(errors,[]);
    }finally{dom.window.close();}
  }
});

test('section search respects roles, resets after navigation and works from the mobile menu',async()=>{
  const {dom,w,errors}=await adminPage('overview','editor');
  try{
    const d=w.document, menu=d.querySelector('#menuBtn'), field=d.querySelector('#navSearch');
    const search=value=>{field.value=value;field.dispatchEvent(new w.Event('input'));};
    menu.click();
    assert.equal(menu.getAttribute('aria-expanded'),'true');
    assert.equal(d.activeElement.id,'sideClose');
    search('roles');
    assert.equal(d.querySelector('#navEmpty').hidden,false);
    assert.equal(d.querySelector('[data-s="roles"]').hidden,true);
    search('guIDE');
    assert.equal(d.querySelector('#navEmpty').hidden,true);
    assert.deepEqual([...d.querySelectorAll('.side a:not([hidden])')].map(a=>a.dataset.s),['guides']);
    field.dispatchEvent(new w.KeyboardEvent('keydown',{key:'Enter',bubbles:true}));
    await wait();
    assert.equal(w.location.hash,'#guides');
    assert.equal(d.querySelector('#main h1').textContent,'Guide editor');
    assert.equal(menu.getAttribute('aria-expanded'),'false');
    assert.equal(field.value,'');
    assert.equal(d.activeElement.id,'main');
    assert.equal(d.querySelector('[data-s="roles"]').hidden,true);
    menu.click();
    w.dispatchEvent(new w.KeyboardEvent('keydown',{key:'Escape'}));
    assert.equal(d.activeElement.id,'menuBtn');
    assert.equal(menu.getAttribute('aria-expanded'),'false');
    assert.deepEqual(errors,[]);
  }finally{dom.window.close();}
});

test('editor local AI opens a reviewed draft without writing site content',async()=>{
  const {dom,w,calls,errors}=await adminPage('mini-ai','editor');
  try{
    const d=w.document;
    assert.equal(d.querySelector('#main h1').textContent,'Wavi Admin & Editor AI');
    assert.equal(d.querySelector('a[data-s="mini-ai"]').hidden,false);
    assert.equal(d.querySelector('a[data-s="bot"]').hidden,true);
    assert.ok(!d.querySelector('#main').textContent.includes('Visitor inbox count'));
    assert.ok(!d.querySelector('#main').textContent.includes('Wavi Repair Lab'));
    assert.ok(!d.querySelector('#main').textContent.includes('Wavi Operations AI'));
    d.querySelector('select[aria-label="Choose draft tool"]').value='reduce';
    [...d.querySelectorAll('#main button')].find(b=>b.textContent==='Draft SEO text').click();await wait();
    const written=calls.filter(c=>c.body);
    assert.equal(written.length,1);assert.equal(written[0].url,'/api/admin/mini-ai');
    assert.equal(written[0].body.tool,'reduce');assert.equal(written[0].body.task,'metadata');
    assert.equal(written[0].headers['X-CSRF-Token'],'csrf-value');
    assert.ok(d.querySelector('textarea[aria-label="Draft text"]').value.includes('SEO title'));
    assert.ok(d.querySelector('#main').textContent.includes('Nothing has been saved or published'));
    assert.deepEqual(errors,[]);
  }finally{dom.window.close()}
});

test('owner can run local repair diagnosis without sending a mutation',async()=>{
  const {dom,w,calls,errors}=await adminPage('mini-ai','owner');
  try{
    const d=w.document;
    const scan=[...d.querySelectorAll('#main button')].find(b=>b.textContent==='Diagnose error logs');
    assert.ok(scan);scan.click();await wait();
    assert.ok(d.querySelector('#main').textContent.includes('nothing to auto-publish'));
    assert.ok(d.querySelector('#main').textContent.includes('Configuration check only'));
    assert.ok(![...d.querySelectorAll('#main button')].some(b=>b.textContent==='Prepare tested repair draft'));
    assert.equal(calls.filter(c=>c.body).length,0);
    assert.deepEqual(errors,[]);
  }finally{dom.window.close()}
});

test('owner runs Wavi Operations and sees honest draft and repair status',async()=>{
  const {dom,w,calls,errors}=await adminPage('mini-ai','owner');
  try{
    const d=w.document;
    const run=[...d.querySelectorAll('#main button')].find(b=>b.textContent==='Run routine operations');
    assert.ok(run);run.click();await wait();
    assert.ok(d.querySelector('#main').textContent.includes('1 reply drafts'));
    assert.ok(d.querySelector('#main').textContent.includes('Developer: no-eligible-repair'));
    const writes=calls.filter(c=>c.body);
    assert.equal(writes.length,1);assert.equal(writes[0].url,'/api/admin/bot/operations');
    assert.equal(writes[0].headers['X-CSRF-Token'],'csrf-value');
    assert.deepEqual(errors,[]);
  }finally{dom.window.close()}
});

const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');
const {JSDOM,VirtualConsole}=require('jsdom');
const root=path.resolve(__dirname,'..');
const pause=()=>new Promise(r=>setTimeout(r,50));
const now=Math.floor(Date.now()/1000);
const rows=()=>[
 {id:'new',t:now-90,topic:'General question',message:'Question about image tool',name:'Test A',reply:'support@example.invalid',lang:'en',read:false},
 {id:'draft',t:now-2*86400,topic:'Bug report',message:'A previous export issue',name:'Test B',reply:'0000000000',lang:'en',draft:'Saved local draft',read:true,wavi_draft_source:'wavi-ops-5'},
 {id:'auto',t:now-3*86400,topic:'General question',message:'Sample answered question',name:'Test C',reply:'',read:false,wavi_page_reply:'Original answer from Wavi'},
 {id:'sent',t:now-3*86400,topic:'Feature request',name:'Test D',message:'Previously resolved request',reply:'visitor@example.invalid',draft:'Sent by human',read:true,replied:now-86400},
 {id:'unsafe',t:now-90,topic:'Bug report',message:'Legacy invalid destination <script>unsafe</script>',name:'Test E',reply:'visitor@example.invalid?bcc=other@example.invalid',draft:'Draft requiring safe destination',read:true},
];
async function page(role='owner',data=rows()){
  const errors=[],calls=[],vc=new VirtualConsole();vc.on('jsdomError',e=>errors.push(e));
  const dom=new JSDOM(fs.readFileSync(path.join(root,'templates/admin.html'),'utf8'),{url:'https://testserver/admin#messages',runScripts:'outside-only',pretendToBeVisual:true,virtualConsole:vc});
  const w=dom.window;w.scrollTo=()=>{};w.confirm=()=>true;
  const sections=role==='owner'?['*']:role==='support'?['overview','messages','errors']:['overview','mini-ai','guides'];
  w.fetch=async(url,o={})=>{
    const body=o.body?JSON.parse(o.body):undefined;calls.push({url,body,headers:o.headers});let response={};
    if(url==='/api/admin/state')response={email:'example@example.invalid',csrf:'csrf-value',role,sections,store:{ok:true},google:{connected:false},settings:{visibility:true},pages:[],redirects:{},n404:0};
    else if(url==='/api/admin/messages')response={rows:structuredClone(data),unread:data.filter(m=>!m.read).length};
    else if(url==='/api/admin/bot')response={ai:true,engine:'own'};
    else if(url==='/api/admin/bot/operations')response={available:true,last:{checked_at:now,support:{drafts_prepared:1}}};
    else if(url.startsWith('/api/admin/messages/')&&url.endsWith('/reply')){const m=data.find(m=>m.id===url.split('/')[4]);if(m&&body){if('draft'in body)m.draft=body.draft;if(body.sent){m.replied=now;m.read=true}}response={ok:true}}
    else if(url==='/api/admin/health')response={report:null,history:[]};
    else if(url==='/api/admin/errors')response={rows:[],days:[]};
    else if(url==='/api/admin/manage/config')response={config:{tools:{},announcement:{},ads:{}},tools:{},storage:true};
    return {ok:true,status:200,json:async()=>response};
  };
  for(const name of ['admin.js','admin-manage.js','admin-bot.js'])vm.runInContext(fs.readFileSync(path.join(root,'templates',name),'utf8'),dom.getInternalVMContext(),{filename:name});
  await pause();return {dom,w,calls,errors,data};
}
const counts=d=>Object.fromEntries([...d.querySelectorAll('[aria-label="Inbox status counts"] .stat')].map(e=>[e.querySelector('.k').textContent,e.querySelector('.v').textContent]));
const button=(d,t)=>[...d.querySelectorAll('#main button')].find(b=>b.textContent===t);
const filter=(w,kind,value)=>{const el=w.document.querySelector(`[aria-label="${kind}"]`);el.value=value;el.dispatchEvent(new w.Event('change',{bubbles:true}));};
const showing=d=>[...d.querySelectorAll('#main [role="status"]')].find(x=>x.textContent.startsWith('Showing'))?.textContent;

test('smart support inbox uses honest counts, separate page answers and confirmed sends, and owner run status',async()=>{
  const {dom,w,calls,errors}=await page();try{const d=w.document;
    assert.equal(d.querySelector('#main h1').textContent,'Messages');assert.ok(d.querySelector('#main').textContent.includes('Smart Support Inbox'));
    assert.deepEqual(counts(d),{'All messages':'5','Pending':'3','Unread':'2','Drafts to review':'2','Wavi page answers':'1','Confirmed sent':'1','Follow-up':'1'});
    assert.ok(d.querySelector('#main').textContent.includes('1 draft(s) prepared during that check'));
    assert.ok(d.querySelector('a[href="#mini-ai"]').textContent.includes('Wavi'));
    filter(w,'Inbox status','followup');assert.equal(showing(d),'Showing 1 of 5 message(s)');
    filter(w,'Inbox topic','General question');assert.equal(showing(d),'Showing 0 of 5 message(s)');
    filter(w,'Inbox status','all');assert.equal(showing(d),'Showing 2 of 5 message(s)');
    const search=d.querySelector('[aria-label="Search inbox"]');search.value='answered';search.dispatchEvent(new w.Event('input',{bubbles:true}));assert.equal(showing(d),'Showing 1 of 5 message(s)');
    assert.ok(!calls.some(c=>c.body));assert.deepEqual(errors,[]);
    assert.equal(d.querySelector('script[src="unsafe"]'),null);
    const recorded=[...d.querySelectorAll('textarea[aria-label="Reply"]')].find(e=>e.value==='Sent by human');assert.equal(recorded.readOnly,true);
    assert.equal([...d.querySelectorAll('#main a')].some(a=>a.href.includes('bcc=')),false);
    assert.ok(d.querySelector('#main').textContent.includes('No reply address. Copy the text'));
  }finally{dom.window.close();}
});

test('manual draft save updates the review count but never confirms a send',async()=>{
  const {dom,w,calls,errors,data}=await page('support');try{const d=w.document;
    assert.ok(!calls.some(c=>c.url==='/api/admin/bot'||c.url==='/api/admin/bot/operations'));
    const write=button(d,'Write reply');write.click();await pause();
    const ta=[...d.querySelectorAll('textarea[aria-label="Reply"]')].find(x=>x.value==='');
    ta.value='Checked manually, review before sending';ta.dispatchEvent(new w.Event('input',{bubbles:true}));
    const area=ta.parentNode;const save=[...area.querySelectorAll('button')].find(b=>b.textContent==='Save draft');save.click();await pause();
    const call=calls.find(c=>c.url==='/api/admin/messages/new/reply');assert.deepEqual(call.body,{draft:'Checked manually, review before sending'});assert.equal(call.headers['X-CSRF-Token'],'csrf-value');
    assert.equal(data[0].replied,undefined);assert.equal(counts(d)['Drafts to review'],'3');assert.equal(counts(d)['Confirmed sent'],'1');
    filter(w,'Inbox status','draft');assert.equal(showing(d),'Showing 3 of 5 message(s)');assert.deepEqual(errors,[]);
  }finally{dom.window.close();}
});

test('editor navigation cannot reveal or fetch inbox data',async()=>{
  const {dom,w,calls,errors}=await page('editor');try{
    assert.equal(w.document.querySelector('a[data-s="messages"]').hidden,true);
    assert.ok(!calls.some(c=>c.url==='/api/admin/messages'||c.url==='/api/admin/bot/operations'));
    assert.ok(!w.document.querySelector('#main').textContent.includes('Question about image tool'));assert.deepEqual(errors,[]);
  }finally{dom.window.close();}
});

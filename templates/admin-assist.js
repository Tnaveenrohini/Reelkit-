'use strict';
{
/* Mini Wavi Assistant: one admin page for bug watch, tools analyser, content writer and trending tools.
   Read-only for the public site. Drafts are copied by the admin; nothing is saved, published or posted here.
   Feed titles come from other websites and are inserted as text only. */
const lvl=score=>score>=80?'ok':score>=55?'warn':'bad';
const copyBtn=area=>h('button',{type:'button',class:'btn ghost sm',onclick:async()=>{try{await navigator.clipboard.writeText(area.value);toast('Copied.')}catch{area.focus();area.select();toast('Select the text and copy it.',true)}}},'Copy');
const ext=(url,label)=>/^https?:\/\//i.test(url||'')?h('a',{href:url,target:'_blank',rel:'noopener noreferrer nofollow',class:'small'},label):null;

function watchCard(w){
  const box=card(h('h2',{},'Bug watch'));
  if(!w||!w.available){box.append(h('p',{class:'note warn'},'Error log unavailable: database not connected.'));return box}
  const src=Object.entries(w.by_source||{}).map(([k,v])=>tag(k+': '+v));
  box.append(h('div',{class:'grid g2'},stat('Open bugs (24 h)',fmt(w.open_24h),null,w.open_24h?'bad':'ok'),stat('Open bugs (7 days)',fmt(w.open_7d),null,w.open_7d?'warn':'ok')),
    src.length?h('div',{class:'row',style:'flex-wrap:wrap;gap:6px'},src):null,
    h('p',{class:'muted small'},'Daily automatic check: '+(w.ops_last?'last run '+ago(w.ops_last):'no run recorded yet')+'. Wavi diagnoses errors and prepares fixes as review-only proposals. A live change still needs your merge.'),
    w.ops_priority?h('p',{class:'small'},w.ops_priority):null,
    h('div',{class:'row',style:'flex-wrap:wrap;gap:8px'},h('a',{class:'btn ghost sm',href:'#mini-ai'},'Open Repair Lab & Operations'),h('a',{class:'btn ghost sm',href:'#errors'},'Open Error log')));
  return box;
}

function analyserCard(){
  const list=h('div',{'aria-live':'polite'}),run=h('button',{type:'button',class:'btn'},'Analyse all tools');
  const paint=d=>{
    if(!d.available)list.replaceChildren(h('p',{class:'note warn'},'Database not connected, so only built-in guide data was checked.'));else list.replaceChildren();
    list.append(h('p',{class:'muted small'},d.rows.length+' tools checked · '+d.attention+' need attention · SEO audit '+(d.seo_checked?when(d.seo_checked):'not run yet')),h('p',{class:'muted small'},d.note));
    const row=r=>card(h('div',{class:'row',style:'justify-content:space-between;gap:8px;flex-wrap:wrap'},h('b',{},r.name),tag(r.score+'/100',lvl(r.score))),
      h('p',{class:'muted small mono',style:'margin:4px 0'},r.path+(r.enabled?'':' · off')),
      h('div',{class:'row',style:'flex-wrap:wrap;gap:6px'},tag('Errors '+r.errors,r.errors?'bad':''),tag('SEO '+(r.seo_errors==null?'–':r.seo_errors+'E/'+r.seo_warnings+'W')),tag('Steps '+r.steps),tag('FAQ '+r.faqs),tag('Guides '+r.guides),
        r.requests_7d!=null?tag('Requests 7d '+fmt(r.requests_7d)+(r.failures_7d?' · failed '+fmt(r.failures_7d):'')):null),
      h('ul',{class:'small',style:'margin:8px 0 0;padding-left:18px'},r.notes.map(n=>h('li',{},n))));
    const weak=d.rows.filter(r=>r.score<80),ok=d.rows.filter(r=>r.score>=80);
    list.append(...(weak.length?weak.map(row):[h('div',{class:'empty card'},'No tool needs attention in the recorded data.')]));
    if(ok.length)list.append(h('details',{},h('summary',{},'Healthy tools ('+ok.length+')'),...ok.map(row)));
  };
  run.onclick=async()=>{busy(run,true,'Analysing…');try{paint(await api('/api/admin/assist/tools'))}catch(e){list.replaceChildren(errBox(e))}finally{busy(run,false)}};
  return card(h('h2',{},'Tools analyser'),h('p',{class:'muted'},'Checks every tool for open errors, SEO audit issues, missing steps, FAQ and guides, and download failures. Weakest tools first.'),run,list);
}

function writerCard(st){
  const tool=h('select',{'aria-label':'Tool to write about'},h('option',{value:''},'Choose a tool'),...st.tools.map(t=>h('option',{value:t.id},t.label)));
  const kind=h('select',{'aria-label':'What to write'},...st.kinds.map(k=>h('option',{value:k.id},k.label)));
  const lang=h('select',{'aria-label':'Language'},...st.langs.map(l=>h('option',{value:l.id},l.label)));
  const out=h('div',{'aria-live':'polite'});let variant=0;
  const go=async(btn,next)=>{
    if(!tool.value){toast('Choose a tool first.',true);return}
    if(next)variant++;else variant=0;
    busy(btn,true,'Writing…');
    try{
      const r=await api('/api/admin/assist/write',{tool:tool.value,kind:kind.value,lang:lang.value,variant});
      if(!r.ok){out.replaceChildren(h('p',{class:'note warn'},r.answer));return}
      const area=h('textarea',{rows:10,'aria-label':'Draft text',value:r.draft.body});
      out.replaceChildren(h('h3',{},r.draft.title),h('p',{class:'muted small'},r.answer),area,h('div',{class:'row',style:'gap:8px;flex-wrap:wrap;margin-top:6px'},copyBtn(area)));
    }catch(e){out.replaceChildren(errBox(e))}finally{busy(btn,false)}
  };
  const write=h('button',{type:'button',class:'btn'},'Write draft'),again=h('button',{type:'button',class:'btn ghost'},'Another version');
  write.onclick=()=>go(write,false);again.onclick=()=>go(again,true);
  return card(h('h2',{},'Editor & content writer'),h('p',{class:'muted'},'Captions, WhatsApp messages, Shorts descriptions, FAQ and guide drafts from each tool’s verified steps. Drafts only: you edit, copy and post them yourself. For SEO titles and guide outlines, use Wavi Admin & Editor AI.'),
    h('div',{class:'grid g2'},mf('Tool',tool),mf('Write',kind)),mf('Language',lang),h('div',{class:'row',style:'gap:8px;flex-wrap:wrap'},write,again),out);
}

function trendsCard(){
  const list=h('div',{'aria-live':'polite'}),run=h('button',{type:'button',class:'btn'},'Find trending tools now');
  const paint=d=>{
    if(!d){list.replaceChildren(h('p',{class:'muted'},'No trend check yet. Tap the button, or wait for the daily automatic check.'));return}
    list.replaceChildren(h('p',{class:'muted small'},'Checked '+ago(d.checked)+'. '+d.note),
      h('div',{class:'row',style:'flex-wrap:wrap;gap:6px'},d.sources.map(s=>tag(s.source+': '+(s.ok?s.detail:'not reachable ('+s.detail+')'),s.ok?'ok':'warn'))));
    if(!d.items.length){list.append(h('div',{class:'empty card'},'No tool-related trends found in the sources that answered.'));return}
    d.items.forEach(it=>list.append(card(h('div',{class:'row',style:'justify-content:space-between;gap:8px;flex-wrap:wrap'},h('b',{style:'overflow-wrap:anywhere'},it.title),tag(it.source)),
      h('div',{class:'row',style:'flex-wrap:wrap;gap:6px;margin:6px 0'},it.categories.map(c=>tag(c,'ok'))),
      h('p',{class:'small',style:'margin:4px 0'},it.idea),
      it.existing.length?h('p',{class:'small',style:'margin:4px 0'},'Your tool: ',...it.existing.map(t=>h('a',{href:t.path,target:'_blank',rel:'noopener',class:'mono'},t.path+' '))):null,
      ext(it.link,'Open source page'))));
  };
  run.onclick=async()=>{busy(run,true,'Searching…');try{paint(await api('/api/admin/assist/trends',{}))}catch(e){list.replaceChildren(errBox(e))}finally{busy(run,false)}};
  api('/api/admin/assist/trends').then(r=>paint(r.last)).catch(e=>list.replaceChildren(errBox(e)));
  return card(h('h2',{},'Trending tools finder'),h('p',{class:'muted'},'Looks at Google Trends India, Product Hunt, Hacker News and Reddit for tool trends that fit WaveRise. It only reports; it never posts anything.'),run,list);
}

SECTIONS.assist=async()=>{
  const st=await api('/api/admin/assist');
  const out=sec('Mini Wavi Assistant','Your admin helper: watches for bugs, checks every tool, writes content drafts and finds trending tools. Only admins see this page. Live changes always wait for your yes.');
  out.append(h('div',{class:'row',style:'gap:6px;flex-wrap:wrap'},tag(st.role==='owner'?'Owner':'Editor','ok'),h('span',{class:'muted small'},st.version)));
  if(st.can.watch)out.append(watchCard(st.watch));
  if(st.can.analyser)out.append(analyserCard());
  if(st.can.writer)out.append(writerCard(st));
  if(st.can.trends)out.append(trendsCard());
  return out;
};
if(location.hash.slice(1)==='assist'){if(S)render();else setTimeout(()=>{if(S)render()},800)}
}

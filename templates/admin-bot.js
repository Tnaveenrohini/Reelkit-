'use strict';
{
/* WaveRise Assistant: owner chat, error notebook and contact-reply drafts. Uses admin.js helpers. */
const mdBox=t=>{const box=h('div',{class:'botmd'});let ul=null;
  const inline=s=>{const out=[];String(s).split(/(\*\*[^*]+\*\*|`[^`]+`)/g).forEach(p=>{if(/^\*\*[^*]+\*\*$/.test(p))out.push(h('b',{},p.slice(2,-2)));else if(/^`[^`]+`$/.test(p))out.push(h('code',{},p.slice(1,-1)));else if(p)out.push(p)});return out};
  for(const raw of String(t||'').split('\n')){const line=raw.trim();if(!line){ul=null;continue}
    const li=line.match(/^(?:[-*•]|\d+[.)])\s+(.*)$/);
    if(li){if(!ul){ul=h(/^\d/.test(line)?'ol':'ul',{});box.append(ul)}ul.append(h('li',{},...inline(li[1])))}
    else{ul=null;box.append(h(/^#+\s/.test(line)?'h3':'p',{},...inline(line.replace(/^#+\s*/,''))))}}
  return box};
const BOT_KEY='wr_ownerbot';
const botHist=()=>{try{const a=JSON.parse(sessionStorage.getItem(BOT_KEY)||'[]');return Array.isArray(a)?a:[]}catch{return[]}};
const botSave=a=>{try{sessionStorage.setItem(BOT_KEY,JSON.stringify(a.slice(-20)))}catch{}};
const srcName={server:'Server bug',browser:'Page (browser) bug',visitor:'Visitor problem',ai:'Assistant',check:'Daily check'};
const srcLvl={server:'bad',browser:'bad',visitor:'warn',ai:'warn',check:'bad'};
const ago=t=>{const s=Math.max(0,Date.now()/1000-t);return s<90?'just now':s<3600?Math.round(s/60)+' min ago':s<86400?Math.round(s/3600)+' h ago':Math.round(s/86400)+' days ago'};
const setupNote=()=>card(h('h2',{},'Switch on the assistant (free)'),
  h('ol',{},h('li',{},'Open ',h('a',{href:'https://aistudio.google.com/apikey',target:'_blank',rel:'noopener'},'aistudio.google.com/apikey'),' and sign in with your Google account.'),
    h('li',{},'Tap ',h('b',{},'Create API key'),' and copy it. Keep it private: don’t paste it in any chat.'),
    h('li',{},'In Vercel → your project → ',h('b',{},'Settings → Environment Variables'),', add ',h('code',{},'GEMINI_API_KEY'),' with that key (all environments).'),
    h('li',{},'Deployments → newest → ⋯ → ',h('b',{},'Redeploy'),'. The visitor chat, this page and reply drafts then work.')),
  h('p',{class:'muted small'},'The error log below works without the key.'));

const developerCard=()=>{
  const endpoint='/api/admin/bot/developer';
  const github='https://github.com/Tnaveenrohini/Reelkit-/actions';
  const link=(url,text,cls='')=>h('a',{class:cls,href:url,target:'_blank',rel:'noopener noreferrer'},text);
  const boxes=[['auto','Auto-detect'],['creator-tools','Creator tools'],['reel-preview','Reel Safe Zone'],
    ['guide-content','Guides'],['notice-style','Notice styles'],['telugu-chat','Telugu chat'],['batch-tools','Batch links']];
  const field=h('textarea',{id:'wavi-dev-task',rows:3,minlength:12,maxlength:1200,required:true,
    placeholder:'Example: Reel Safe Zone lo Reset button phone lo easy ga kanipinchela cheyyi.'});
  const area=h('select',{id:'wavi-dev-area'},...boxes.map(([v,t])=>h('option',{value:v},t)));
  const btn=h('button',{class:'btn',type:'submit',disabled:true},'Ask Wavi to code');
  const check=h('button',{class:'btn ghost',type:'button'},'Check status');
  const status=h('div',{class:'note',role:'status','aria-live':'polite'});
  const error=h('p',{class:'note bad',role:'alert',hidden:true});
  const live=h('div',{class:'wavi-live',hidden:true});
  const phases=[['prepare','Prepare the coding model'],['code','Write the code draft'],['test','Run automated tests'],['draft','Package the draft']];
  const progressTxt={waiting:'Waiting',running:'In progress',passed:'Done',failed:'Failed',
    skipped:'Skipped',stopped:'Stopped',unavailable:'Not reported'};
  const progressCss={waiting:'',running:'warn',passed:'ok',failed:'bad',skipped:'',stopped:'warn',unavailable:''};
  const stepList=h('ol',{class:'wavi-steps','aria-label':'Live coding stages'});
  const stamp=h('p',{class:'muted small'});
  live.append(h('h3',{},'Live coding progress'),stepList,stamp);
  const form=h('form',{class:'stack',style:'display:grid;gap:8px;margin-bottom:8px','aria-describedby':'wavi-dev-privacy'},h('label',{for:'wavi-dev-task'},'What should Wavi build or fix?'),field,
    h('label',{for:'wavi-dev-area'},'Area'),area,h('div',{class:'row',style:'gap:8px;flex-wrap:wrap'},btn,check));
  let connected=false,active=false,sending=false,refreshing=false,timer,announcement="";
  const panel=card(h('h2',{},'Wavi Developer'),
    h('p',{},'Tell Wavi what to change. It starts a coding job, runs tests and returns a draft for review. Nothing is published automatically.'),
    h('p',{id:'wavi-dev-privacy',class:'muted small'},'Only the coding request goes to a public GitHub workflow. Do not include passwords, phone numbers, private links or customer data.'),
    form,error,status,live,link(github+'/workflows/wavi-developer.yml','All coding runs on GitHub'));
  const names={queued:'Queued on GitHub',running:'Wavi is writing or testing the code',
    passed:'Tests passed. Open GitHub and download wavi-code-proposal for review.',
    failed:'The run did not pass. Check the stage below before using any draft.',
    stopped:'GitHub stopped or skipped this run. No draft was published.',
    unknown:'GitHub did not confirm whether a run was created. Check GitHub before retrying.',
    'status-unavailable':'GitHub status is temporarily unavailable. Check the run before retrying.'};
  function display(job) {
    const now=Math.floor(Date.now()/1000);
    active=!!job&&(['queued','running'].includes(job.state)||
      (['unknown','status-unavailable'].includes(job.state)&&now-Number(job.at||now)<1200));
    btn.disabled=!connected||active||sending;
    live.hidden=!connected||!job;
    if(!connected)status.replaceChildren(h('p',{},'One-time GitHub setup needed before Wavi can run jobs here.'),
      link('https://github.com/Tnaveenrohini/Reelkit-/blob/main/ASSISTANT-SETUP.md#start-a-coding-job-from-waverise-admin','See secure setup steps'));
    else if(!job){status.textContent='Ready. Give Wavi one bug or feature.';announcement=''}
    else{
      const safe=typeof job.url==='string'&&(job.url===github+'/workflows/wavi-developer.yml'||
        /^https:\/\/github\.com\/Tnaveenrohini\/Reelkit-\/actions\/runs\/\d+$/.test(job.url));
      const current=phases.find(([id])=>job.progress?.[id]==='running')?.[1]||'';
      const message=job.state==='running'&&current?current+'…':names[job.state]||'Check the latest run on GitHub.';
      const next=[job.id,job.state,current,job.url].join('|');
      if(next!==announcement){
        status.replaceChildren(h('p',{},message),safe?link(job.url,job.state==='passed'?'Open run and download the draft':'Open coding run'):null);
        announcement=next;
      }
      stepList.replaceChildren(...phases.map(([id,name],i)=>{
        const reported=job.progress?.[id];
        const state=Object.hasOwn(progressTxt,reported)?reported:job.state==='queued'?'waiting':'unavailable';
        return h('li',{class:'wavi-step',...(state==='running'?{'aria-current':'step'}:{})},
          h('span',{class:'wavi-step-name'},h('span',{class:'wavi-step-number','aria-hidden':'true'},i+1),name),
          tag(progressTxt[state],progressCss[state]));
      }));
      stamp.textContent=(job.checked_at?'Last checked '+when(job.checked_at)+'. ':'')+
        (active?'Refreshes automatically every 12 seconds while this panel is open.':
          'Status comes from GitHub. Drafts are not published automatically.');
    }
  }
  async function refresh(){
    if(refreshing||sending)return;
    refreshing=true;clearTimeout(timer);
    try{const r=await api(endpoint);connected=r.connected===true;display(r.job)}
    catch(e){error.textContent=e.message;error.hidden=false}
    finally{
      refreshing=false;
      if(panel.isConnected&&active)timer=setTimeout(refresh,12000);
    }
  }
  check.addEventListener('click',()=>{error.hidden=true;refresh()});
  form.addEventListener('submit',async e=>{
    e.preventDefault();if(!connected||active||sending)return;
    sending=true;btn.disabled=true;error.hidden=true;
    try{const r=await api(endpoint,{task:field.value.trim(),area:area.value});display(r.job);if(r.job.id)field.value=''}
    catch(e){error.textContent=e.message;error.hidden=false}
    finally{sending=false;btn.disabled=!connected||active;if(panel.isConnected&&active)timer=setTimeout(refresh,12000)}
  });
  status.textContent='Checking the GitHub connection…';
  refresh();
  return panel;
};

SECTIONS.bot=async()=>{
  const st=await api('/api/admin/bot');
  const out=sec('Wavi','Your WaveRise assistant while you are away. It reads the error log, messages, downloads and the daily site check, and tells you what matters. Ask in Telugu (English letters are fine) or English.');
  if(st.engine==='own')out.append(h('p',{class:'note'},'Running on WaveRise’s own assistant: no key, no cost, no limits. It answers from your site’s real data.'));
  const daily=h('div',{});
  const paintDaily=d=>daily.replaceChildren(card(h('div',{class:'row',style:'justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px'},
      h('h2',{style:'margin:0'},'Today’s report'),h('span',{class:'muted small'},d?('Written '+when(d.t)):'Not written yet')),
    d?mdBox(d.text):h('p',{class:'muted'},'A report is written every morning after the daily site check. You can also write one now.'),
    st.ai?mb(d?'Write a fresh report':'Write the report now',async()=>{const r=await api('/api/admin/bot/daily',{});paintDaily(r.daily)},'ghost'):null));
  paintDaily(st.daily);out.append(daily);
  out.append(developerCard());
  if(st.open_problems)out.append(h('p',{class:'note bad'},`${st.open_problems} problem(s) noted in the last 24 hours. `,h('a',{href:'#errors'},'Open the error log')));
  let hist=botHist();
  const log=h('div',{class:'botlog'});
  const bubble=(t,me)=>{const b=h('div',{class:'botmsg'+(me?' me':'')},me?h('p',{},t):mdBox(t));log.append(b);b.scrollIntoView({block:'nearest'});return b};
  const paint=()=>{log.replaceChildren();if(!hist.length)log.append(h('p',{class:'muted small'},'Try: “ఈరోజు site ela undi?” or “What should I fix first?”'));hist.forEach(x=>bubble(x.t,x.me))};
  const inp=h('textarea',{rows:2,placeholder:'Ask Wavi…','aria-label':'Ask Wavi',maxlength:2000});
  const send=async q=>{q=String(q||'').trim();if(!q)return;inp.value='';if(!hist.length)log.replaceChildren();bubble(q,true);
    const w=h('div',{class:'botmsg'},h('span',{class:'spin'}),' Thinking…');log.append(w);
    try{const r=await api('/api/admin/bot',{q,hist});w.remove();hist.push({me:1,t:q},{t:r.answer});botSave(hist);bubble(r.answer)}
    catch(e){w.remove();bubble('⚠️ '+e.message)}};
  inp.onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey){e.preventDefault();send(inp.value)}};
  const quick=['ఈరోజు site ela undi?','What broke today?','Any messages waiting?','What should I fix first?'];
  out.append(card(h('div',{class:'row',style:'justify-content:space-between;align-items:center'},h('h2',{style:'margin:0'},'Chat'),
      h('button',{type:'button',class:'btn ghost sm',onclick:()=>{hist=[];botSave(hist);paint()}},'New chat')),
    log,h('div',{class:'row',style:'flex-wrap:wrap;gap:6px;margin:8px 0'},...quick.map(q=>h('button',{type:'button',class:'btn ghost sm',disabled:!st.ai,onclick:()=>send(q)},q))),
    h('div',{class:'botin'},inp,h('button',{type:'button',class:'btn',disabled:!st.ai,onclick:()=>send(inp.value)},'Send'))));
  paint();return out};


/* Local Admin/Editor copilot: no browser-stored chat, no automatic publishing.
   The server supplies allowed actions from the authenticated effective role. */
SECTIONS['mini-ai']=async()=>{
  const endpoint='/api/admin/mini-ai', st=await api(endpoint);
  const out=sec('Wavi Admin & Editor AI','Local role-aware assistant for site reports, priorities and reviewed content drafts. No external AI or automatic publishing.');
  const selector=h('select',{'aria-label':'Choose draft tool'},h('option',{value:''},'Choose a tool for drafts'),
    ...st.tools.map(t=>h('option',{value:t.id},t.label)));
  const result=h('div',{class:'card','aria-live':'polite'},h('h2',{},'Ready'),h('p',{class:'muted'},'Choose a quick action or ask a question.'));
  const input=h('textarea',{rows:2,maxlength:500,'aria-label':'Ask Admin AI',placeholder:'Example: Which work should I fix first?'});
  const sendBtn=h('button',{type:'button',class:'btn'},'Ask AI');
  const sectionLabels={overview:'Overview',health:'SEO Health',guides:'Guide editor',meta:'Meta Tags Manager',errors:'Smart Issue Center',messages:'Smart Support Inbox',downloadstats:'Download statistics','mini-ai':'Wavi operations','live-health':'Live Health Monitor','growth-dashboard':'SEO Growth Dashboard'};
  const actionButtons=[];
  let waiting=false;
  function show(r){
    result.replaceChildren(h('h2',{},r.draft?'Draft for review':'AI result'),mdBox(r.answer));
    if(r.draft){
      const lines=[r.draft.title,r.draft.description,r.draft.path,r.draft.body].filter(Boolean);
      const draft=h('textarea',{rows:9,readonly:true,'aria-label':'Draft text',value:lines.join('\n\n')});
      result.append(h('p',{class:'muted small'},'Draft only. Review and copy into the existing editor. Nothing has been saved or published.'),draft,
        h('button',{type:'button',class:'btn ghost',onclick:async()=>{try{await navigator.clipboard.writeText(draft.value);toast('Draft copied.')}catch{draft.focus();draft.select();toast('Copy the selected draft.',true)}}},'Copy draft'));
    }
    if(sectionLabels[r.next_section]&&(S.sections.includes('*')||S.sections.includes(r.next_section))){
      result.append(h('p',{style:'margin-top:12px'},h('a',{class:'btn ghost',href:'#'+r.next_section},'Open '+sectionLabels[r.next_section])));
    }
  }
  async function run(task=''){
    if(waiting)return;
    const q=task?'':input.value.trim();
    if(!task&&!q)return;
    waiting=true;sendBtn.disabled=true;actionButtons.forEach(b=>b.disabled=true);result.setAttribute('aria-busy','true');
    result.replaceChildren(h('p',{class:'muted'},h('span',{class:'spin'}),' Preparing a local response…'));
    try{const r=await api(endpoint,{q,task,tool:selector.value});show(r);if(!task)input.value=''}
    catch(e){result.replaceChildren(errBox(e))}
    finally{waiting=false;sendBtn.disabled=false;actionButtons.forEach(b=>b.disabled=false);result.removeAttribute('aria-busy')}
  }
  sendBtn.onclick=()=>run();
  input.onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey){e.preventDefault();run()}};
  st.actions.forEach(a=>actionButtons.push(h('button',{type:'button',class:'btn ghost sm',onclick:()=>run(a.id)},a.label)));
  out.append(card(h('div',{class:'row',style:'justify-content:space-between;flex-wrap:wrap;gap:8px'},
      h('div',{},tag(st.role==='owner'?'Owner + Editor mode':'Editor mode','ok'),' ',tag('Local model','ok')),
      h('span',{class:'muted small'},st.version+' · '+st.samples+' training examples')),
    h('h2',{style:'margin-top:16px'},'Quick actions'),h('div',{class:'row',style:'flex-wrap:wrap;gap:8px'},actionButtons),
    h('div',{style:'margin-top:16px'},h('label',{class:'small muted'},'Content draft tool'),selector),
    h('div',{class:'botin',style:'margin-top:14px'},input,sendBtn)),result);

  if(st.role==='owner'){
    const opsEndpoint='/api/admin/bot/operations';
    const opsStatus=h('div',{'aria-live':'polite'});
    const runOps=h('button',{type:'button',class:'btn'},'Run routine operations');
    const paintOps=r=>{
      if(!r){opsStatus.replaceChildren(h('p',{class:'muted'},'No completed operation run yet.'));return}
      const sp=r.support||{},rep=r.repair||{},dev=r.developer||{};
      opsStatus.replaceChildren(h('p',{class:'muted small'},'Last run: '+when(r.checked_at)),
        h('div',{class:'row',style:'flex-wrap:wrap;gap:8px'},tag((sp.drafts_prepared??0)+' reply drafts'),tag((rep.open_groups??0)+' open error groups'),tag('Developer: '+(dev.state||'unknown'))),
        h('h3',{},'Priority'),mdBox(r.priority||'Not available'),
        h('details',{},h('summary',{},'Recorded site report'),mdBox(r.report||'Not available')));
      if(Number.isInteger(dev.job_id))opsStatus.append(h('a',{href:'#bot',class:'btn ghost'},'Check Developer job'));
    };
    runOps.onclick=async()=>{
      busy(runOps,true,'Running…');
      try{paintOps(await api(opsEndpoint,{}))}
      catch(e){opsStatus.replaceChildren(errBox(e))}
      finally{busy(runOps,false)}
    };
    const opsCard=card(h('h2',{},'Wavi Operations AI'),h('p',{class:'muted'},'Automatic routine review after the daily site check: current reports, priority queue, local Contact reply drafts and one eligible Developer proposal per day. General questions can receive Wavi answers on the Contact page. Email and WhatsApp replies still need sending; no arbitrary code is published.'),
      runOps,opsStatus);
    out.append(opsCard);
    const continuity=h('div',{'aria-live':'polite'},h('p',{class:'muted'},'Reading maintenance heartbeat…'));
    const capability=card(h('h2',{},'Wavi continuity'),h('p',{class:'muted'},'WaveRise-owned maintenance continues independently of ChatGPT while its hosting and GitHub services are active.'),
      continuity,h('div',{class:'row',style:'flex-wrap:wrap;gap:8px'},
        h('a',{class:'btn ghost sm',href:'#live-health'},'Live Health Monitor'),
        h('a',{class:'btn ghost sm',href:'#messages'},'Smart Support Inbox'),
        h('a',{class:'btn ghost sm',href:'#growth-dashboard'},'SEO Growth Dashboard'),
        h('a',{class:'btn ghost sm',href:'https://github.com/Tnaveenrohini/Reelkit-/actions/workflows/waverise-checks.yml',target:'_blank',rel:'noopener'},'Public health workflow'),
        h('a',{class:'btn ghost sm',href:'https://github.com/Tnaveenrohini/Reelkit-/actions/workflows/wavi-safe-repair.yml',target:'_blank',rel:'noopener'},'Safe repair runs')));
    out.append(capability);
    continuity.replaceChildren(st.continuity?mdBox(st.continuity):h('p',{class:'muted'},'Continuity report not available on this version.'))

    try{const r=await api(opsEndpoint);paintOps(r.last)}catch(e){opsStatus.replaceChildren(errBox(e))}
  }
  if(st.role==='owner'){
    const repairEndpoint='/api/admin/bot/repair';
    const lab=h('div',{'aria-live':'polite'});
    const scan=h('button',{type:'button',class:'btn'},'Diagnose error logs');
    async function diagnose(){
      busy(scan,true,'Analysing…');
      try{
        const data=await api(repairEndpoint);
        if(!data.available){lab.replaceChildren(h('p',{class:'note warn'},'Error log unavailable. No repair attempted.'));return}
        lab.replaceChildren(h('p',{class:'muted small'},data.version+' · '+data.samples+' authored training examples · '+data.rows.length+' open groups analysed'),
          h('p',{class:'note'},data.safe_guard==='already-present'?'Reviewed creator guard already present. Wavi checks reviewed repair recipes separately.':'Guard status needs source verification.'),
          h('p',{},data.draftable+' in-scope review-only proposal candidate(s). Other items require verification or have no WaveRise source defect.'),
          ...Object.entries(data.categories).map(([name,count])=>tag(name+': '+count)));
        for(const row of data.rows){
          const actions=h('div',{class:'row'});
          if(row.draftable){
            const button=h('button',{type:'button',class:'btn ghost sm'},'Prepare tested repair draft');
            button.onclick=async()=>{
              if(!confirm('Send a sanitized repair brief to Wavi Developer? This creates a review-only patch, not a production change.'))return;
              busy(button,true);
              try{
                const r=await api(repairEndpoint,{error_id:row.id,confirm:true});
                actions.replaceChildren(h('p',{},r.job.id?'Wavi Developer job queued.':'Job status uncertain; check Developer panel before retrying.'),h('a',{href:'#bot',class:'btn ghost'},'View job status'));
              }catch(e){actions.append(errBox(e));busy(button,false)}
            };
            actions.append(button);
          }
          lab.append(card(h('div',{class:'row',style:'justify-content:space-between;flex-wrap:wrap'},h('b',{},row.category),tag('×'+row.count)),
            h('p',{class:'muted small'},row.state),h('p',{},row.instruction),actions));
        }
      }catch(e){lab.replaceChildren(errBox(e))}
      finally{busy(scan,false)}
    }
    scan.onclick=diagnose;
    out.append(card(h('h2',{},'Wavi Repair Lab'),h('p',{class:'muted'},'Local error diagnosis. Automatic publishing is limited to reviewed exact source repairs (creator startup and reply confirmation), after regression tests. New model-generated proposals remain review-only.'),
      scan,lab));
  }
  return out;
};

SECTIONS.errors=async()=>{
  const d=await api('/api/admin/errors');
  const out=sec('Smart Issue Center','Mini Wavi classifies groups, not individual visitors. Review external limitations without marking them repaired; a new occurrence reopens a reviewed issue.');
  if(!d.store){out.append(h('p',{class:'note bad'},'Connect the database to keep the issue log.'));return out}
  const bucket=r=>r.triage?.bucket||'unknown',status=r=>r.fixed?'fixed':r.reviewed?'reviewed':'open';
  const buckets=[['website','Website / API'],['visitor','Visitor input'],['external','External source'],['browser','Browser integration'],['unknown','Needs diagnosis']];
  const filt=['open','reviewed','fixed','all'].includes(cache.errFilt)?cache.errFilt:'open',kind=cache.errKind||'all';
  const rows=d.rows.filter(r=>(filt==='all'||status(r)===filt)&&(kind==='all'||bucket(r)===kind));
  const today=d.days[d.days.length-1]||{},sum=o=>Object.entries(o).filter(([k])=>k!=='day').reduce((n,[,v])=>n+v,0);
  out.append(h('div',{class:'grid g4'},stat('Open groups',fmt(d.rows.filter(r=>status(r)==='open').length)),stat('Reviewed',fmt(d.rows.filter(r=>status(r)==='reviewed').length)),
    stat('Marked fixed',fmt(d.rows.filter(r=>status(r)==='fixed').length)),stat('Reports today',fmt(sum(today)))));
  out.append(h('p',{class:'muted small'},'Last 14 days: '+fmt(d.days.reduce((n,x)=>n+sum(x),0))+' reports · category is Wavi’s diagnosis, not proof of a code defect.'));
  const sel=ms('Status',[['open','Open problems'],['reviewed','Reviewed, not fixed'],['fixed','Marked fixed'],['all','Everything']],filt);sel.onchange=()=>{cache.errFilt=sel.value;render()};
  const type=ms('Category',[['all','All categories'],...buckets],kind);type.onchange=()=>{cache.errKind=type.value;render()};
  const act=(action,ids,extra={})=>api('/api/admin/errors',{action,ids,...extra}).then(()=>render());
  out.append(h('div',{class:'row',style:'flex-wrap:wrap;gap:8px'},sel,type,mb('Refresh',()=>render(),'ghost')));
  const history=h('div',{class:'stack'}), load=mb('Load Wavi repair history',async()=>{
    const x=await api('/api/admin/bot/repair/history');
    const result=[h('p',{class:'muted small'},'Workflow results are not proof of a live deployment. Rollbacks require a reviewed revert; no automatic rollback is performed.')];
    if(!x.available)result.push(h('p',{class:'note'},'Live GitHub history unavailable. Previously verified repairs are still shown.'));
    else if(!x.runs.length)result.push(h('p',{class:'muted small'},'No recent workflow runs found.'));
    for(const r of x.runs||[])result.push(card(h('div',{class:'row',style:'flex-wrap:wrap'},h('b',{},r.date),tag(r.tests),tag(r.publication)),h('p',{class:'muted small'},r.deployment),h('a',{href:r.url,target:'_blank',rel:'noopener noreferrer',class:'btn ghost sm'},'View workflow run')));
    result.push(h('h3',{},'Previously verified deployments'));
    for(const r of x.verified||[])result.push(card(h('b',{},r.title),h('p',{},r.day+' · '+r.tests),h('p',{class:'muted small'},r.deployment),
      h('div',{class:'row',style:'flex-wrap:wrap'},h('a',{href:r.run_url,target:'_blank',rel:'noopener noreferrer',class:'btn ghost sm'},'Test run'),h('a',{href:r.commit_url,target:'_blank',rel:'noopener noreferrer',class:'btn ghost sm'},'Commit / review revert'))));
    history.replaceChildren(...result)
  },'ghost');
  if(S.role==='owner')out.append(card(h('h2',{},'Wavi Repair History'),h('p',{class:'muted'},'Actual test-gated workflow runs and verified releases.'),load,history));
  if(!rows.length)out.append(h('div',{class:'empty card'},filt==='open'?'No open issue groups. This does not mean every past report was repaired.':'No issues in this filter.'));
  rows.forEach(r=>{const exp=h('div',{}),label=buckets.find(([k])=>k===bucket(r))?.[1]||'Needs diagnosis';
    const actions=[mb('Explain',async()=>{const x=await api('/api/admin/errors/explain',{id:r.id});exp.replaceChildren(h('div',{class:'note'},mdBox(x.answer)))},'ghost sm')];
    if(S.role==='owner'&&status(r)==='open')actions.push(mb('Mark reviewed',()=>act('reviewed',[r.id],{expected_count:r.count}),'ghost sm'));
    if(status(r)==='fixed'||status(r)==='reviewed')actions.push(mb('Reopen',()=>act('reopen',[r.id]),'ghost sm'));
    if(status(r)!=='fixed')actions.push(mb('Mark fixed',async()=>{if(confirm('Only mark fixed after verifying the repair. Continue?'))await act('fixed',[r.id])},'sm'));
    out.append(card(h('div',{class:'row',style:'justify-content:space-between;gap:8px;flex-wrap:wrap;align-items:center'},
        h('div',{},tag(label,bucket(r)==='website'?'bad':'warn'),' ',tag(status(r)==='fixed'?'Fixed':status(r)==='reviewed'?'Reviewed':'Open',status(r)==='open'?'warn':'ok'),' ',h('b',{},'×'+fmt(r.count)),' ',h('span',{class:'muted small'},'last '+ago(r.last)+' · first '+when(r.first))),h('div',{class:'row',style:'gap:6px;flex-wrap:wrap'},...actions)),
      h('p',{style:'margin:10px 0 4px;overflow-wrap:anywhere'},h('b',{},r.msg)),
      h('p',{class:'muted small mono',style:'margin:0;overflow-wrap:anywhere'},r.where+(r.status?' · HTTP '+r.status:'')),
      r.triage?h('p',{class:'muted small'},r.triage.category+': '+r.triage.instruction):null,
      r.detail?h('details',{},h('summary',{class:'small'},'Details'),h('pre',{class:'mono small',style:'white-space:pre-wrap;overflow-wrap:anywhere;margin:6px 0 0'},r.detail)):null,exp))});
  out.append(h('details',{},h('summary',{class:'muted small'},'Maintenance (destructive)'),h('p',{class:'muted small'},'Clear is permanent. Prefer Reviewed or Fixed to retain history.'),mb('Clear the whole log',async()=>{if(confirm('Delete every noted problem? This can’t be undone.'))await act('clear',[])},'danger')));
  return out};

SECTIONS.messages=async()=>{
  const out=sec('Messages','Smart Support Inbox · review visitor feedback, Wavi answers and unsent drafts.');
  try{
    // Retain the existing owner/support access policy; editors never receive inbox rows.
    const [d,st,ops]=await Promise.all([api('/api/admin/messages'),
      S.role==='owner'?api('/api/admin/bot').catch(()=>({ai:false})):Promise.resolve({ai:false}),
      S.role==='owner'?api('/api/admin/bot/operations').catch(()=>null):Promise.resolve(null)]);
    const rows=Array.isArray(d.rows)?d.rows:[];
    const hasDraft=m=>!m.replied&&!!String(m.draft||'').trim();
    const pending=m=>!m.replied&&(!m.wavi_page_reply||hasDraft(m));
    const followUp=m=>pending(m)&&Number(m.t)>0&&Date.now()/1000-Number(m.t)>=86400;
    const filters=[['all','All messages',()=>true],['pending','Pending',pending],['unread','Unread',m=>!m.read],
      ['draft','Review unsent drafts',hasDraft],['page','Wavi page answers',m=>!!m.wavi_page_reply],
      ['replied','Confirmed sent',m=>!!m.replied],['followup','Follow-up (24h+)',followUp]];
    const scores=h('div',{class:'grid g4','aria-label':'Inbox status counts'});
    const statusFilter=h('select',{'aria-label':'Inbox status'},...filters.map(([id,label])=>h('option',{value:id},label)));
    const topicFilter=h('select',{'aria-label':'Inbox topic'},h('option',{value:'all'},'All topics'),...Array.from(new Set(rows.map(m=>String(m.topic||'Other')))).sort().map(t=>h('option',{value:t},t)));
    const search=h('input',{type:'text','aria-label':'Search inbox',placeholder:'Search name, message or topic…',autocomplete:'off'});
    const result=h('p',{class:'muted small',role:'status','aria-live':'polite'});
    const empty=h('div',{class:'empty card',hidden:true});
    const list=h('div',{}), cards=[];
    const refreshCounts=()=>{
      const badge=$('#msgCount'),unread=rows.filter(m=>!m.read).length;
      if(badge){badge.textContent=unread||'';badge.hidden=!unread}
      const stats=[['All messages',rows.length,'Total stored messages'],['Pending',rows.filter(pending).length,'No confirmed human reply or page answer'],['Unread',unread,'Not yet marked read'],['Drafts to review',rows.filter(hasDraft).length,'Saved, not sent'],['Wavi page answers',rows.filter(m=>!!m.wavi_page_reply).length,'Answer shown on Contact page'],['Confirmed sent',rows.filter(m=>!!m.replied).length,'Human confirmed external send'],['Follow-up',rows.filter(followUp).length,'Pending for 24 hours or longer']];
      scores.replaceChildren(...stats.map(([k,v,n])=>stat(k,fmt(v),n)));
    };
    const applyFilter=()=>{
      const predicate=filters.find(f=>f[0]===statusFilter.value)?.[2]||filters[0][2],q=search.value.trim().toLowerCase();
      let shown=0;
      cards.forEach(({m,node})=>{const show=predicate(m)&&(topicFilter.value==='all'||String(m.topic||'Other')===topicFilter.value)&&
        (!q||[m.name,m.topic,m.message,m.lang].some(v=>String(v||'').toLowerCase().includes(q)));node.hidden=!show;if(show)shown++});
      result.textContent=`Showing ${shown} of ${rows.length} message(s)`;
      empty.hidden=shown!==0;empty.textContent=rows.length?'No messages match this filter.':'No messages yet.';
    };
    statusFilter.onchange=applyFilter;topicFilter.onchange=applyFilter;search.oninput=applyFilter;
    const act=async(m,action,btn)=>{if(action==='delete'&&!confirm('Delete this message? This can’t be undone.'))return;
      if(hasLocalEdits()&&!confirm('Discard unsaved draft edits before refreshing the inbox?'))return;
      busy(btn,true);try{await api('/api/admin/messages/'+encodeURIComponent(m.id),{action});toast(action==='delete'?'Message deleted.':'Saved.');render()}catch(e){busy(btn,false);toast(e.message,true)}};
    const lvl=t=>/Bug/.test(t)?'bad':/DMCA/.test(t)?'warn':/Feature/.test(t)?'ok':'';
    const sendLinks=(m,txt)=>{const r=m.reply||'';if(!r)return [h('span',{class:'muted small'},'No reply address. Copy the text if you need it.')];
      if(/@/.test(r))return [h('a',{class:'btn sm',href:'mailto:'+r+'?subject='+encodeURIComponent('Re: your message to WaveRise')+'&body='+encodeURIComponent(txt())},'Open email draft')];
      let n=r.replace(/[^\d]/g,'');if(n.length===10)n='91'+n;
      return [h('a',{class:'btn sm',href:'https://wa.me/'+n+'?text='+encodeURIComponent(txt()),target:'_blank',rel:'noopener'},'Open WhatsApp draft')]};
    // A contact may contain legacy/unusual data. Do not let it set mail headers or add recipients.
    const safeAddress=m=>{const r=String(m.reply||'').trim();
      if(/^[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}$/i.test(r))return {...m,reply:encodeURIComponent(r).replace(/%40/g,'@')};
      if(/^\+?[\d\s()-]{7,20}$/.test(r)&&r.replace(/\D/g,'').length>=7&&r.replace(/\D/g,'').length<=15)return {...m,reply:r};
      return {...m,reply:''};};
    const last=ops?.last;
    out.append(h('h2',{},'Smart Support Inbox'),scores,
      card(h('h2',{},'Mini Wavi support'),h('p',{class:'muted small'},'Wavi’s automatic page answers are not email or WhatsApp sends. Routine drafts still need your review.'),
        S.role==='owner'?h('div',{class:'row',style:'gap:8px;align-items:center;flex-wrap:wrap'},
          h('span',{class:'muted small'},last?.checked_at?`Last routine check: ${when(last.checked_at)} · ${fmt(last.support?.drafts_prepared??0)} draft(s) prepared during that check`:'No routine check recorded here.'),
          h('a',{href:'#mini-ai',class:'btn ghost sm'},'Open Wavi routine operations')):
          h('p',{class:'muted small'},'Existing Wavi answers and drafts appear below. Only the owner can run routine operations.')),
      card(h('h2',{},'Find messages'),h('div',{class:'grid g4'},h('label',{},'Status',statusFilter),h('label',{},'Topic',topicFilter),h('label',{},'Search',search)),
        h('div',{class:'row',style:'gap:8px;flex-wrap:wrap;align-items:center'},result,mb('Refresh inbox',async()=>{if(hasLocalEdits()&&!confirm('Discard unsaved draft edits and refresh the inbox?'))return;render()},'ghost sm'))),list,empty);
    let editors=[];
    const hasLocalEdits=()=>editors.some(check=>check());
    for(const m of rows){const area=h('div',{}),statusTag=h('span',{});
      const refreshTag=()=>statusTag.replaceChildren(m.replied?tag('Confirmed sent','ok'):hasDraft(m)?tag('Draft awaiting review','warn'):m.wavi_page_reply?tag('Wavi answered on page','ok'):tag('Pending','warn'),followUp(m)?h('span',{},' ',tag('24h+ follow-up','bad')):null);
      refreshTag();
      let activeEditor,forgetEditor;
      const editor=text=>{const ta=h('textarea',{rows:6,maxlength:3000,style:'width:100%;margin-top:6px;font-family:inherit;font-size:14.5px','aria-label':'Reply',value:String(text||'')});
        activeEditor=ta;if(m.replied){ta.readOnly=true;area.replaceChildren(h('p',{class:'small'},h('b',{},'Recorded reply'),' · Confirmed sent '+when(m.replied)),ta);return}if(forgetEditor)editors=editors.filter(check=>check!==forgetEditor);
        forgetEditor=()=>ta.value!==String(m.draft||'');editors.push(forgetEditor);
        const saved=h('p',{class:'muted small',role:'status','aria-live':'polite'},m.draft?'Saved draft. Review before opening an external composer.':'Unsaved draft. Keep it here or save for later review.');
        const saveBtn=mb('Save draft',async()=>{const v=ta.value.trim();if(!v){toast('Write a draft before saving.',true);return}await api('/api/admin/messages/'+encodeURIComponent(m.id)+'/reply',{draft:ta.value});m.draft=ta.value;saved.textContent='Saved for review. Not sent.';refreshCounts();refreshTag();applyFilter();toast('Draft saved. Not sent.')},'ghost sm');
        const links=h('div',{class:'row',style:'gap:6px;flex-wrap:wrap;margin-top:6px'});
        const relink=()=>{links.replaceChildren(...(ta.value.trim()?sendLinks(safeAddress(m),()=>ta.value):[]),h('button',{type:'button',class:'btn ghost sm',onclick:async()=>{try{await navigator.clipboard.writeText(ta.value);toast('Copied.')}catch{toast('Select the text and copy it.',true)}}},'Copy'),
          ...(!m.replied?[mb('Confirm sent',async()=>{if(!confirm('Confirm that you already sent this reply outside WaveRise.'))return;await api('/api/admin/messages/'+encodeURIComponent(m.id)+'/reply',{draft:ta.value,sent:true});m.replied=true;toast('Marked sent.');render()},'ghost sm')]:[]));
          const confirmButton=[...links.querySelectorAll('button')].find(b=>b.textContent==='Confirm sent');if(confirmButton)confirmButton.disabled=!ta.value.trim();};
        ta.oninput=()=>{if(!m.replied)saved.textContent=forgetEditor()?'Unsaved edits · save the draft for review, or confirm only after sending.':'Draft already saved for review.';relink()};relink();
        area.replaceChildren(h('p',{class:'small',style:'margin:12px 0 0'},h('b',{},m.replied?'Recorded reply':'Reply draft'),' ',h('span',{class:'muted'},'(open the draft, send it yourself, then confirm sent)')),ta,saved,saveBtn,links)};
      if(m.draft)editor(m.draft);
      const openDraft=mb('Write reply',async()=>{if(activeEditor){activeEditor.focus();return}editor('');activeEditor.focus()},'ghost sm');
      const draftButton=st.ai&&st.engine==='own'&&!m.replied?mb(m.draft?'Replace draft with Wavi':'Ask Wavi for draft',async()=>{
        if((activeEditor?.value||m.draft)&&!confirm('Replace the current draft with a new Wavi draft?'))return;
        const r=await api('/api/admin/messages/'+encodeURIComponent(m.id)+'/draft',{});m.draft=r.draft;editor(r.draft);refreshCounts();refreshTag();applyFilter()},'sm'):null;
      const node=card(
        h('div',{class:'row',style:'justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap'},
          h('div',{},m.read?null:tag('Unread','ok'),' ',statusTag,' ',tag(m.topic||'Other',lvl(m.topic||'')),' ',h('span',{class:'muted small'},when(m.t)+(m.lang?' · '+String(m.lang).toUpperCase():''))),
          h('div',{class:'row',style:'gap:6px;flex-wrap:wrap'},!m.replied?openDraft:null,draftButton,
            h('button',{class:'btn ghost sm',onclick:e=>act(m,m.read?'unread':'read',e.target)},m.read?'Mark unread':'Mark read'),
            h('button',{class:'btn danger sm',onclick:e=>act(m,'delete',e.target)},'Delete'))),
        h('p',{style:'white-space:pre-wrap;overflow-wrap:anywhere;margin:12px 0'},m.message),
        h('p',{class:'muted small',style:'margin:0;overflow-wrap:anywhere'},h('b',{},m.name||'No name'),' · ',m.reply||'No reply address'),
        m.wavi_page_reply?h('div',{class:'note'},h('b',{},'Wavi automated page response (not an email or WhatsApp send)'),h('p',{style:'white-space:pre-wrap;overflow-wrap:anywhere'},m.wavi_page_reply)):null,
        m.wavi_draft_source&&!m.replied?h('p',{class:'muted small'},'Wavi prepared a reply draft; not sent.'):null,area);
      cards.push({m,node});list.append(node);
    }
    refreshCounts();applyFilter();
  }catch(e){out.append(errBox(e))}
  return out};

/* badge for new problems in the menu */
setTimeout(()=>{const b=$('#errCount');if(!b||!S||!(S.sections.includes('*')||S.sections.includes('errors')))return;
  api('/api/admin/errors').then(d=>{const n=d.rows.filter(r=>!r.fixed&&!r.reviewed&&Date.now()/1000-r.last<86400&&/server|browser|check/.test(r.source)).length;b.textContent=n||'';b.hidden=!n}).catch(()=>{})},1500);
if(['bot','mini-ai','errors','messages'].includes(location.hash.slice(1))&&S)render();else if(['bot','mini-ai','errors'].includes(location.hash.slice(1)))setTimeout(()=>{if(S)render()},800);

}

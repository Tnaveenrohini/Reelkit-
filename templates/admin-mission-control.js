'use strict';
/* Owner-only read dashboard; all job actions remain in their existing guarded pages. */
SECTIONS['mission-control']=async()=>{
  const fmtNum=n=>Number.isInteger(n)&&n>=0?fmt(n):'–';
  const ist=t=>Number.isInteger(t)&&t>0?new Date(t*1000).toLocaleString('en-IN',{timeZone:'Asia/Kolkata',dateStyle:'medium',timeStyle:'short'})+' IST':'Not recorded';
  const jump=(key,label)=>h('a',{class:'btn ghost sm',href:'#'+key},label);
  const gh=(workflow,label)=>h('a',{class:'btn ghost sm',href:'https://github.com/Tnaveenrohini/Reelkit-/actions/workflows/'+workflow,target:'_blank',rel:'noopener'},label+' ↗');
  const states={'completed':['All stages completed','ok'],'partial':['Partial result','warn'],'not-configured':['Not configured','warn'],'not-observed':['Awaiting first run','warn'],'storage-unavailable':['Storage unavailable','bad'],'stale':['Stale heartbeat','warn'],'incomplete':['Completion not recorded','warn']};
  const devLabels={'no-eligible-repair':'No eligible repair','developer-not-connected':'Developer not connected','daily-limit':'Daily limit reached','not-started-check-developer':'Check Developer before retry','queued':'Queued','in_progress':'In progress','completed':'Completed','success':'Succeeded','failed':'Failed','requested':'Requested','waiting':'Waiting','unknown':'Status unknown'};
  const body=h('div',{'aria-live':'polite'});
  const refresh=h('button',{type:'button',class:'btn'},'Refresh report');
  const header=h('div',{class:'overview-hero mission-hero'},h('div',{class:'hero-copy'},h('p',{class:'eyebrow'},'WAVERISE / AUTONOMOUS OPERATIONS'),h('h1',{},'Wavi Mission Control'),h('p',{class:'lead'},'Recorded tasks, scheduled maintenance, repair readiness and support activity in one owner-only dashboard.')),refresh);
  const out=h('section',{class:'sec overview'},header,body);
  const badge=(s,l)=>tag(s,l);
  const stage=(name,value)=>h('div',{class:'mission-stage'},h('span',{},name),badge(value?value[0].toUpperCase()+value.slice(1):'Not recorded',value==='passed'?'ok':value==='failed'?'bad':'warn'));
  async function load(){
    busy(refresh,true,'Refreshing…');
    body.setAttribute('aria-busy','true');
    try{
      const d=await api('/api/admin/mission-control'), c=d.continuity||{}, o=d.operations, p=d.health, b=states[c.state]||['Status unavailable','warn'];
      const metrics=h('div',{class:'grid g4'},stat('Last routine',o?o.stale?'Stale':'Completed':'Not recorded',o?ist(o.checked_at):'Run from Wavi Admin',o?(o.stale?'warn':'ok'):'warn'),stat('Open groups',fmtNum(o?.open_groups),'Last routine diagnosis'),stat('Reply drafts',fmtNum(o?.drafts_prepared),'Prepared, not sent'),stat('Public endpoints',p?fmtNum(p.available)+' / '+fmtNum(p.checked):'–',p?ist(p.checked_at)+(p.stale?' · stale':''):'No sample yet',p?(p.stale?'warn':p.available===p.checked?'ok':'warn'):''));
      const cron=card(h('div',{class:'row mission-spread'},h('h2',{},'Independent maintenance'),badge(...b)),h('p',{class:'muted'},'Configured daily: 8:30 AM IST (03:00 UTC). Scheduling depends on active hosting.'),h('p',{class:'small'},'Last started: '+ist(c.last?.started_at)),h('p',{class:'small'},'Last finished: '+ist(c.last?.finished_at)),h('div',{class:'mission-stages'},stage('SEO check',c.last?.stages?.seo),stage('Routine operations',c.last?.stages?.operations),stage('Growth review',c.last?.stages?.growth)),h('p',{class:'muted small'},'Stage completion is not proof all public checks passed. No heartbeat is recorded for GitHub schedules here.'),jump('mini-ai','Wavi operations'));
      const routines=card(h('h2',{},'Routine work results'),h('p',{class:'muted small'},o?'Recorded '+ist(o.checked_at):'No completed routine is available.'),h('div',{class:'mission-stages'},h('div',{class:'mission-stage'},'Support items needing review',h('b',{},fmtNum(o?.needs_review))),h('div',{class:'mission-stage'},'Eligible review-only repairs',h('b',{},fmtNum(o?.eligible))),h('div',{class:'mission-stage'},'Developer proposal',h('b',{},o?devLabels[o.developer_state]||'Status unknown':'Not recorded'))),h('div',{class:'row mission-links'},jump('messages','Support inbox'),jump('errors','Issue center'),jump('bot','Developer')));
      const workflows=card(h('h2',{},'Independent GitHub workflows'),h('p',{class:'muted'},'Configured hourly. Open the workflow run history for actual status; a configured time is not a completed run.'),h('div',{class:'mission-stage'},h('div',{},h('b',{},'Public health checks'),h('div',{class:'muted small'},'Every hour at :07 IST')),gh('waverise-checks.yml','Run history')),h('div',{class:'mission-stage'},h('div',{},h('b',{},'Reviewed safe repair'),h('div',{class:'muted small'},'Every hour at :13 IST')),gh('wavi-safe-repair.yml','Run history')),h('p',{class:'muted small'},'Only exact reviewed recipes may be automatically published when tests pass. Unknown issues stay for review.'));
      body.replaceChildren(...[h('p',{class:'muted small'},'Read at '+ist(d.observed_at)+' · Recorded observations, not continuous live staffing.'),d.storage===false?h('div',{class:'note warn'},'Some stored records are unavailable. Missing counts are not zero.'):null,metrics,h('div',{class:'grid g2'},cron,routines),workflows,card(h('h2',{},'Next actions'),h('div',{class:'row mission-links'},jump('live-health','Live Health Monitor'),jump('growth-dashboard','SEO Growth Dashboard'),jump('guides','Guide editor'),jump('mini-ai','Run routine operations')))].filter(Boolean));
    }catch(e){body.replaceChildren(errBox(e))}
    finally{busy(refresh,false);body.removeAttribute('aria-busy')}
  }
  refresh.onclick=load;
  await load();
  return out;
};
if(location.hash==='#mission-control'&&S)render();

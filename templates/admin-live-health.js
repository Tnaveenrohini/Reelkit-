'use strict';
/* Owner-only Live Health. Every check is a bounded, actual public HTTP
   observation. No polling loop, no synthetic uptime or automatic repair. */
SECTIONS['live-health'] = async () => {
  const endpoint='/api/admin/live-health';
  const out=sec('Live Health Monitor','Real checks of WaveRise’s public pages and API, measured tool failures, and Mini Wavi’s last diagnosis.');
  const body=h('div',{'aria-live':'polite'},h('p',{class:'muted'},h('span',{class:'spin'}),' Loading…'));
  const run=h('button',{class:'btn',type:'button'},'Run live check');
  const refresh=h('button',{class:'btn ghost',type:'button'},'Refresh report');
  out.append(h('div',{class:'row'},run,refresh,
    h('a',{class:'btn ghost',href:'#errors'},'Smart Issue Center'),
    h('a',{class:'btn ghost',href:'#mini-ai'},'Mini Wavi operations')),body);

  const emptyDate = 'No check yet';
  const count = v => Number.isInteger(v) && v>=0 ? fmt(v) : '–';
  const stamp = t => t ? new Date(t*1000).toLocaleString('en-IN',{timeZone:'Asia/Kolkata', dateStyle:'medium', timeStyle:'short'})+' IST' : emptyDate;
  const ms = v => typeof v==='number' && Number.isFinite(v) && v>=0 ? fmt(v)+' ms' : '–';
  const ratio = (n,total) => total>0 ? (n*100/total).toFixed(1)+'%' : '–';
  function badge(row){
    if(!row)return tag('Not sampled');
    if(row.ok)return tag('Available','ok');
    return tag(row.reason === 'API health invalid' ? 'Invalid health flag' : row.status ? 'HTTP '+row.status : row.reason || 'No response','bad');
  }
  function draw(d) {
    const checks=Array.isArray(d.checks)?d.checks:[];
    const sampled=checks.filter(c=>c.latest).length;
    const passed=checks.filter(c=>c.latest?.ok).length;
    const apiRow=checks.find(c=>c.id==='api')?.latest;
    const metrics=d.tool_metrics||{}, reports=d.reports||{}, counts=reports.counts||{};
    const toolRows=Array.isArray(metrics.rows)?metrics.rows:[];
    const failed=toolRows.reduce((sum,r)=>sum+(Number.isInteger(r.failures)?r.failures:0),0);
    const measured=toolRows.reduce((sum,r)=>sum+(Number.isInteger(r.requests)?r.requests:0),0);
    const history=Array.isArray(d.history)?d.history:[];
    const headline=d.checked_at ? 'Last observation: '+stamp(d.checked_at) : emptyDate+'. Run a live check to begin.';
    const sampleAgeNote=d.stale ? h('p',{class:'note warn'},'This observation is stale. Use Run live check to verify the current state.') : null;
    body.replaceChildren(...[
      !d.storage?h('p',{class:'note warn'},'Health history is unavailable. Saved observations could not be loaded.'):null,
      h('p',{class:'muted small'},headline),
      sampleAgeNote,
      h('div',{class:'grid g4'},
        stat('Endpoints available',sampled?passed+' / '+sampled:'–',d.stale?'Stale observation':sampled?'Last observed HTTP result':'No sample yet',sampled&&!d.stale?(passed===sampled?'ok':'warn'):''),
        stat('API response time',apiRow?.ok?ms(apiRow.latency_ms):'–','Server to public API headers',apiRow?.ok&&!d.stale?'ok':''),
        stat('Sample runs (7 days)',count(d.samples),'Not continuous uptime'),
        stat('Measured tool failures',metrics.available?count(failed):'–',metrics.available?count(measured)+' recorded requests today (UTC)':'Statistics unavailable')),
      card(h('h2',{},'Endpoint observations'),
        h('p',{class:'muted small'},'Availability is measured on fixed public pages, not full browser rendering or end-to-end media processing. The API check also verifies the health flag.'),
        table(['Endpoint','Last result','Response','Samples (7d)','Observed success'],checks.map(c=>h('tr',{},
          h('td',{},h('b',{},c.name),h('div',{class:'muted mono'},c.path)),
          h('td',{},badge(c.latest),c.latest&&!c.latest.ok?h('div',{class:'muted small'},c.latest.reason):null),
          h('td',{},c.latest?ms(c.latest.latency_ms):'–'),
          h('td',{},c.samples>0?count(c.passed)+' / '+count(c.samples):'–'),
          h('td',{},c.samples>0?ratio(c.passed,c.samples):'–'))),'No endpoints available.')),
      card(h('h2',{},'Recent availability history'),
        h('p',{class:'muted small'},'Percentages describe successful observations only. No samples are assumed between runs; this is not a 24/7 uptime SLA.'),
        history.length?table(['Observed at (IST)','Available / checked','Result'],history.map(r=>h('tr',{},
          h('td',{},stamp(r.checked_at)),h('td',{},count(r.passed)+' / '+count(r.checked)),
          h('td',{},r.checked>0&&r.passed===r.checked?tag('All passed','ok'):tag('Review','warn'))))):
          h('p',{class:'muted'},'No observations in the last 7 days.')),
      card(h('h2',{},'Tool/API operations'),
        h('p',{class:'muted small'},'Today (UTC): '+ (metrics.day||'unknown date')+'. Counts come from recorded API requests, including invalid input, source restrictions and server errors. Browser-only exports may not be counted.'),
        metrics.available?table(['Operation','Requests#','Failures#','Success#','Avg. response'],toolRows.map(r=>h('tr',{},
          h('td',{},r.name),h('td',{class:'num'},count(r.requests)),h('td',{class:'num'},count(r.failures)),
          h('td',{class:'num'},ratio(r.success,r.requests)),h('td',{},ms(r.average_ms)))),'No recorded tool/API operations today.'):
          h('p',{class:'note warn'},'Tool statistics unavailable. No failure rate inferred.')),
      card(h('h2',{},'Error reports and Mini Wavi'),
        h('p',{class:'muted small'},reports.available?'Aggregated log counts today (IST), '+reports.day+'. Counts reflect reports, not unique visitors or verified defects.':'Error report counts unavailable.'),
        reports.available?h('div',{class:'grid g4'},...[
          ['Server',counts.server],['Visitor input / source',counts.visitor],['Browser',counts.browser],['AI + checks',(Number(counts.ai)||0)+(Number(counts.check)||0)]
        ].map(([label,n])=>stat(label,count(n),'Logged reports'))):null,
        d.wavi?h('div',{class:'row'},tag('Mini Wavi last ran '+stamp(d.wavi.checked_at)),h('span',{},count(d.wavi.open_groups)+' open groups · '+count(d.wavi.eligible)+' eligible for review')):
          h('p',{class:'muted'},'No Wavi operations result recorded yet.'),
        h('p',{class:'muted small'},'Health observations do not trigger a code change. Mini Wavi’s safe repair workflow and the Smart Issue Center remain separate.'),
        h('div',{class:'row'},h('a',{class:'btn ghost',href:'#errors'},'Review issues'),h('a',{class:'btn ghost',href:'#mini-ai'},'Open Wavi diagnosis')))
    ].filter(Boolean));
  }
  async function load(doCheck=false){
    busy(doCheck?run:refresh,true,doCheck?'Checking…':'Refreshing…');
    if(doCheck)refresh.disabled=true;else run.disabled=true;
    try {
      const report=await api(doCheck?endpoint+'/run':endpoint,doCheck?{}:undefined);
      draw(report);
      if(doCheck)toast(report.ran?'Live health observation recorded.':'A recent or running check was reused. Refresh to see the latest result.');
    } catch(e) {
      if(!body.querySelector('.card'))body.replaceChildren(errBox(e));
      toast(e.message,true);
    } finally {
      busy(doCheck?run:refresh,false);
      run.disabled=refresh.disabled=false;
    }
  }
  run.addEventListener('click',()=>load(true));
  refresh.addEventListener('click',()=>load());
  // Read last observations on entry only. Never start external checks from
  // page load, refresh, or a background timer.
  try{draw(await api(endpoint));}catch(e){body.replaceChildren(errBox(e));}
  return out;
};
if(location.hash==='#live-health'&&S)render();

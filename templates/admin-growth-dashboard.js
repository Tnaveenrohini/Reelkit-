'use strict';
/* Real, final Search Console data. All row text (including Google queries) is untrusted text, not HTML. */
SECTIONS['growth-dashboard']=async()=>{
  const out=sec('SEO Growth Dashboard','Use measured search demand to plan useful, original content improvements with Mini Wavi. Nothing here changes or publishes the site.');
  const nav=h('div',{class:'row',style:'flex-wrap:wrap;gap:8px'},
    h('a',{class:'btn ghost sm',href:'#gsc'},'Search Console details'),
    h('a',{class:'btn ghost sm',href:'#mini-ai'},'Mini Wavi Editor'),
    h('a',{class:'btn ghost sm',href:'#health'},'SEO Health'));
  out.append(nav);
  if(!S.google.connected||!S.settings.gsc_site){
    out.append(h('p',{class:'note warn'},'Search Console data is not connected. Ask the owner to check the Google connection and property in Settings. No traffic estimate is shown.'));
    return out;
  }
  const body=h('div',{'aria-live':'polite'},h('p',{class:'muted'},h('span',{class:'spin'}),' Loading finalized search data…'));
  const days=cache.growthDays||28;
  out.append(h('div',{class:'row',style:'margin:14px 0;flex-wrap:wrap;gap:8px'},
    h('div',{class:'seg',role:'group','aria-label':'Growth period'},[7,28,90].map(d=>h('button',{type:'button',class:d===days?'on':'','aria-pressed':d===days?'true':'false',onclick:()=>{cache.growthDays=d;render()}},d+' days'))),
    h('button',{type:'button',class:'btn ghost sm',onclick:()=>render()},'Refresh data')),body);
  const metric=(row,key)=>row?.[key]??null;
  function sub(d,key){
    const n=metric(d.totals,key),p=metric(d.previous,key);
    if(p===null) return 'Previous period unavailable';
    if(n===null) return 'Previously '+(key==='ctr'?pct(p):fmt(p));
    if(key==='position'){
      const delta=n-p, sign=delta<0?'Better by ':delta>0?'Worse by ':'Unchanged';
      return h('span',{class:delta<0?'up':delta>0?'down':''},delta===0?'Unchanged':sign+fmt(Math.abs(delta))+' positions',' · was '+fmt(p));
    }
    if(key==='ctr'){
      const delta=(n-p)*100;
      return h('span',{class:delta>0?'up':delta<0?'down':''},(delta>0?'+':'')+delta.toFixed(1)+' pp · was '+pct(p));
    }
    if(p===0) return 'Previously 0 · change '+(n>0?'+':'')+fmt(n);
    return h('span',{},change(n,p),' · was '+fmt(p));
  }
  try{
    const d=await api('/api/admin/gsc/growth?days='+days);
    const values=d.totals||{};
    const daily=(d.series||[]).filter(r=>r.clicks!=null&&r.impressions!=null);
    const complete=Boolean(d.totals&&d.previous);
    const opportunities=d.opportunities||[];
    body.replaceChildren(card(h('div',{class:'row',style:'flex-wrap:wrap;justify-content:space-between;gap:8px'},
      h('h2',{},'Measured organic search'),tag('Final Google data','ok')),
      h('p',{class:'muted small',style:'overflow-wrap:anywhere'},'Property: '+d.site+' · Last fetched '+when(d.checked_at)),
      h('p',{},'Current '+d.start+' – '+d.end),
      h('p',{class:'muted small'},'Previous '+d.previous_start+' – '+d.previous_end+' · equal '+d.days+'-day windows, Pacific Time. Ends three days ago to allow for reporting delay.'),
      !complete?h('p',{class:'note warn'},'A report period has no returned aggregate; unavailable metrics are shown as dashes, not zero.'):null,
      h('div',{class:'grid g4'},stat('Clicks',fmt(values.clicks),sub(d,'clicks')),stat('Impressions',fmt(values.impressions),sub(d,'impressions')),
        stat('Average CTR',pct(values.ctr),sub(d,'ctr')),stat('Average position',fmt(values.position),sub(d,'position'))),
      h('p',{class:'muted small'},'Position is Google’s impression-based average; smaller is better. Changes do not guarantee future ranking.')),
      card(h('h2',{},'Daily search trend'),
        daily.length?lineChart(daily,[{key:'clicks',color:'#818CF8',label:'Clicks'},{key:'impressions',color:'#2DD4BF',label:'Impressions'}],{label:'Actual search clicks and impressions on reported days'}):h('p',{class:'muted'},'No daily rows were returned.'),
        h('p',{class:'muted small'},daily.length+' of '+d.days+' days returned with clicks and impressions. The chart uses reported days only; missing dates are not treated as zero.'),
        h('details',{},h('summary',{},'View dated data'),table(['Date','Clicks#','Impressions#','Position#'],daily.map(r=>h('tr',{},h('td',{},r.date),h('td',{class:'num'},fmt(r.clicks)),h('td',{class:'num'},fmt(r.impressions)),h('td',{class:'num'},fmt(r.position)))), 'No data yet.'))),
      card(h('h2',{},'Prioritized review opportunities'),
        h('p',{class:'muted small'},'Based on '+d.queries+' returned query rows and '+d.pages+' page rows (up to '+d.row_limit+' each). Google returns top rows; this is not a complete keyword inventory. Query and page rows are separate, not matched.'),
        h('p',{class:'muted small'},'Rules: visible results with 100+ impressions and under 2% CTR; then positions 11–20 with 30+ impressions; then positions 21–40 with 100+ impressions. Each is a review candidate, not proof of a problem.'),
        ...opportunities.map(o=>h('div',{style:'border-top:1px solid var(--line,#283044);padding:14px 0;overflow-wrap:anywhere'},
          h('div',{class:'row',style:'flex-wrap:wrap;gap:8px'},tag(o.kind==='page'?'Page':'Search'),tag(o.reason,'warn')),
          h('h3',{style:'margin:8px 0'},o.value),
          h('p',{class:'muted small'},fmt(o.impressions)+' impressions · '+fmt(o.clicks)+' clicks · '+pct(o.ctr)+' CTR · position '+fmt(o.position)),
          h('p',{},o.action),
          h('a',{class:'btn ghost sm',href:o.kind==='page'?'#meta':'#gsc'},o.kind==='page'?'Review SEO metadata':'Review search details'))),
        !opportunities.length?h('p',{class:'muted'},'No returned rows satisfy these thresholds. This does not establish that all pages perform well.'):null),
      card(h('h2',{},'Mini Wavi Editor · draft-only workflow'),
        h('p',{},d.guide_report||'Stored guide report unavailable.'),
        h('p',{class:'muted'},'Review existing exam-photo and mobile Reels guides before making a new draft. Verify the real tool workflow; do not promise ranking or publish unsupported claims.'),
        h('div',{class:'row',style:'flex-wrap:wrap;gap:8px'},h('a',{class:'btn ghost',href:'#mini-ai'},'Prepare a Wavi draft'),h('a',{class:'btn ghost',href:'#guides'},'Review existing guides'))));
  }catch(e){
    body.replaceChildren(h('p',{class:'note warn'},'Search report unavailable. No traffic or opportunity numbers were inferred.'),errBox(e));
  }
  return out;
};

// State may finish loading before this separately served script.
if(location.hash.slice(1)==='growth-dashboard'&&S)render();

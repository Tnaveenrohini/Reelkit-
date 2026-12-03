const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const {JSDOM}=require('jsdom');

test('728x90 loads only on desktop home, never on mobile or tools',()=>{
  const dom=new JSDOM('<aside id="wr-desktop-ad" hidden data-src="https://ads.example.test/api/ads/desktop"><small>Advertisement</small></aside>',{
    url:'https://www.waverise.in/',runScripts:'outside-only'
  });
  const w=dom.window, slot=w.document.querySelector('aside');
  let changed;
  const media={matches:false,addEventListener:(event,fn)=>{assert.equal(event,'change');changed=fn;}};
  w.matchMedia=query=>{assert.equal(query,'(min-width: 1024px) and (hover: hover) and (pointer: fine)');return media;};
  try{
    w.eval(fs.readFileSync(path.join(__dirname,'../public/desktop-ad.js'),'utf8'));
    assert.equal(slot.querySelector('iframe'),null);
    assert.equal(slot.hidden,true);
    media.matches=true; changed();
    const frame=slot.querySelector('iframe');
    assert.equal(frame.src,'https://ads.example.test/api/ads/desktop');
    assert.equal(frame.title,'Advertisement');
    assert.equal(frame.getAttribute('sandbox'),'allow-scripts');
    assert.equal(frame.getAttribute('loading'),'lazy');
    assert.equal(frame.style.height,'90px');
    assert.equal(slot.hidden,false);
    changed();
    assert.equal(slot.querySelectorAll('iframe').length,1);
    w.history.pushState(null,'','/pdf-to-jpg');
    w.dispatchEvent(new w.Event('wr-route'));
    assert.equal(slot.querySelector('iframe'),null);
    assert.equal(slot.hidden,true);
    w.history.pushState(null,'','/te/');
    w.dispatchEvent(new w.Event('popstate'));
    assert.equal(slot.querySelectorAll('iframe').length,1);
    media.matches=false; changed();
    assert.equal(slot.querySelector('iframe'),null);
    assert.equal(slot.hidden,true);
  }finally{w.close();}
});

const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const {JSDOM}=require('jsdom');
const template=fs.readFileSync(path.join(__dirname,'../templates/index.html'),'utf8');
const code=template.split('/* Contact page: the message is sent to the WaveRise team inside the site (no email app) */')[1].split("addEventListener('pointermove'")[0];
test('Contact form shows an actual Wavi page reply as plain text',async()=>{
  const dom=new JSDOM('<form id=cform><input id=ctopic value="General question"><textarea id=cmsg>Resize an examination photo to 50 KB</textarea><input id=cname><input id=creply><input id=cweb><button id=csend>Send</button><p id=cnote role=status></p></form>',{runScripts:'outside-only',url:'https://www.waverise.in/contact'});
  const w=dom.window,d=w.document;
  try{
    w.$=s=>d.querySelector(s);
    w.h=(t,a)=>{const el=d.createElement(t);for(const [k,v] of Object.entries(a||{}))el.setAttribute(k,v);return el;};
    w.API='';w.lang='en';
    const calls=[];
    w.fetch=async(url,opts)=>{calls.push([url,JSON.parse(opts.body)]);return {ok:true,json:async()=>({ok:true,wavi_reply:'Use Photo MB to KB: https://www.waverise.in/photo-mb-to-kb'})}};
    vm.runInContext(code,dom.getInternalVMContext());
    d.querySelector('#cform').dispatchEvent(new w.Event('submit',{bubbles:true,cancelable:true}));
    await new Promise(r=>setTimeout(r,20));
    assert.equal(calls[0][0],'/api/contact');
    assert.ok(d.querySelector('#cnote').textContent.includes('Wavi automated reply:'));
    assert.ok(d.querySelector('#cnote').textContent.includes('https://www.waverise.in/photo-mb-to-kb'));
    assert.equal(d.querySelector('#cnote a'),null);
    assert.equal(d.querySelector('#cmsg').value,'');
  }finally{dom.window.close()}
});

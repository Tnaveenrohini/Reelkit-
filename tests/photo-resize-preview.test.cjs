const {test}=require('node:test');
const assert=require('node:assert/strict');
const {readFileSync}=require('node:fs');
const {join}=require('node:path');
const vm=require('node:vm');
const {JSDOM}=require('jsdom');
const template=readFileSync(join(__dirname,'../templates/index.html'),'utf8');
function preview(bytes,opts,language='en'){
 const dom=new JSDOM('',{runScripts:'outside-only'});
 try{
  const ctx=dom.getInternalVMContext();
  vm.runInContext("const I18N={en:{},te:{},hi:{},ta:{}};const L=k=>I18N["+JSON.stringify(language)+"][k];",ctx);
  vm.runInContext(template.match(/^function h\(t,a=\{\},\.\.\.c\)\{.*\}$/m)[0],ctx);
  vm.runInContext(template.slice(template.indexOf('/* Photo result copy'),template.indexOf('function showReduce()')),ctx);
  const result={blob:{size:bytes},w:200,h:230};
  const el=dom.window.resizedPhotoPreview(result,opts,'blob:actual-jpg');
  return {src:el.querySelector('img').getAttribute('src'),alt:el.querySelector('img').alt,text:el.textContent,status:el.querySelector('[role="status"]').className,objectFit:el.querySelector('img').style.objectFit,warnings:Array.from(dom.window.photoSizeWarnings(result,opts)),intro:vm.runInContext("L('kb_preset_intro')",ctx),notice:vm.runInContext("L('kb_preset_notice')",ctx)};
 }finally{dom.window.close()}
}
test('preview uses the exact result URL, uncropped dimensions and byte count',()=>{
 const r=preview(32768,{minKB:20,maxKB:50});
 assert.equal(r.src,'blob:actual-jpg');
 assert.equal(r.alt,'Resized JPG preview');
 assert.equal(r.objectFit,'contain');
 assert.match(r.text,/200 × 230 px · JPG · 32768 bytes/);
 assert.match(r.text,/Target: 20–50 KB/);
 assert.equal(r.status,'kbok');
 assert.match(template,/resizedPhotoPreview\(r,o,u2\)/);
 assert.match(template,/href:u2,download:name/);
});
test('checks exact byte limits including rounded near-boundary results',()=>{
 const opts={minKB:20,maxKB:50};
 assert.equal(preview(20480,opts).status,'kbok');
 assert.equal(preview(51200,opts).status,'kbok');
 for(const bytes of [20479,51201]){
  const r=preview(bytes,opts);
  assert.equal(r.status,'kbno');
  assert.match(r.text,/Size is outside the target/);
 }
 assert.match(preview(51200,{maxKB:50}).text,/Target: ≤ 50 KB/);
 assert.equal(preview(1024,{maxKB:1}).status,'kbok');
});
test('all four languages have translated preview and target status',()=>{
 for(const locale of ['te','hi','ta']){
  const r=preview(20000,{minKB:20,maxKB:50},locale);
  assert.notEqual(r.alt,'Resized JPG preview');
  assert.match(r.text,/20–50 KB/);
  assert.match(r.text,/20000/);
  assert.doesNotMatch(r.text,/undefined|kb_size_outside|Size is outside the target/);
  assert.equal(r.status,'kbno');
 }
});

test('oversize guidance explicitly preserves required fixed dimensions and uses the current notice',()=>{
 const opts={maxKB:50,minKB:20,W:200,H:230};
 const r=preview(51201,opts);
 assert.equal(r.warnings.length,1);
 assert.match(r.warnings[0],/200 × 230 px.*50 KB/);
 assert.match(r.warnings[0],/Keep the dimensions required by your form/);
 assert.match(r.warnings[0],/only if the current official notice permits it/);
 assert.match(preview(51201,{...opts,H:0}).warnings[0],/Keep the dimensions/);
 assert.match(preview(51201,{...opts,W:0}).warnings[0],/Keep the dimensions/);
 assert.match(preview(51201,{maxKB:50}).warnings[0],/Try another clear original/);
 assert.doesNotMatch(preview(51201,{maxKB:50}).warnings[0],/dimensions/);
 assert.deepEqual(preview(51200,opts).warnings,[]);
 assert.match(preview(20479,opts).warnings[0],/minimum of 20 KB/);
 assert.match(template,/const msgs=photoSizeWarnings\(r,o\)/);
 assert.doesNotMatch(template,/Leave width and height empty, or use smaller ones/);
});
test('exam presets are not promised to match every form or guarantee acceptance',()=>{
 const r=preview(32000,{maxKB:50});
 assert.match(r.intro,/only if it matches the current official notice/);
 assert.match(r.notice,/does not guarantee portal acceptance/);
 assert.match(template,/L\('kb_preset_intro'\).replace\('\{exam\}',ex.n\)/);
 assert.match(template,/L\('kb_preset_notice'\)/);
 assert.doesNotMatch(template,/make it exactly the size the form asks for/);
});
test('fixed and automatic size failure guidance and preset notice are available in four languages',()=>{
 for(const locale of ['te','hi','ta']){
  const fixed=preview(51201,{maxKB:50,W:200,H:230},locale);
  const auto=preview(51201,{maxKB:50},locale);
  assert.match(fixed.warnings[0],/200 × 230 px.*50 KB/);
  assert.match(auto.warnings[0],/50 KB/);
  assert.notEqual(fixed.warnings[0],auto.warnings[0]);
  assert.match(fixed.notice,/2026/);
  for(const copy of [...fixed.warnings,...auto.warnings,fixed.intro.replace('{exam}','IBPS'),fixed.notice])
   assert.doesNotMatch(copy,/undefined|kb_over_|\{(?:w|h|max|exam)\}|current official notice/);
 }
});

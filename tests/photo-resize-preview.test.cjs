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
  const el=dom.window.resizedPhotoPreview({blob:{size:bytes},w:200,h:230},opts,'blob:actual-jpg');
  return {src:el.querySelector('img').getAttribute('src'),alt:el.querySelector('img').alt,text:el.textContent,status:el.querySelector('[role="status"]').className,objectFit:el.querySelector('img').style.objectFit};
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

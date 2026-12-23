const assert = require('node:assert/strict');
const {readFileSync}=require('node:fs');
const {join}=require('node:path');
const test=require('node:test');
const {JSDOM}=require('jsdom');
const read=p=>readFileSync(join(__dirname,'..',p),'utf8');
const template=process.env.TM_HTML||read('templates/thumbnail-maker.html');
const script=process.env.TM_JS||read('public/thumbnail-maker.js');
function fixture(){
  const dom=new JSDOM(template,{runScripts:'outside-only',url:'https://www.waverise.in/thumbnail-maker'});
  const w=dom.window, d=w.document, get=k=>d.getElementById('tm-'+k);
  const draws=new Map(), images=[], urls=[], revoked=[], downloads=[], pngs=[];
  w.HTMLCanvasElement.prototype.getContext=function(){
    if(draws.has(this))return draws.get(this);
    const ctx={texts:[],guides:[],photos:[],font:'',createLinearGradient(){return {addColorStop(){}}},measureText(s){const f=Number((this.font.match(/(\d+(?:\.\d+)?)px/)||[])[1]||20);return {width:Array.from(s).length*f*.55}},fillText(...a){this.texts.push(a)},strokeText(){},strokeRect(...a){this.guides.push(a)},drawImage(...a){this.photos.push(a)}};
    for(const k of ['fillRect','save','restore','beginPath','arc','stroke','fill','moveTo','arcTo','closePath','setLineDash'])ctx[k]=()=>{};
    draws.set(this,ctx);return ctx;
  };
  w.HTMLCanvasElement.prototype.toBlob=function(cb,type){pngs.push({canvas:this,type});cb(new w.Blob(['mock png'],{type}))};
  w.Image=class{constructor(){this.naturalWidth=200;this.naturalHeight=100;images.push(this)}};
  w.URL.createObjectURL=blob=>{urls.push(blob);return 'blob:https://www.waverise.in/'+urls.length};
  w.URL.revokeObjectURL=url=>revoked.push(url);
  w.HTMLAnchorElement.prototype.click=function(){downloads.push({href:this.href,name:this.download})};
  w.eval(script);
  const emit=(k,event='input')=>get(k).dispatchEvent(new w.Event(event));
  const use=(name,type)=>{const f=new w.File(['test'],name,{type});Object.defineProperty(get('file'),'files',{value:[f],configurable:true});emit('file','change');return f};
  return {dom,get,draws,images,urls,revoked,downloads,pngs,emit,use};
}
test('supports formats and literal multilingual text with preview guides',()=>{
 const f=fixture();try{
   assert.equal(f.get('canvas').width,1280);assert.equal(f.get('canvas').height,720);
   f.get('ratio').value='portrait';f.emit('ratio');assert.equal(f.get('canvas').width,1080);assert.equal(f.get('canvas').height,1920);
   f.get('text').value='తెలుగు <b>தமிழ்</b>';f.emit('text');
   const ctx=f.draws.get(f.get('canvas'));assert.ok(ctx.texts.map(a=>a[0]).join(' ').includes('తెలుగు <b>தமிழ்</b>'));assert.equal(f.get('preview').querySelectorAll('b').length,0);assert.ok(ctx.guides.length);
   f.get('ratio').value='square';f.emit('ratio');assert.equal(f.get('canvas').height,1080);
   f.get('reset').click();assert.equal(f.get('text').value,'');
   f.get('sample').click();assert.match(f.get('text').value,/CREATE/);
 }finally{f.dom.window.close()}
});
test('photo import remains local and stale load cannot overwrite a reset',()=>{
 const f=fixture();try{
   const file=f.use('photo.jpg','image/jpeg');assert.equal(f.urls[0],file);
   f.images[0].onload();assert.ok(f.draws.get(f.get('canvas')).photos.length);assert.equal(f.revoked.length,1);
   f.get('zoom').value='200';f.emit('zoom');const draw=f.draws.get(f.get('canvas')).photos.at(-1);assert.ok(draw[3]>=1280);
   f.use('other.png','image/png');f.get('reset').click();const before=f.draws.get(f.get('canvas')).photos.length;
   f.images[1].onload();assert.equal(f.draws.get(f.get('canvas')).photos.length,before);
   f.use('bad.exe','application/octet-stream');assert.equal(f.get('message').dataset.error,'true');assert.equal(f.urls.length,2);
 }finally{f.dom.window.close()}
});
test('exports requested PNG dimensions with no preview guides',()=>{
 const f=fixture();try{
   f.get('ratio').value='portrait';f.emit('ratio');f.get('export').click();
   const {canvas,type}=f.pngs[0];assert.equal(type,'image/png');assert.equal(canvas.width,1080);assert.equal(canvas.height,1920);
   assert.equal(f.draws.get(canvas).guides.length,0);assert.equal(f.downloads[0].name,'waverise-cover-1080x1920.png');assert.equal(f.get('export').disabled,false);
 }finally{f.dom.window.close()}
});
'use strict';
const test=require('node:test'), assert=require('node:assert/strict');
const vm=require('node:vm'),fs=require('node:fs'),path=require('node:path');
test('tempo, wave preview and 30-second WAV render without an engine',async()=>{
 const els=new Map();
 function el(id){if(!els.has(id))els.set(id,{value:'',hidden:false,options:[],selectedOptions:[{textContent:'Folk percussion'}],load(){},removeAttribute(){},setAttribute(k,v){this[k]=v;}});return els.get(id);}
 const aiStyle={value:'indian-synth-folk'}, dappu={value:'telangana-dappu'};el('style').options=[aiStyle,dappu];
 el('mode').value='beat';el('style').value='folk';el('seconds').value='30';el('tempo').value='116';
 let out;
 class LocalURL extends URL {static createObjectURL(blob){out=blob;return 'blob:test';}static revokeObjectURL(){}}
 const calls=[];
 const sandbox={document:{getElementById:el},URL:LocalURL,Blob,crypto:globalThis.crypto,AbortController,setTimeout,clearTimeout,fetch:async(url)=>{calls.push(url);return {ok:true,json:async()=>({enabled:false})};}};
 vm.runInNewContext(fs.readFileSync(path.join(__dirname,'../public/music-studio.js'),'utf8'),sandbox);
 el('tempo').oninput();assert.equal(el('bpm').textContent,'116 BPM');
 await el('go').onclick();
 assert.equal(el('save').hidden,false);assert.ok(el('wave').d.length>500);
 assert.match(el('trackInfo').textContent,/116 BPM · 30 sec/);
 const bytes=Buffer.from(await out.arrayBuffer());
 assert.equal(bytes.subarray(0,4).toString(),'RIFF');assert.equal(bytes.readUInt32LE(40),30*24000*2);
 assert.equal(aiStyle.hidden,true);assert.equal(dappu.hidden,true);
 el('language').value='te';el('mode').value='song';el('mode').onchange();assert.equal(aiStyle.hidden,false);
 assert.equal(el('pronunciationBox').hidden,false);assert.equal(dappu.disabled,false);
 el('style').value=dappu.value;
 el('lyrics').value='[Chorus]\n'+'ఊరువాడ '.repeat(25);
 el('seconds').value='15';el('style').onchange();assert.equal(el('lyricFit').hidden,false);
 assert.match(el('lyricFit').textContent,/30 సెకన్లు/);
 el('seconds').value='30';el('seconds').onchange();assert.equal(el('lyricFit').hidden,true);
 assert.match(el('lyrics').value,/^\[Chorus\]/);
 el('language').value='ta';el('language').onchange();assert.equal(el('pronunciationBox').hidden,true);assert.equal(dappu.disabled,true);assert.equal(el('style').value,'folk');
 el('language').value='te';el('language').onchange();
 assert.equal(el('pronunciation').disabled,false);
 el('style').value=aiStyle.value;el('style').onchange();
 await el('go').onclick();assert.match(el('status').textContent,/not online/);
 el('mode').value='beat';el('mode').onchange();assert.equal(el('style').value,'folk');
 assert.equal(aiStyle.disabled,true);
 assert.deepEqual(calls,['/api/music/availability']);
});

test('only Telugu songs submit the optional direction separately from lyrics',async()=>{
 const els=new Map(), jobs=[];
 function el(id){if(!els.has(id))els.set(id,{value:'',hidden:false,options:[],selectedOptions:[{textContent:'Folk percussion'}],load(){},removeAttribute(){},setAttribute(k,v){this[k]=v;}});return els.get(id);}
 el('mode').value='song';el('style').value='folk';el('seconds').value='15';el('language').value='te';
 el('melodyDirection').value='rising';el('mode').value='song';
 el('style').value='telangana-dappu';
 el('lyrics').value='నువ్వు పక్కనుంటే మౌనమూ సంగీతం';el('pronunciation').value='మౌనమూ తర్వాత చిన్న విరామం';
 const sandbox={document:{getElementById:el},URL,Blob,crypto:globalThis.crypto,AbortController,setTimeout,clearTimeout,fetch:async(url,options)=>{
   if(url.endsWith('/availability'))return {ok:true,json:async()=>({enabled:true})};
   jobs.push(JSON.parse(options.body));return {ok:false,status:503,json:async()=>({detail:'Test worker unavailable'})};
 }};
 vm.runInNewContext(fs.readFileSync(path.join(__dirname,'../public/music-studio.js'),'utf8'),sandbox);
 await new Promise(resolve=>setImmediate(resolve));
 await el('go').onclick();
 assert.equal(jobs[0].style,'telangana-dappu');
 assert.equal(jobs[0].lyrics,el('lyrics').value);
 assert.equal(jobs[0].pronunciation_hint,el('pronunciation').value);
 assert.equal(jobs[0].melody_direction,'rising');
 assert.equal(el('melodyBox').hidden,false);
 el('language').value='ta';el('language').onchange();await el('go').onclick();
 assert.equal(jobs[1].style,'folk');
 assert.equal(Object.hasOwn(jobs[1],'pronunciation_hint'),false);
 el('language').value='te';el('mode').value='instrumental';el('mode').onchange();await el('go').onclick();
 assert.equal(Object.hasOwn(jobs[2],'pronunciation_hint'),false);
 assert.equal(Object.hasOwn(jobs[2],'melody_direction'),false);
 assert.equal(el('melodyDirection').disabled,true);
});

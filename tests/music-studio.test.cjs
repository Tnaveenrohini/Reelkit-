'use strict';
const test=require('node:test'), assert=require('node:assert/strict');
const vm=require('node:vm'),fs=require('node:fs'),path=require('node:path');
test('tempo, wave preview and 30-second WAV render without an engine',async()=>{
 const els=new Map();
 function el(id){if(!els.has(id))els.set(id,{value:'',hidden:false,options:[],selectedOptions:[{textContent:'Folk percussion'}],load(){},removeAttribute(){},setAttribute(k,v){this[k]=v;}});return els.get(id);}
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
 assert.deepEqual(calls,['/api/music/availability']);
});

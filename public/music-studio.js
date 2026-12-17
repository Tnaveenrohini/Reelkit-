'use strict';
const $=id=>document.getElementById(id);
const presets={folk:[108,[0,2,5,7,9],'Indian folk hand drums, bamboo flute'],melody:[78,[0,2,4,7,9],'gentle acoustic melody, flute and strings'],mass:[132,[0,3,5,7,10],'energetic South Indian percussion and bass'],devotional:[86,[0,2,4,7,11],'calm Indian devotional instrumental, bells and drone']};
let current=null, url='', aiReady=false;
let lastBeatStyle='folk';
const styleOption=value=>Array.from($('style').options).find(o=>o.value===value);
const isTeluguSong=()=>$('mode').value==='song'&&$('language').value==='te';
function syncDappu(){
 const active=isTeluguSong(), option=styleOption('telangana-dappu');
 if(option){option.hidden=!active;option.disabled=!active;}
 if(!active&&$('style').value==='telangana-dappu')$('style').value=lastBeatStyle;
 syncLyricFit();
}
function syncLyricFit(){
 const tip=$('lyricFit'),lyrics=$('lyrics').value;
 const words=lyrics.split(/\r?\n/).filter(line=>!/^\s*\[[^\]]+\]\s*$/.test(line)).join(' ').match(/[\p{L}\p{M}]+/gu)||[];
 const seconds=Number($('seconds').value);
 const crowded=isTeluguSong()&&$('style').value==='telangana-dappu'&&seconds>0&&words.length>seconds*1.6;
 tip.hidden=!crowded;
 tip.textContent=crowded?'ఈ ప్రివ్యూకి పదాలు ఎక్కువగా ఉన్నాయి. స్పష్టంగా వినిపించాలంటే చిన్న పల్లవి ప్రయత్నించు'+(seconds===15?' లేదా 30 సెకన్లు ఎంచుకో.':'.'):'';
}
function clearAudio(){if(url)URL.revokeObjectURL(url);url='';$('player').removeAttribute('src');$('player').load();$('player').hidden=true;$('save').hidden=true;$('save').removeAttribute('href');$('wave').setAttribute('d','M0 32H240');$('trackInfo').textContent='No track yet';$('emptyTrack').hidden=false;}
function result(blob,ext,info,wave){clearAudio();$('emptyTrack').hidden=true;$('trackInfo').textContent=info;if(wave)$('wave').setAttribute('d',wave);url=URL.createObjectURL(blob);$('player').src=url;$('player').hidden=false;$('save').href=url;$('save').download='waverise-'+Date.now()+'.'+ext;$('save').textContent='Download '+ext.toUpperCase();$('save').hidden=false;}
function mode(){const m=$('mode').value, local=m==='beat';const aiStyle=styleOption('indian-synth-folk');if(aiStyle){aiStyle.hidden=local;aiStyle.disabled=local;}if(local&&!Object.hasOwn(presets,$('style').value)){ $('style').value=lastBeatStyle; $('tempo').value=presets[lastBeatStyle][0];syncTempo(); }$('ai').hidden=local;$('tempoBox').hidden=!local;$('lyricsBox').hidden=m!=='song';$('melodyBox').hidden=m!=='song';$('melodyDirection').disabled=m!=='song';syncPronunciation();syncDappu();$('go').textContent=local?'Create beat':'Generate AI music';$('modeInfo').textContent=local?'Browser beats are synthesized on your device. They are not AI-generated.':'Generate new audio on WaveRise. No separate account or server key is needed.';}
function syncPronunciation(){const active=$('mode').value==='song'&&$('language').value==='te';$('pronunciationBox').hidden=!active;$('pronunciation').disabled=!active;}
$('language').onchange=()=>{syncPronunciation();syncDappu();};
$('seconds').onchange=syncLyricFit;
$('lyrics').oninput=syncLyricFit;
$('mode').onchange=()=>{clearAudio();mode();$('status').textContent='Ready.';};
function syncTempo(){ $('bpm').textContent=$('tempo').value+' BPM'; }
$('tempo').oninput=syncTempo;
$('style').onchange=()=>{syncLyricFit();const style=$('style').value;if($('mode').value!=='beat'||!Object.hasOwn(presets,style))return;lastBeatStyle=style;$('tempo').value=presets[style][0];syncTempo();};
function beat(style,seconds,tempo){
 const [,scale]=presets[style],rate=24000,total=rate*seconds,out=new Float32Array(total), step=60/tempo/2;
 let seed=new Uint32Array(1);crypto.getRandomValues(seed);let z=seed[0]||123;
 const rng=()=>{z^=z<<13;z^=z>>>17;z^=z<<5;return (z>>>0)/4294967296;};
 function add(at,len,fn){let p=Math.floor(at*rate);for(let i=0;i<len*rate&&p+i<total;i++)out[p+i]+=fn(i/rate);}
 const melody=Array.from({length:8},()=>scale[Math.floor(rng()*scale.length)]);
 for(let n=0;n*step<seconds;n++){let b=n*step;
 if(n%4===0)add(b,.29,t=>.36*Math.sin(2*Math.PI*(45*t+3*(1-Math.exp(-25*t))))*Math.exp(-t*15));
 if(n%4===2||style==='mass'&&n%8===7)add(b,.17,t=>(.10*Math.sin(2*Math.PI*164*t)+.12*(rng()*2-1))*Math.exp(-t*28));
 add(b,.055,t=>.05*(rng()*2-1)*Math.exp(-64*t));
 if(n%2===0||style==='folk'&&n%8===7){let hz=261.63*2**(melody[n%8]/12);add(b,.37,t=>.16*(Math.sin(2*Math.PI*hz*t)+.3*Math.sin(4*Math.PI*hz*t))*Math.min(1,t*80)*Math.exp(-t*7));}
 if(n%4===0)add(b,.57,t=>.11*Math.sin(2*Math.PI*130.81*t)*Math.min(1,t*28)*Math.exp(-t*5));
 }
 const buf=new ArrayBuffer(44+total*2),v=new DataView(buf);
 function t(p,s){for(let i=0;i<s.length;i++)v.setUint8(p+i,s.charCodeAt(i));}
 t(0,'RIFF');v.setUint32(4,36+total*2,true);t(8,'WAVE');t(12,'fmt ');v.setUint32(16,16,true);v.setUint16(20,1,true);v.setUint16(22,1,true);v.setUint32(24,rate,true);v.setUint32(28,rate*2,true);v.setUint16(32,2,true);v.setUint16(34,16,true);t(36,'data');v.setUint32(40,total*2,true);
 for(let i=0;i<total;i++){let x=out[i]*Math.min(1,i/250,(total-i)/6000);v.setInt16(44+2*i,Math.max(-1,Math.min(1,x))*32767,true);}
 let wave='';
 for(let j=0;j<80;j++){
   const start=Math.floor(j*total/80), end=Math.floor((j+1)*total/80);let peak=0;
   for(let k=start;k<end;k++)peak=Math.max(peak,Math.abs(v.getInt16(44+k*2,true))/32768);
   const h=Math.max(1,peak*72);wave+='M'+(j*3+1)+' '+(32-h).toFixed(1)+'V'+(32+h).toFixed(1);
 }
 return {blob:new Blob([buf],{type:'audio/wav'}),wave};
}
function pause(ms,signal){return new Promise((resolve,reject)=>{if(signal.aborted)return reject(signal.reason);let timer;const end=()=>{clearTimeout(timer);reject(signal.reason);};signal.addEventListener('abort',end,{once:true});timer=setTimeout(()=>{signal.removeEventListener('abort',end);resolve();},ms);});}
async function post(path,data,signal){
 const r=await fetch('/api/music/'+path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data),signal,cache:'no-store',redirect:'error'});
 if(!r.ok){const payload=await r.json().catch(()=>null);throw Error(typeof payload?.detail==='string'?payload.detail:'WaveRise music returned HTTP '+r.status+'.');}
 return r;
}
async function song(m,style,length,signal){
 if(!aiReady)throw Error('WaveRise AI music is not online yet. Browser beats are available.');
 const idea=$('idea').value.trim(),lyrics=$('lyrics').value.trim();
 if(m==='song'&&!lyrics)throw Error('Add your own lyrics first.');
 $('status').textContent='Submitting to WaveRise…';
 const language=$('language').value, data={mode:m,style,seconds:length,language,idea,lyrics};
 const pronunciation=m==='song'&&language==='te'?$('pronunciation').value.trim():'';
 if(pronunciation)data.pronunciation_hint=pronunciation;
 const melody=$('melodyDirection').value;
 if(m==='song'&&['soft','rising','classical'].includes(melody))data.melody_direction=melody;
 const j=await(await post('jobs',data,signal)).json();
 if(!j.token)throw Error('WaveRise did not return a job.');
 for(let i=0;i<180;i++){
  $('status').textContent='Waiting for music… '+(i*4)+'s';
  await pause(4000,signal);
  const p=await(await post('status',{token:j.token},signal)).json();
  if(p.state==='failed')throw Error('WaveRise could not generate this song.');
  if(p.state==='ready')return (await post('download',{token:j.token},signal)).blob();
 }
 throw Error('This job took too long. Try again later.');
}
$('cancel').onclick=()=>current?.abort();
$('go').onclick=async()=>{
 if(current)return;
 const m=$('mode').value,style=$('style').value,length=Number($('seconds').value);clearAudio();current=new AbortController();const ctrl=current;const timer=setTimeout(()=>ctrl.abort(),13*60*1000);
 $('go').disabled=true;$('mode').disabled=true;$('cancel').hidden=m==='beat';
 try{
  if(m==='beat'){
   const tempo=Number($('tempo').value), name=$('style').selectedOptions[0].textContent;
   const track=beat(style,length,tempo);
   result(track.blob,'wav',name+' · '+tempo+' BPM · '+length+' sec',track.wave);
  }else{
   const blob=await song(m,style,length,ctrl.signal);result(blob,'mp3','WaveRise AI · '+length+' sec');
  }
  $('status').textContent=m==='beat'?'Your beat is ready. Tap Play or make another.':'Your AI music is ready.';
 }
 catch(e){$('status').textContent=ctrl.signal.aborted?'Stopped waiting. A submitted server job may still finish.':e.message||'Generation failed.';}
 finally{clearTimeout(timer);current=null;$('go').disabled=false;$('mode').disabled=false;$('cancel').hidden=true;}
};
mode();
fetch('/api/music/availability',{cache:'no-store'}).then(r=>r.ok?r.json():null).then(x=>{
 aiReady=x?.enabled===true;
 if(!aiReady){
  for(const option of $('mode').options)if(option.value!=='beat')option.textContent+=' · coming soon';
 }
}).catch(()=>{});

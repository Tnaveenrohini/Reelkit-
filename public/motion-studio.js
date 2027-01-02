'use strict';
(() => {
  const defaults = {x:50,y:50,scale:100,rotation:0,opacity:100};
  const sizes = {'9:16':[720,1280],'16:9':[1280,720],'1:1':[720,720]};
  const clamp = (v,a,b) => Math.min(b,Math.max(a,v));
  const same = (a,b) => Math.abs(a-b)<.005;
  function pose(layer,t) {
    const keys=layer.keys;
    if(!keys.length) return layer.base;
    if(t<=keys[0].t) return keys[0].pose;
    if(t>=keys.at(-1).t) return keys.at(-1).pose;
    const next=keys.findIndex(k=>k.t>t);
    const a=keys[next-1],b=keys[next];
    let f=(t-a.t)/(b.t-a.t);
    if(a.ease==='hold') f=0;
    if(a.ease==='smooth') f=f*f*(3-2*f);
    return Object.fromEntries(Object.keys(defaults).map(k=>[k,a.pose[k]+(b.pose[k]-a.pose[k])*f]));
  }
  function setKey(layer,t,ease,patch={}) {
    const p={...pose(layer,t),...patch};
    const i=layer.keys.findIndex(k=>same(k.t,t));
    if(i>=0) layer.keys[i]={t,ease,pose:p};
    else layer.keys.push({t,ease,pose:p});
    layer.keys.sort((a,b)=>a.t-b.t);
  }
  function textMotion(layer,kind,duration){
    const initial={fade:{opacity:0},rise:{y:64,opacity:0},pop:{scale:55,opacity:0}}[kind];
    if(!initial||!Number.isFinite(duration)||duration<1||layer.type!=='text'||layer.keys.length)return false;
    const base={...layer.base};
    // Start with an invisible title, then ease back to its editable base pose.
    setKey(layer,0,'smooth',initial);
    setKey(layer,Math.min(1.2,duration/2),'smooth',base);
    return true;
  }
  function copyGraphic(layer,id){
    if(!layer||!['text','shape'].includes(layer.type))return null;
    const {type,name,text,color,base,start,end,source,keys}=layer;
    return {id,type,name:name.slice(0,65)+' copy',text,color,base:{...base},start,end,source,
      keys:keys.map(k=>({t:k.t,ease:k.ease,pose:{...k.pose}}))};
  }
  function active(l,t){return t>=l.start && t<l.end;}
  function preciseTime(value,duration){
    if(!Number.isFinite(value)||!Number.isFinite(duration)||duration<0)return null;
    return clamp(Math.round(value*100)/100,0,duration);
  }
  const formats=[['video/mp4;codecs=avc1.42001f,mp4a.40.2','mp4'],['video/mp4','mp4'],['video/webm;codecs=vp9,opus','webm'],['video/webm;codecs=vp8,opus','webm'],['video/webm','webm']];
  function codec(support) { return formats.find(([s])=>support(s)) || null; }
  if(typeof module!=='undefined'&&module.exports) { module.exports={pose,setKey,active,codec,textMotion,copyGraphic,preciseTime}; return; }
  const $=id=>document.getElementById(id);
  const canvas=$('canvas'),ctx=canvas.getContext('2d',{alpha:false});
  const state={time:0,duration:5,list:[],selected:null,next:1,playing:false,recording:false,frame:0,run:0,theme:true};
  let graph, outputUrl, recorder, cancel=false, drag=null, imports=0;
  const all=()=>state.list.find(l=>l.id===state.selected);
  const status=s=>{$('status').textContent=s;};
  const newLayer=(type,name)=>({id:state.next++,type,name,text:'Your title',color:type==='shape'?'#d9fc9d':'#fff4de',base:{...defaults},start:0,end:state.duration,source:0,keys:[]});
  const show=(tag,label)=>{const b=document.createElement(tag); b.textContent=label;return b;};
  const preferred=()=>typeof MediaRecorder!=='undefined'?codec(s=>MediaRecorder.isTypeSupported(s)):null;
  function revoke(l) {
    if(l.el&&l.type==='video'){l.el.pause();l.el.removeAttribute('src');l.el.load();}
    if(l.url) URL.revokeObjectURL(l.url);
    if(l.audio){l.audio.node.disconnect();l.audio.gain.disconnect();}
  }
  function stop() {
    state.playing=false;state.run++;cancelAnimationFrame(state.frame);
    state.list.filter(l=>l.type==='video').forEach(l=>{l.el.pause();if(l.audio)l.audio.gain.gain.value=0;});
    $('play').textContent='▶ Play';$('play').setAttribute('aria-label','Play preview');
  }
  function setRatio(){const [w,h]=sizes[$('ratio').value];canvas.width=w;canvas.height=h;fit();render();}
  function fit(){const vp=canvas.parentElement;const s=Math.min((vp.clientWidth-24)/canvas.width,(vp.clientHeight-24)/canvas.height); if(s>0){canvas.style.width=Math.floor(canvas.width*s)+'px';canvas.style.height=Math.floor(canvas.height*s)+'px';}}
  function timeUI(){
    $('scrub').value=state.time; $('clock').textContent=state.time.toFixed(2)+' / '+state.duration.toFixed(2)+' s';
    if(state.recording)return;
    const input=$('playhead-time');if(+input.max!==state.duration)input.max=state.duration;
    const t=preciseTime(state.time,state.duration),value=t.toFixed(2);
    if(document.activeElement!==input&&input.value!==value)input.value=value;
    $('nudge-back').disabled=t<=0;
    $('nudge-forward').disabled=t>=state.duration;
  }
  function controls() {
    const l=all(); $('editor').disabled=!l||state.recording; $('editor').hidden=!l;
    $('active').textContent=l?l.name:'No layer';
    $('text-fields').hidden=!l||l.type!=='text'; $('color-field').hidden=!l||!['text','shape'].includes(l.type);
    $('in-field').hidden=!l||l.type!=='video';
    $('raise').disabled=!l||state.list.at(-1)===l||state.recording;
    $('lower').disabled=!l||state.list[0]===l||state.recording;
    $('remove').disabled=!l||state.recording;
    $('duplicate').disabled=!l||!['text','shape'].includes(l.type)||state.recording||state.list.length>=10;
    if(!l) return;
    for(const e of document.querySelectorAll('[data-transform]')) if(e!==document.activeElement)e.value=+pose(l,state.time)[e.dataset.transform].toFixed(2);
    for(const e of document.querySelectorAll('[data-static]')) if(e!==document.activeElement)e.value=l[e.dataset.static];
    const key=l.keys.find(k=>same(k.t,state.time));
    if(key) $('ease').value=key.ease;
    $('key').textContent=key?'◆ Update keyframe':'◇ Set keyframe';
    $('remove-key').disabled=!key||state.recording;
    $('keyhint').textContent=l.keys.length?'Tap a diamond to jump to its keyframe.':'Set a keyframe at two different times to animate.';
    const m=$('markers');
    // Keep the focused marker alive between scrub changes.
    const signature=l.id+':'+l.keys.map(k=>k.t).join(',');
    if(m.dataset.signature!==signature){m.dataset.signature=signature;m.replaceChildren(...l.keys.map(k=>{
      const b=show('button','◆ '+k.t.toFixed(2)+'s');b.onclick=()=>jump(k.t);b.disabled=state.recording;return b;
    }));}
  }
  function layerList(){
    $('count').textContent=state.list.length+' / 10'; $('motion-add').disabled=state.recording||state.list.length>=10; $('layers').replaceChildren(...[...state.list].reverse().map(l=>{
      const li=document.createElement('li'),b=document.createElement('button'),name=show('span',l.name),type=show('span',l.type.toUpperCase());
      name.className='lname';type.className='faint';b.setAttribute('aria-current',l.id===state.selected);b.disabled=state.recording;
      b.append(name,type);b.onclick=()=>select(l.id);li.append(b);return li;
    })); controls();
  }
  function select(id){if(state.recording)return;state.selected=id;layerList();render();}
  function add(l){if(state.list.length>=10){revoke(l);status('This project already has 10 layers.');return false;}state.list.push(l);select(l.id);return true;}
  function duplicate(){
    const l=all();
    if(!l||state.recording||state.list.length>=10)return;
    const copy=copyGraphic(l,state.next);
    if(!copy)return;
    stop();state.next++;
    // Keep the original relative stacking position and select the new layer.
    state.list.splice(state.list.indexOf(l)+1,0,copy);
    select(copy.id);status('Layer duplicated. Edit the copy independently.');
  }
  function order(offset){const i=state.list.indexOf(all()); const j=i+offset;if(i<0||j<0||j>=state.list.length)return;[state.list[i],state.list[j]]=[state.list[j],state.list[i]];layerList();render();}
  function demo(){
    stop();state.list.forEach(revoke);state.list=[];state.time=0;state.duration=5;$('duration').value=5;$('scrub').max=5;$('ratio').value='9:16';state.theme=true;
    const bg=newLayer('shape','Lime disc');bg.color='#d9fc9d';bg.base={...defaults,y:47,scale:143};setKey(bg,0,'smooth',{scale:62,opacity:55});setKey(bg,1.45,'smooth',{scale:150,opacity:100});setKey(bg,5,'smooth',{scale:140});
    const text=newLayer('text','Motion title');text.text='MAKE IT\nMOVE';text.color='#172014';text.base={...defaults,y:47,scale:117};setKey(text,0,'smooth',{y:58,opacity:0});setKey(text,1.2,'smooth',{y:47,opacity:100});
    const sub=newLayer('text','Subtitle');sub.text='WAVERISE  /  MOTION';sub.color='#d9fc9d';sub.base={...defaults,y:78,scale:44};setKey(sub,.35,'smooth',{y:82,opacity:0});setKey(sub,1.65,'smooth',{y:77,opacity:100});
    state.list=[bg,text,sub];state.selected=text.id;setRatio();timeUI();layerList();status('Sample ready. Press Play, then try a keyframe.');
  }
  function addBasic(type){if(state.recording)return;state.theme=false;const l=newLayer(type,type==='text'?'Text '+state.next:'Shape '+state.next); add(l);render();}
  function addMotionText(){
    if(state.recording||state.list.length>=10)return;
    const l=newLayer('text','Animated text '+state.next);
    const kind=$('motion-preset').value;
    if(!textMotion(l,kind,state.duration))return;
    if(add(l)){jump(0);status('Animated text added. Edit its text and press Play.');}
  }
  function loadFile(file){
    const video=file.type.startsWith('video/'), image=file.type.startsWith('image/');
    if(!video&&!image) return Promise.reject(Error('Pick a photo or video file.'));
    if(file.size>200*1024*1024)return Promise.reject(Error('This editor supports files up to 200 MB.'));
    const url=URL.createObjectURL(file),el=document.createElement(video?'video':'img');
    const p=new Promise((resolve,reject)=>{
      let timer;
      const clean=()=>{clearTimeout(timer);el.removeEventListener('error',fail);el.removeEventListener(video?'loadeddata':'load',ok);};
      const fail=()=>{clean();URL.revokeObjectURL(url);reject(Error('This file could not be decoded in this browser. Try JPEG, PNG or an H.264 MP4.'));};
      const ok=()=>{clean();if(video&&(!Number.isFinite(el.duration)||!el.videoWidth)){fail();return;}
        if(state.recording||state.list.length>=10){URL.revokeObjectURL(url);reject(Error('The editor is busy or already has 10 layers.'));return;}
        const l=newLayer(video?'video':'image',file.name.slice(0,70)||'Media');l.url=url;l.el=el;
        if(video) l.end=Math.min(l.end,el.duration);
        state.theme=false;add(l);jump(state.time);resolve();};
      timer=setTimeout(fail,15000);
      el.addEventListener('error',fail,{once:true});el.addEventListener(video?'loadeddata':'load',ok,{once:true});
      if(video){el.preload='auto';el.playsInline=true;el.muted=true;el.addEventListener('seeked',render);el.addEventListener('loadeddata',render);}
      el.src=url;
    });
    return p;
  }
  async function pickFiles(files){stop();imports++;$('export').disabled=true;try{let successes=0,last=''; for(const f of files){if(state.list.length>=10){last='Layer limit reached.';break;}try{await loadFile(f);successes++;}catch(e){last=e.message;}}status([successes?successes+' file(s) added.':'',last].filter(Boolean).join(' '));}finally{imports--;if(!imports&&!state.recording)$('export').disabled=!preferred();}}
  function background(){
    const w=canvas.width,h=canvas.height;
    if(!state.theme){ctx.fillStyle='#121419';ctx.fillRect(0,0,w,h);return;}
    const g=ctx.createLinearGradient(0,0,w,h);g.addColorStop(0,'#222d23');g.addColorStop(1,'#11151d');ctx.fillStyle=g;ctx.fillRect(0,0,w,h);
    ctx.fillStyle='#b5d9a52a';const r=w/34;
    for(let x=r;x<w;x+=r)for(let y=r;y<h;y+=r){ctx.beginPath();ctx.arc(x,y,Math.max(.8,r/23),0,2*Math.PI);ctx.fill();}
  }
  function render(){
    const w=canvas.width,h=canvas.height,t=Math.min(state.time,state.duration-.0001);background();
    for(const l of state.list){
      if(!active(l,t))continue;const p=pose(l,t);if(p.opacity<=0)continue;
      ctx.save();ctx.translate(w*p.x/100,h*p.y/100);ctx.rotate(p.rotation*Math.PI/180);ctx.scale(p.scale/100,p.scale/100);ctx.globalAlpha=p.opacity/100;
      if(l.type==='shape'){ctx.fillStyle=l.color;ctx.beginPath();ctx.arc(0,0,Math.min(w,h)*.26,0,Math.PI*2);ctx.fill();}
      else if(l.type==='text'){
        const size=Math.min(w,h)*.126, lines=l.text.split('\n').slice(0,5);ctx.fillStyle=l.color;ctx.font='800 '+size+'px system-ui';ctx.textAlign='center';ctx.textBaseline='middle';
        lines.forEach((line,i)=>ctx.fillText(line,0,(i-(lines.length-1)/2)*size*1.02,w*.91));
      }else{
        const nw=l.el.videoWidth||l.el.naturalWidth,nh=l.el.videoHeight||l.el.naturalHeight;
        if(nw&&nh&&(l.type==='image'||l.el.readyState>=2)){const s=Math.min(w/nw,h/nh);try{ctx.drawImage(l.el,-nw*s/2,-nh*s/2,nw*s,nh*s);}catch{}}
      }ctx.restore();
    }
  }
  function videoTime(l,t){return clamp(l.source+t-l.start,0,Math.max(0,l.el.duration-.025));}
  function sync(t,run=false){
    for(const l of state.list){
      if(l.type!=='video')continue;const v=l.el;
      const has=active(l,t)&&l.source+t-l.start<v.duration;
      if(!has){v.pause();if(l.audio)l.audio.gain.gain.value=0;continue;}
      const s=videoTime(l,t);if((!run||v.paused||Math.abs(v.currentTime-s)>.32)&&Math.abs(v.currentTime-s)>.025){try{v.currentTime=s;}catch{}}
      if(l.audio) l.audio.gain.gain.value=run?1:0;
      if(run&&v.paused)v.play().catch(()=>{});
      if(!run)v.pause();
    }
  }
  function jump(t){if(state.recording)return;stop();state.time=clamp(t,0,state.duration);sync(Math.min(state.time,state.duration-.0001));timeUI();controls();render();}
  async function audio(recording){
    try{
      const videos=state.list.filter(l=>l.type==='video');
      if(!videos.length)return null;
      if(!graph){
        const AC=window.AudioContext||window.webkitAudioContext;if(!AC)return null;const context=new AC(),capture=context.createMediaStreamDestination(),monitor=context.createGain(),mix=context.createDynamicsCompressor();
        mix.connect(capture);mix.connect(monitor);monitor.connect(context.destination);graph={context,capture,monitor,mix};
      }
      graph.monitor.gain.value=recording?0:1;
      for(const l of videos){if(!l.audio){const node=graph.context.createMediaElementSource(l.el),gain=graph.context.createGain();gain.gain.value=0;node.connect(gain);gain.connect(graph.mix);l.audio={node,gain};}l.el.muted=false;}
      await graph.context.resume();return graph.capture.stream.getAudioTracks()[0]||null;
    }catch{return null;}
  }
  function play(){
    if(state.recording)return;if(state.playing){stop();controls();return;}if(state.time>=state.duration)jump(0);
    const id=++state.run;const at=state.time,begin=performance.now();
    audio(false);state.playing=true;$('play').textContent='Ⅱ Pause';$('play').setAttribute('aria-label','Pause preview');
    const tick=now=>{if(id!==state.run)return;state.time=Math.min(state.duration,at+(now-begin)/1000);sync(Math.min(state.time,state.duration-.0001),state.time<state.duration);timeUI();render();if(state.time<state.duration)state.frame=requestAnimationFrame(tick);else{stop();controls();}};
    state.frame=requestAnimationFrame(tick);
  }
  function lock(on){
    state.recording=on;for(const id of ['ratio','demo','clear','text','shape','media','motion-preset','play','restart','scrub','duration','playhead-time','nudge-back','nudge-forward'])$(id).disabled=on;$('export').disabled=on||!preferred();$('cancel-export').hidden=!on;timeUI();layerList();
    for(const b of $('markers').querySelectorAll('button'))b.disabled=on;
  }
  async function exportVideo(){
    const fmt=preferred(); if(!fmt||state.recording||imports)return;
    if(document.visibilityState==='hidden'){status('Open this tab before exporting.');return;}
    const hasVideo=state.list.some(l=>l.type==='video');
    stop();state.time=0;sync(0);render();timeUI();lock(true);cancel=false;status('Preparing export…');
    let stream, chunks=[], timer=0, visibility;
    const cleanup=()=>{clearTimeout(timer);document.removeEventListener('visibilitychange',visibility);if(stream)stream.getVideoTracks().forEach(t=>t.stop());stop();recorded=false;lock(false);};
    let recorded=false;
    try{
      const track=await audio(true);if(hasVideo&&!track){cleanup();status('This browser could not capture the clip audio. Try Android Chrome.');return;}
      stream=canvas.captureStream(30);if(track)stream.addTrack(track);
      recorder=new MediaRecorder(stream,{mimeType:fmt[0],videoBitsPerSecond:4500000});
      const out=recorder;
      out.ondataavailable=e=>{if(e.data.size)chunks.push(e.data);};
      out.onerror=()=>{cancel=true;cleanup();status('Export failed. Try a shorter project or another browser.');};
      out.onstop=()=>{
        cleanup();if(cancel)return;
        const mime=out.mimeType||fmt[0],ext=mime.startsWith('video/mp4')?'mp4':'webm';const blob=new Blob(chunks,{type:mime.split(';')[0]});
        if(blob.size<500){status('No video was recorded. Try a shorter project.');return;}
        if(outputUrl)URL.revokeObjectURL(outputUrl);outputUrl=URL.createObjectURL(blob);
        const a=$('download');a.href=outputUrl;a.download='waverise-motion.'+ext;a.textContent='Download '+ext.toUpperCase();a.hidden=false;
        status(ext.toUpperCase()+' ready · '+(blob.size/1048576).toFixed(1)+' MB');a.click();
      };
      visibility=()=>{if(document.hidden&&out.state!=='inactive'){cancel=true;out.stop();status('Export stopped because the tab was hidden. Keep it open and try again.');}};
      document.addEventListener('visibilitychange',visibility);
      const stopRecord=()=>{if(out.state!=='inactive')out.stop();};
      const begin=performance.now();out.start();recorded=true;
      timer=setTimeout(()=>{if(recorded)stopRecord();},state.duration*1000+1500);
      const tick=now=>{
        if(out.state==='inactive')return; const elapsed=(now-begin)/1000;
        state.time=Math.min(elapsed,state.duration);sync(Math.min(state.time,state.duration-.0001),true);render();timeUI();
        status('Exporting '+fmt[1].toUpperCase()+' · '+Math.min(100,Math.floor(elapsed/state.duration*100))+'% · keep this tab open');
        if(elapsed<state.duration)state.frame=requestAnimationFrame(tick);else stopRecord();
      };state.frame=requestAnimationFrame(tick);
    }catch{if(recorder&&recorder.state!=='inactive'){cancel=true;recorder.stop();}cleanup();status('Video export is unavailable in this browser. Try recent Chrome on Android.');}
  }
  const transform=(l,patch)=>{if(l.keys.length)setKey(l,state.time,$('ease').value,patch);else Object.assign(l.base,patch);render();controls();};
  for(const e of document.querySelectorAll('[data-transform],[data-static]')) e.addEventListener('change',()=>{
    const l=all();if(!l||state.recording)return;
    if(e.dataset.transform){const v=e.valueAsNumber;if(Number.isFinite(v))transform(l,{[e.dataset.transform]:clamp(v,+e.min,+e.max)});}
    else{const k=e.dataset.static;if(k==='text'||k==='color')l[k]=e.value;else if(Number.isFinite(e.valueAsNumber)){
      const maxSource=l.type==='video'?Math.max(0,l.el.duration-.05):0;
      l[k]=k==='start'?clamp(e.valueAsNumber,0,Math.max(0,l.end-.01)):k==='end'?clamp(e.valueAsNumber,l.start+.01,state.duration):clamp(e.valueAsNumber,0,maxSource);
    }sync(state.time);render();controls();}
    e.blur();controls();
  });
  $('ratio').onchange=setRatio;$('play').onclick=play;$('restart').onclick=()=>jump(0);$('scrub').oninput=()=>jump(+$('scrub').value);
  const playhead=$('playhead-time');
  playhead.onfocus=()=>{if(state.playing){stop();controls();}};
  playhead.onchange=()=>{
    if(state.recording)return;
    const t=preciseTime(playhead.valueAsNumber,state.duration);
    if(t!==null)jump(t);
    playhead.value=preciseTime(state.time,state.duration).toFixed(2);
  };
  $('nudge-back').onclick=()=>jump(preciseTime(state.time-.1,state.duration));
  $('nudge-forward').onclick=()=>jump(preciseTime(state.time+.1,state.duration));
  $('duration').onchange=()=>{const old=state.duration,d=$('duration');state.duration=clamp(d.valueAsNumber||5,1,30);d.value=state.duration;$('scrub').max=state.duration;
    for(const l of state.list){l.start=Math.min(l.start,state.duration-.01);l.end=clamp(same(l.end,old)?state.duration:l.end,l.start+.01,state.duration);}jump(state.time);};
  function replaceProject(){return !state.list.length||window.confirm('Replace the current project? It is not saved.');}
  $('demo').onclick=()=>{if(imports||state.recording||!replaceProject())return;demo();};
  $('clear').onclick=()=>{if(imports||state.recording||!replaceProject())return;stop();state.list.forEach(revoke);state.list=[];state.selected=null;state.theme=false;jump(0);layerList();status('New project. Add a video, photo, text or shape.');};
  $('motion-add').onclick=addMotionText;$('text').onclick=()=>addBasic('text');$('shape').onclick=()=>addBasic('shape');$('media').onclick=()=>$('files').click();
  $('files').onchange=()=>{const f=Array.from($('files').files);$('files').value='';if(f.length)pickFiles(f);};
  $('duplicate').onclick=duplicate;$('raise').onclick=()=>order(1);$('lower').onclick=()=>order(-1);$('remove').onclick=()=>{const l=all();if(!l)return;revoke(l);state.list=state.list.filter(x=>x!==l);select(state.list.at(-1)?.id);};
  $('key').onclick=()=>{const l=all();if(!l)return;setKey(l,state.time,$('ease').value);controls();};
  $('ease').onchange=()=>{const l=all(),k=l?.keys.find(x=>same(x.t,state.time));if(k)k.ease=$('ease').value;};
  $('remove-key').onclick=()=>{const l=all();if(!l)return;const p={...pose(l,state.time)};l.keys=l.keys.filter(k=>!same(k.t,state.time));if(!l.keys.length)l.base=p;controls();render();};
  canvas.onpointerdown=e=>{const l=all();if(!l||state.recording||!active(l,Math.min(state.time,state.duration-.001)))return;stop();const r=canvas.getBoundingClientRect(),p=pose(l,state.time);drag={id:e.pointerId,x:e.clientX,y:e.clientY,w:r.width,h:r.height,p};canvas.setPointerCapture(e.pointerId);};
  canvas.onpointermove=e=>{const l=all();if(!l||!drag||e.pointerId!==drag.id)return;transform(l,{x:clamp(drag.p.x+(e.clientX-drag.x)/drag.w*100,-200,300),y:clamp(drag.p.y+(e.clientY-drag.y)/drag.h*100,-200,300)});};
  canvas.onpointerup=canvas.onpointercancel=()=>{drag=null;};
  $('export').onclick=exportVideo;$('cancel-export').onclick=()=>{cancel=true;if(recorder&&recorder.state!=='inactive')recorder.stop();status('Export canceled.');};
  window.addEventListener('resize',fit);window.addEventListener('pagehide',()=>{if(recorder&&recorder.state!=='inactive'){cancel=true;recorder.stop();}});
  const fmt=preferred();$('format').textContent=fmt?fmt[1].toUpperCase():'video';$('export').disabled=!fmt;
  demo();if(!fmt)status('Preview works here; video export needs a browser with MediaRecorder support.');
})();

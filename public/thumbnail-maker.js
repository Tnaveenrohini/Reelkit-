(function () {
"use strict";
const sizes = {wide:[1280,720], portrait:[1080,1920], square:[1080,1080]};
const by = id => document.getElementById("tm-"+id);
const canvas = by("canvas");
const ctx = canvas.getContext("2d");
if (!ctx) {
  by("message").textContent="This browser cannot draw the canvas. Try another browser.";
  by("export").disabled=true; return;
}
const defaults = {ratio:"wide", bg:"#192950", accent:"#6d49c9", fit:"cover", zoom:"100", "image-x":"50", "image-y":"50", dim:"22", text:"CREATE\nSOMETHING", label:"YOUR NEXT IDEA", font:"bold", color:"#ffffff", style:"shadow", align:"left", "font-size":"12", "text-x":"12", "text-y":"56"};
const read = k=>by(k).value, number = k=>Number(read(k));
const clamp=(x,lo,hi)=>Math.max(lo,Math.min(hi,x));
let photo=null, version=0, busy=false, sample=true;
function message(text, error=false) {
  const el=by("message");el.textContent=text;el.dataset.error=String(error);
}
function pathRound(c,x,y,w,h,r){
  r=clamp(r,0,Math.min(w,h)/2);c.beginPath();c.moveTo(x+r,y);c.arcTo(x+w,y,x+w,y+h,r);c.arcTo(x+w,y+h,x,y+h,r);c.arcTo(x,y+h,x,y,r);c.arcTo(x,y,x+w,y,r);c.closePath();
}
function coverRect(w,h,iw,ih,fit,zoom,px,py){
  const scale=(fit==="contain"?Math.min(w/iw,h/ih):Math.max(w/iw,h/ih))*zoom;
  const dw=iw*scale,dh=ih*scale;
  return [(w-dw)*px,(h-dh)*py,dw,dh];
}
function abstract(c,w,h,m){
  const grad=c.createLinearGradient(0,0,w,h);grad.addColorStop(0,read("bg"));grad.addColorStop(1,read("accent"));
  c.fillStyle=grad;c.fillRect(0,0,w,h);
  if(!sample)return;
  c.save();c.globalAlpha=.28;c.strokeStyle="#fff";c.lineWidth=m*.015;
  for(let i=1;i<6;i++){c.beginPath();c.arc(w*.9,h*.37,m*(.2+i*.14),0,Math.PI*2);c.stroke();}
  c.globalAlpha=.48;c.fillStyle="#42d5d4";c.beginPath();c.arc(w*.92,h*.12,m*.23,0,Math.PI*2);c.fill();
  c.globalAlpha=.30;c.fillStyle="#efa969";c.beginPath();c.arc(w*.76,h*.89,m*.33,0,Math.PI*2);c.fill();
  c.restore();
}
function graphemes(t){
  if(typeof Intl!=="undefined" && Intl.Segmenter)return Array.from(new Intl.Segmenter(undefined,{granularity:"grapheme"}).segment(t),x=>x.segment);
  return Array.from(t);
}
function wrap(c,text,maxWidth) {
  const lines=[];
  for(const line of text.split(/\r?\n/)){
    if(!line.trim()){lines.push("");continue;}
    let cur="";
    for(const part of line.trim().split(/\s+/u)){
      const candidate=cur?cur+" "+part:part;
      if(c.measureText(candidate).width<=maxWidth){cur=candidate;continue;}
      if(cur){lines.push(cur);cur="";}
      if(c.measureText(part).width<=maxWidth){cur=part;continue;}
      for(const unit of graphemes(part)){
        if(cur && c.measureText(cur+unit).width>maxWidth){lines.push(cur);cur="";}
        cur+=unit;
      }
    }
    lines.push(cur);
  }
  return lines;
}
function fontFor(size,kind){
  return (kind==="bold"?"800 ":kind==="serif"?"700 ":"500 ")+size+"px "+(kind==="serif"?"Georgia, serif":"system-ui, sans-serif");
}
function draw(c,w,h,withGuide){
  const m=Math.min(w,h);
  abstract(c,w,h,m);
  if(photo){
    const [x,y,dw,dh]=coverRect(w,h,photo.naturalWidth,photo.naturalHeight,read("fit"),number("zoom")/100,number("image-x")/100,number("image-y")/100);
    c.drawImage(photo,x,y,dw,dh);
  }
  c.fillStyle="rgba(0,0,0,"+(number("dim")/100)+")";c.fillRect(0,0,w,h);
  const headline=read("text").trim(),tag=read("label").trim();
  if(headline || tag){
    let size=m*number("font-size")/100;
    const maxWidth=w*.85, kind=read("font"), style=read("style");
    c.font=fontFor(size,kind);let lines=headline?wrap(c,headline,maxWidth):[];
    // Shrink large multi-line text rather than letting it reach beyond the canvas.
    for(let n=0;n<30 && ((lines.length*size*1.16>h*.73)||Math.max(0,...lines.map(v=>c.measureText(v).width))>maxWidth);n++){
      size*=.9;c.font=fontFor(size,kind);lines=headline?wrap(c,headline,maxWidth):[];
    }
    const textW=Math.max(0,...lines.map(v=>c.measureText(v).width));
    const lineHeight=size*1.16, pad=m*.032, tagSize=m*.04, tagGap=tag?tagSize*1.85:0;
    c.font="700 "+tagSize+"px system-ui, sans-serif";
    const tagW=Math.min(maxWidth,c.measureText(tag).width);
    const contentW=Math.max(textW,tagW,1);
    const bw=Math.min(w-2*pad,contentW+2*pad),bh=Math.max(2*pad,lines.length*lineHeight+tagGap+2*pad);
    const x=clamp((w-bw)*number("text-x")/100,0,w-bw);
    const y=clamp((h-bh)*number("text-y")/100,0,Math.max(0,h-bh));
    const align=read("align"), textX=align==="left"?x+pad:align==="center"?x+bw/2:x+bw-pad;
    c.save();c.textAlign=align;c.textBaseline="top";
    if(style==="solid"){
      c.fillStyle="rgba(8,15,29,.88)";pathRound(c,x,y,bw,bh,m*.02);c.fill();
    }
    let ty=y+pad;
    if(tag){
      c.font="700 "+tagSize+"px system-ui, sans-serif";c.fillStyle="#d1f5ff";
      if(style==="shadow"){c.shadowColor="rgba(0,0,0,.9)";c.shadowBlur=m*.012;}
      c.fillText(tag,textX,ty,maxWidth);c.shadowBlur=0;ty+=tagGap;
    }
    c.font=fontFor(size,kind);c.fillStyle=read("color");
    if(style==="outline"){c.strokeStyle="#0a1020";c.lineWidth=Math.max(3,size*.11);c.lineJoin="round";}
    if(style==="shadow"){c.shadowColor="rgba(0,0,0,.95)";c.shadowBlur=m*.023;c.shadowOffsetY=m*.006;}
    lines.forEach((line,i)=>{
      const py=ty+i*lineHeight;
      if(style==="outline")c.strokeText(line,textX,py,maxWidth);
      c.fillText(line,textX,py,maxWidth);
    });
    c.restore();
  }
  if(withGuide){
    c.save();c.strokeStyle="#adfff0";c.lineWidth=Math.max(2,m*.0025);c.setLineDash([m*.012,m*.009]);c.strokeRect(w*.07,h*.07,w*.86,h*.86);c.restore();
  }
}
function render(){
  const [w,h]=sizes[read("ratio")]||sizes.wide;
  if(canvas.width!==w || canvas.height!==h){canvas.width=w;canvas.height=h;}
  by("size").textContent=w+" × "+h;
  by("zoom-value").textContent=read("zoom")+"%";
  by("dim-value").textContent=read("dim")+"%";
  by("font-size-value").textContent=read("font-size")+"%";
  draw(ctx,w,h,by("guides").checked);
}
function setDefaults(useSample){
  version++;photo=null;sample=useSample;by("file").value="";
  for(const [k,v] of Object.entries(defaults))by(k).value=v;
  by("guides").checked=true;
  if(!useSample){by("text").value="";by("label").value="";}
  render();
}
for(const field of Object.keys(defaults))by(field).addEventListener("input",render);
by("guides").addEventListener("change",render);
by("sample").addEventListener("click",()=>{setDefaults(true);message("Original sample loaded. Customize the words and colors.");});
by("reset").addEventListener("click",()=>{setDefaults(false);message("Blank design ready.");});
by("remove").addEventListener("click",()=>{version++;photo=null;sample=false;by("file").value="";render();message("Photo removed. Text and colors are unchanged.");});
by("file").addEventListener("change",()=>{
  const file=by("file").files[0];
  if(!file)return;
  const token=++version;
  if(!/^image\/(jpeg|png|webp|gif|avif|bmp|x-ms-bmp)$/i.test(file.type) && (file.type||!(/\.(jpe?g|png|webp|gif|avif|bmp)$/i.test(file.name)))){
    by("file").value="";message("Choose a JPEG, PNG, WebP, GIF, AVIF or BMP image.",true);return;
  }
  if(file.size>25*1024*1024){by("file").value="";message("Choose an image smaller than 25 MB for reliable mobile editing.",true);return;}
  message("Opening your photo…");
  const url=URL.createObjectURL(file),img=new Image();
  img.onload=()=>{
    URL.revokeObjectURL(url);
    if(token!==version)return;
    if(!img.naturalWidth || !img.naturalHeight || img.naturalWidth*img.naturalHeight>40e6){message("This photo is too large. Resize to fewer than 40 megapixels.",true);by("file").value="";return;}
    photo=img;sample=false;by("zoom").value="100";by("image-x").value="50";by("image-y").value="50";render();message("Photo opened. Original file remains unchanged.");
  };
  img.onerror=()=>{URL.revokeObjectURL(url);if(token===version){message("Could not read that photo. Try an ordinary JPEG or PNG.",true);by("file").value="";}};
  img.src=url;
});
by("export").addEventListener("click",()=>{
  if(busy)return;
  busy=true;by("export").disabled=true;message("Preparing PNG…");
  const out=document.createElement("canvas");out.width=canvas.width;out.height=canvas.height;
  try{
    draw(out.getContext("2d"),out.width,out.height,false);
    out.toBlob(blob=>{
      busy=false;by("export").disabled=false;
      if(!blob){message("PNG export failed. Try closing other tabs and export again.",true);return;}
      const link=document.createElement("a"),url=URL.createObjectURL(blob);
      link.href=url;link.download="waverise-cover-"+out.width+"x"+out.height+".png";document.body.appendChild(link);link.click();link.remove();
      setTimeout(()=>URL.revokeObjectURL(url),30000);
      message("PNG prepared at "+out.width+" × "+out.height+". Check your Downloads folder.");
    },"image/png");
  }catch(err){busy=false;by("export").disabled=false;message("PNG export unavailable. Try another browser or a smaller image.",true);}
});
render();
})();
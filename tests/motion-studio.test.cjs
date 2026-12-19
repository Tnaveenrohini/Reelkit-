const assert=require('node:assert/strict');
const test=require('node:test');
const {pose,setKey,active,codec}=require('../public/motion-studio.js');
const fresh=()=>({base:{x:50,y:50,scale:100,rotation:0,opacity:100},keys:[],start:1,end:5});
test('keyframes interpolate transforms and clamp to endpoints',()=>{
  const l=fresh();
  setKey(l,0,'linear',{x:0,opacity:0});
  setKey(l,4,'smooth',{x:100,opacity:100});
  assert.equal(pose(l,1).x,25);
  assert.equal(pose(l,2).opacity,50);
  assert.equal(pose(l,-1).x,0);
  assert.equal(pose(l,6).x,100);
  assert.equal(l.base.x,50);
});
test('smooth and hold easing, chronological keys, and replace at playhead',()=>{
  const l=fresh();
  setKey(l,4,'hold',{x:100});
  setKey(l,0,'smooth',{x:0});
  assert.equal(pose(l,1).x,15.625);
  setKey(l,.001,'hold',{x:12});
  assert.equal(l.keys.length,2);
  assert.equal(pose(l,3).x,12);
  assert.equal(pose(l,4).x,100);
});
test('layers are active only within their timeline region',()=>{
  const l=fresh();assert.equal(active(l,.9),false);assert.equal(active(l,1),true);assert.equal(active(l,5),false);
});
test('prefer real MP4 and explicitly fall back to WebM',()=>{
  assert.equal(codec(()=>true)[1],'mp4');
  assert.equal(codec(s=>s==='video/webm')[1],'webm');
  assert.equal(codec(()=>false),null);
});

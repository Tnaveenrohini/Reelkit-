const {test}=require('node:test');
const assert=require('node:assert/strict');
const {readFileSync}=require('node:fs');
const vm=require('node:vm');
const template=readFileSync(require('node:path').join(__dirname,'../templates/index.html'),'utf8');
const fn=template.slice(template.indexOf('function igLink(t)'),template.indexOf('\n{const q=new URLSearchParams(location.search)'));
const extract=vm.runInNewContext(fn+'\nigLink',{URL});
test('copied Android share and omitted scheme become a supported public URL',()=>{
 assert.equal(extract('Look at this reel https://www.instagram.com/reel/Abcdef123/?igsh=123'),'https://www.instagram.com/reel/Abcdef123/?igsh=123');
 assert.equal(extract('instagram.com/p/abcde/'),'https://instagram.com/p/abcde/');
 assert.equal(extract('https://threads.com/share/abcd1234'),'https://threads.com/share/abcd1234');
 assert.equal(extract('https://m.facebook.com/watch/?v=123'),'https://m.facebook.com/watch/?v=123');
 assert.equal(extract('https://x.com/example/status/123'), 'https://x.com/example/status/123');
});
test('reject profile, malformed, deceptive host and incomplete post before API',()=>{
 for(const s of ['https://www.instagram.com/example','https://instagram.com/reel/','https://instagram.com.evil.example/p/ABCDE','https://evil.example/?https://instagram.com/p/abcde','https://facebook.com/watch/','https://x.com/test/status/','https://instagram.com@evil.example/p/abcde','not a link'])assert.equal(extract(s),'',s);
});
test('avoid fabricated 60 second ranges and show download actions only after preview',()=>{
 for(const name of ['showRing','showClip']){
  const src=template.slice(template.indexOf('function '+name),template.indexOf('\nfunction ',template.indexOf('function '+name)+1));
  assert.match(src,/dur=Number.isFinite/); assert.match(src,/duration is unavailable/);
  assert.match(src,/onerror=\(\)=>\{actions.replaceChildren\(\)/);
  assert.match(src,/oncanplay=\(\)=>\{[^\n]+actions.replaceChildren/);
 }
});

const {test}=require('node:test');
const assert=require('node:assert/strict');
const {readFileSync}=require('node:fs');
const {join}=require('node:path');
const vm=require('node:vm');
const template=readFileSync(join(__dirname,'../templates/index.html'),'utf8');
const bootstrap=template.match(/<script id="wr-bootstrap">([\s\S]*?)<\/script>/)[1];

function run({href='https://www.waverise.in/te?a=1#tools', online=true, failed=false, applyLang}={}){
  const retries=[], clean=[], added=[];
  const elements=Object.fromEntries(['wrRecovery','wrRetryLink','wrRecoveryText'].map(id=>[id,{hidden:true}]));
  const root={lang:'te',dataset:failed?{wrScriptFailed:'1'}:{},classList:{add:x=>added.push(x)}};
  vm.runInNewContext(bootstrap,{URL,Date,applyLang, document:{documentElement:root,getElementById:id=>elements[id]},
    location:{href,replace:url=>retries.push(url)},navigator:{onLine:online},
    history:{state:null,replaceState:(_state,_title,url)=>clean.push(url)}});
  return {retries,clean,added,elements};
}

test('initializes the language and removes a temporary recovery parameter after success',()=>{
  let started=0;
  const r=run({href:'https://www.waverise.in/te?a=1&_wr_retry=123#tools',applyLang:()=>started++});
  assert.equal(started,1);
  assert.deepEqual(r.added,['wrjs']);
  assert.deepEqual(r.clean,['https://www.waverise.in/te?a=1#tools']);
  assert.deepEqual(r.retries,[]);
  assert.equal(r.elements.wrRecovery.hidden,true);
});

test('missing runtime retries once and preserves the language, existing query and fragment',()=>{
  const r=run();
  assert.equal(r.retries.length,1);
  assert.match(r.retries[0],/^https:\/\/www\.waverise\.in\/te\?a=1&_wr_retry=\d+#tools$/);
  assert.equal(r.elements.wrRecovery.hidden,false);
  assert.deepEqual(r.added,[]);
});

test('an incomplete runtime never starts and a second failure gives a manual retry without a loop',()=>{
  const r=run({href:'https://www.waverise.in/te?_wr_retry=123', failed:true, applyLang:()=>assert.fail('partial boot')});
  assert.deepEqual(r.retries,[]);
  assert.match(r.elements.wrRetryLink.href,/_wr_retry=\d+/);
  assert.equal(r.elements.wrRecovery.hidden,false);
});

test('offline startup shows manual recovery without trying to navigate',()=>{
  const r=run({online:false});
  assert.deepEqual(r.retries,[]);
  assert.equal(r.elements.wrRecovery.hidden,false);
});

test('the batch-download extension waits for the main router to exist',()=>{
  const creator=readFileSync(join(__dirname,'../public/creator.js'),'utf8');
  assert.doesNotThrow(()=>vm.runInNewContext(creator,{window:{}}));
});

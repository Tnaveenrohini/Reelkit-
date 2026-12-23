const assert = require('node:assert/strict');
const test = require('node:test');
const {readFileSync} = require('node:fs');
const {join} = require('node:path');
const {JSDOM} = require('jsdom');
const read = p => readFileSync(join(__dirname,'..',p),'utf8');
const core = require('../public/pdf-splitter.js');
const vendor = process.env.WR_TEST_PDF_LIB || join(__dirname,'..','public/vendor/pdf-lib.min.js');
const PDFLib = require(vendor);
const waitFor = async (predicate, timeout=3000) => {
  const until = Date.now()+timeout;
  while (!predicate()) {
    if(Date.now() > until) throw new Error('Timed out waiting for page state');
    await new Promise(r=>setTimeout(r,10));
  }
};
test('page ranges preserve typed order and reject invalid or duplicate entries', () => {
  assert.deepEqual(core.parseRange(' 3 , 1-2, 5 ',5),[3,1,2,5]);
  assert.deepEqual(core.parseRange('1-200',200),core.allPages(200));
  for (const value of ['', '0', '2-1', '1,1', '1-3,3', '8', '1,', '-1', '1e1', '1.2', '1;2', '1-999999999']) assert.throws(()=>core.parseRange(value,5));
  assert.throws(()=>core.parseRange('1',201));
  assert.deepEqual(core.movePage([1,2,3],1,-1),[2,1,3]);
  assert.deepEqual(core.movePage([1,2],0,-1),[1,2]);
});
test('extracts actual PDF pages in requested order without changing source', async () => {
  const src = await PDFLib.PDFDocument.create();
  for (const width of [100,200,300,400]) src.addPage([width,500]);
  const out = await PDFLib.PDFDocument.load(await core.extract(PDFLib,src,[4,1,3]));
  assert.equal(out.getPageCount(),3);
  assert.deepEqual(out.getPages().map(p=>p.getWidth()),[400,100,300]);
  assert.deepEqual(src.getPages().map(p=>p.getWidth()),[100,200,300,400]);
  for (const pages of [[],[0],[5],[1,1]]) await assert.rejects(core.extract(PDFLib,src,pages));
});
test('sample workflow applies range, moves/removes pages and downloads a real split PDF', async () => {
  const dom = new JSDOM(read('templates/pdf-splitter.html'),{runScripts:'outside-only',url:'https://www.waverise.in/pdf-splitter'});
  const {getElementById} = dom.window.document;
  const get = id => getElementById.call(dom.window.document,'ps-'+id);
  const uploaded = [];
  const clicked = [];
  const revoked = [];
  dom.window.URL.createObjectURL = blob => {uploaded.push(blob);return 'blob:https://www.waverise.in/output'};
  dom.window.URL.revokeObjectURL = url => revoked.push(url);
  dom.window.HTMLAnchorElement.prototype.click = function(){clicked.push(this.download)};
  dom.window.eval(readFileSync(vendor,'utf8'));
  dom.window.eval(read('public/pdf-splitter.js'));
  const pages = () => Array.from(get('pages').querySelectorAll('li strong')).map(el=>el.textContent);
  try {
    assert.equal(get('export').disabled,true);
    get('sample').click();
    await waitFor(()=>!get('apply').disabled);
    assert.match(get('name').textContent,/WaveRise-sample/);
    assert.deepEqual(pages(),['Page 1','Page 2','Page 3','Page 4','Page 5']);
    get('range').value='3,1-2,5';get('apply').click();
    assert.deepEqual(pages(),['Page 3','Page 1','Page 2','Page 5']);
    get('range').value='3,3';get('apply').click();
    assert.match(get('status').textContent,/listed twice/);
    assert.deepEqual(pages(),['Page 3','Page 1','Page 2','Page 5']);
    get('pages').querySelector('[data-page="3"][data-action="down"]').click();
    assert.deepEqual(pages(),['Page 1','Page 3','Page 2','Page 5']);
    get('pages').querySelector('[data-page="2"][data-action="remove"]').click();
    assert.deepEqual(pages(),['Page 1','Page 3','Page 5']);
    get('export').click();
    await waitFor(()=>clicked.length);
    const arrayBuffer = await new Promise((resolve,reject)=>{const reader=new dom.window.FileReader();reader.onload=()=>resolve(reader.result);reader.onerror=reject;reader.readAsArrayBuffer(uploaded[0]);});
    const result=await PDFLib.PDFDocument.load(new Uint8Array(arrayBuffer));
    assert.equal(result.getPageCount(),3);
    assert.equal(clicked[0],'WaveRise-sample-selected.pdf');
    assert.match(get('status').textContent,/Prepared 3-page PDF/);
    get('all').click();assert.equal(pages().length,5);
    get('clear').click();assert.equal(pages().length,0);
    assert.equal(get('export').disabled,true);
    assert.deepEqual(revoked,['blob:https://www.waverise.in/output']);
  } finally {dom.window.close()}
});
test('a local file is parsed; invalid replacement does not export the previous document',async()=>{
  const dom=new JSDOM(read('templates/pdf-splitter.html'),{runScripts:'outside-only'});
  const win=dom.window,get=id=>win.document.getElementById('ps-'+id);
  win.eval(readFileSync(vendor,'utf8'));win.eval(read('public/pdf-splitter.js'));
  try{
    const pdf = await PDFLib.PDFDocument.create();pdf.addPage([200,400]);pdf.addPage([300,500]);
    const bytes=await pdf.save();
    const use = (name,data,type) => {
      const f=new win.File([data],name,{type});
      f.arrayBuffer=async()=>new win.Uint8Array(data).buffer;
      Object.defineProperty(get('file'),'files',{value:[f],configurable:true});
      get('file').dispatchEvent(new win.Event('change'));
    };
    use('private.pdf',bytes,'application/pdf');await waitFor(()=>!get('apply').disabled);
    assert.match(get('count').textContent,/2 pages selected/);
    use('broken.pdf',new Uint8Array([1,2,3]),'application/pdf');
    await waitFor(()=>get('status').dataset.error==='true');
    assert.equal(get('export').disabled,true);
    assert.equal(get('meta').hidden,true);
  } finally {win.close()}
});

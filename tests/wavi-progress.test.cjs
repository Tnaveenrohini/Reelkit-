const { strict: assert } = require('node:assert');
const { test } = require('node:test');
const { readFileSync } = require('node:fs');
const { join } = require('node:path');
const { JSDOM } = require('jsdom');

test('the admin panel shows reported job stages and does not invent progress', async () => {
  const dom = new JSDOM('', { url: 'https://www.waverise.in/admin', runScripts: 'outside-only' });
  const w = dom.window;
  try {
    w.eval(`
globalThis.SECTIONS = {}; globalThis.S = null; globalThis.latest = null;
globalThis.h = (name, props, ...kids) => {
  const n = document.createElement(name);
  for (const [k,v] of Object.entries(props || {})) {
    if (v == null || v === false) continue;
    if (k.startsWith('on')) n.addEventListener(k.slice(2),v);
    else if (k === 'value') n.value = v;
    else n.setAttribute(k,v === true ? '' : v);
  }
  n.append(...kids.flat(Infinity).filter(x => x != null));
  return n;
};
globalThis.card = (...x) => h('div',{},...x); globalThis.sec = (...x) => h('section',{},...x);
globalThis.api = async path => path === '/api/admin/bot' ?
  { engine:'own', ai:true, daily:null } : { connected:true, job:latest };
globalThis.mb = (t) => h('button',{},t); globalThis.$ = () => null;
globalThis.when = () => '10:00 am'; globalThis.tag = (t,c) => h('span',{class:c},t);`);
    w.eval(readFileSync(join(__dirname, '../templates/admin-bot.js'), 'utf8'));
    const url = 'https://github.com/Tnaveenrohini/Reelkit-/actions/runs/1234';
    const at = Math.floor(Date.now() / 1000);
    w.latest = { id:1234, state:'running', at, checked_at:at, url,
      progress:{ prepare:'passed', code:'running', test:'waiting' } };
    w.document.body.append(await w.SECTIONS.bot());
    const tick = () => new Promise(resolve => setImmediate(resolve));
    await tick();
    const live = w.document.querySelector('.wavi-live');
    assert.equal(live.hidden, false);
    assert.equal(live.querySelector('[aria-current=step] .warn').textContent, 'In progress');
    assert.match(live.textContent, /Prepare the coding modelDone/);
    assert.match(live.textContent, /Run automated testsWaiting/);
    assert.match(live.textContent, /Package the draftNot reported/);
    const check = [...w.document.querySelectorAll('button')].find(b => b.textContent === 'Check status');
    w.latest = { ...w.latest, state:'failed', progress:{ prepare:'passed', code:'failed', test:'skipped', draft:'skipped' } };
    check.click();
    await tick();
    assert.equal(live.querySelector('[aria-current=step]'), null);
    assert.match(live.textContent, /Write the code draftFailed/);
    assert.match(live.textContent, /Run automated testsSkipped/);
    assert.equal(w.document.querySelector('[role=status] a').href, url);
    assert.doesNotMatch(w.document.querySelector('[role=status]').textContent, /Tests passed/);
  } finally {
    dom.window.close();
  }
});

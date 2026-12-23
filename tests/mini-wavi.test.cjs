const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const { JSDOM } = require('jsdom');
const script = fs.readFileSync(require.resolve('../public/mini-wavi.js'), 'utf8');
const index = fs.readFileSync(require.resolve('../templates/index.html'), 'utf8');
const seo = '<script type="application/json" id="wr-seo">{"reduce":{"s":"photo-mb-to-kb","h":"Photo MB to KB Converter"},"chat":{"s":"chat","h":"WaveRise Chat"}}</script>';

function page({ url = 'https://www.waverise.in/', body = seo + '<footer>f</footer>', lang } = {}) {
  const dom = new JSDOM(`<!doctype html><html><body>${body}</body></html>`, { url, runScripts: 'outside-only', pretendToBeVisual: true });
  const { window } = dom, d = window.document;
  if (lang) window.localStorage.setItem('rk_lang', lang);
  return { dom, window, d, start: () => window.eval(script) };
}
const tick = w => new Promise(r => w.setTimeout(r, 30));

test('every WaveRise page loads the Mini Wavi files once', () => {
  assert.equal(index.split('/mini-wavi.js?v=').length, 2);
  assert.equal(index.split('/mini-wavi.css?v=').length, 2);
  const reel = fs.readFileSync(require.resolve('../templates/reel-safe-zone.html'), 'utf8');
  assert.ok(reel.includes('/mini-wavi.js?v=') && reel.includes('/mini-wavi.css?v='));
});

test('bubble opens a compact chat that answers through Wavi\'s own engine', async () => {
  const { dom, window, d, start } = page();
  const asked = [];
  window.wrHelp = { reply: async (q, hh) => { asked.push([q, hh]); return ['Use the [KB tool](/photo-mb-to-kb) or [this](https://evil.example/x).', ['reduce', 'nope']]; } };
  start();
  const fab = d.querySelector('.mwv-fab'), panel = d.querySelector('.mwv-panel');
  assert.ok(fab && panel.hidden);
  fab.click();
  assert.equal(panel.hidden, false);
  assert.equal(fab.getAttribute('aria-expanded'), 'true');
  assert.match(d.querySelector('.mwv-bot').textContent, /Mini Wavi/);
  d.querySelector('.mwv-in').value = 'photo 50kb';
  d.querySelector('.mwv-form').dispatchEvent(new window.Event('submit', { cancelable: true }));
  await tick(window);
  assert.equal(asked[0][0], 'photo 50kb');
  const last = [...d.querySelectorAll('.mwv-bot')].pop();
  const links = [...last.querySelectorAll('a')].map(a => a.getAttribute('href'));
  assert.deepEqual(links, ['/photo-mb-to-kb', '/photo-mb-to-kb']);   // answer link + tool chip; outside link stays text
  assert.match(last.textContent, /this/);
  assert.equal(d.querySelector('.mwv-me').textContent, 'photo 50kb');
  assert.equal(JSON.parse(window.sessionStorage.getItem('wr_mini_wavi')).length, 2);
  window.dispatchEvent(new window.KeyboardEvent('keydown', { key: 'Escape' }));
  assert.equal(panel.hidden, true);
  dom.window.close();
});

test('pages without wrHelp use /api/help, and busy or empty replies get a clear message', async () => {
  const { dom, window, d, start } = page({ lang: 'te' });
  const calls = [];
  let next = { status: 429, body: { busy: true } };
  window.fetch = async (u, o) => { calls.push([u, JSON.parse(o.body)]); return { status: next.status, json: async () => next.body }; };
  start();
  window.wrMiniWavi.open();
  assert.equal(d.querySelector('.mwv-in').placeholder, 'Wavi ని అడగండి…');
  await window.wrMiniWavi.ask('hello');
  assert.equal(calls[0][0], '/api/help');
  assert.equal(calls[0][1].lang, 'te');
  assert.match([...d.querySelectorAll('.mwv-bot')].pop().textContent, /బిజీ/);
  next = { status: 200, body: { ai: true, answer: null } };
  await window.wrMiniWavi.ask('???');
  const unsure = [...d.querySelectorAll('.mwv-bot')].pop();
  assert.equal(unsure.querySelector('a').getAttribute('href'), '/contact');
  dom.window.close();
});

test('no bubble on the Wavi chat page', () => {
  const { dom, d, start } = page({ url: 'https://www.waverise.in/te/chat' });
  start();
  assert.ok(d.getElementById('mini-wavi').hasAttribute('data-off'));
  dom.window.close();
});

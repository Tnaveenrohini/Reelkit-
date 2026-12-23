const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const { JSDOM } = require('jsdom');
const html = fs.readFileSync(require.resolve('../templates/index.html'), 'utf8');
const launcher = html.slice(html.indexOf('<section id="wr-launch"'), html.indexOf('</section>', html.indexOf('<section id="wr-launch"')) + 10);
const script = fs.readFileSync(require.resolve('../public/home-launcher.js'), 'utf8');

function page() {
  const dom = new JSDOM(launcher, {url:'https://www.waverise.in/', runScripts:'outside-only'});
  const {window} = dom, d = window.document;
  window.eval(script);
  const q = d.querySelector('input');
  const input = value => { q.value = value; q.dispatchEvent(new window.Event('input')); };
  const shown = () => [...d.querySelectorAll('.wl-card:not([hidden])')].map(x => x.dataset.id);
  return {dom,window,d,input,shown};
}
test('homepage filters, empty state and Telugu search', () => {
  const {dom,window,d,input,shown} = page();
  assert.equal(shown().length,8);
  input("thumbnail");
  assert.deepEqual(shown(),["thumbnail-maker"]);
  input("extract reorder");
  assert.deepEqual(shown(),["pdf-splitter"]);
  input('keyframes');
  assert.deepEqual(shown(),['motion']);
  input('no matching term');
  assert.equal(d.querySelector('[role=status]').hidden,false);
  input('');
  d.querySelector('button[data-kind=audio]').click();
  assert.deepEqual(shown(),['music','mp3']);
  d.documentElement.lang = 'te';
  window.dispatchEvent(new window.Event('wr-lang'));
  d.querySelector('button[data-kind=all]').click();
  input('పాస్‌పోర్ట్');
  assert.deepEqual(shown(),['passport']);
  input('PDF పేజీలు');
  assert.deepEqual(shown(),['pdf-splitter']);
  dom.window.close();
});
test('recent tools store only known IDs and can be cleared', () => {
  const {dom,window,d} = page();
  const a = d.querySelector('[data-id=motion]');
  a.addEventListener('click', ev => ev.preventDefault());
  a.click();
  window.dispatchEvent(new window.Event('wr-route'));
  assert.equal(d.querySelector('.wl-recent a').getAttribute('href'),'/motion-studio');
  assert.deepEqual(JSON.parse(window.localStorage.getItem('wr_quick_tools_v1')),['motion']);
  d.querySelector('.wl-clear').click();
  assert.equal(window.localStorage.getItem('wr_quick_tools_v1'),null);
  assert.equal(d.querySelector('.wl-recent').hidden,true);
  window.localStorage.setItem('wr_quick_tools_v1','["https://example.invalid","safe"]');
  window.dispatchEvent(new window.Event('wr-route'));
  assert.equal(d.querySelector('.wl-recent a').getAttribute('href'),'/reel-safe-zone');
  dom.window.close();
});

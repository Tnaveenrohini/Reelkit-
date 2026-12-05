const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { JSDOM } = require('jsdom');
const fromRepo = file => fs.readFileSync(path.resolve(__dirname, '..', file), 'utf8');
const source = fromRepo('public/rewards-promo.js');
const markup = fromRepo('templates/index.html');
const flush = () => new Promise(resolve => setImmediate(resolve));

function open(view, state, { offline = false } = {}) {
  const dom = new JSDOM(markup, { url: 'https://www.waverise.in/', runScripts: 'outside-only' });
  const w = dom.window, root = w.document.documentElement, fetches = [];
  root.dataset.view = view;
  w.fetch = async (url, options) => {
    fetches.push({ url, credentials: options.credentials });
    if (offline) throw new Error('Unavailable');
    return { ok: true, json: async () => state };
  };
  w.eval(source);
  return { w, root, fetches, promo: w.document.getElementById('wr-rewards-promo') };
}

test('active home promo links to the real rewards tab without opening a new window', async () => {
  const { w, promo, fetches, root } = open('home', { available: true, active: true });
  try {
    assert.equal(promo.hidden, true);
    await flush();
    assert.equal(promo.hidden, false);
    assert.equal(promo.closest('#home2').id, 'home2');
    const link = promo.querySelector('a');
    assert.equal(link.href, 'https://www.waverise.in/ringtones#rewards');
    assert.equal(link.target, '');
    assert.match(link.textContent, /View rewards/);
    assert.deepEqual(fetches, [{ url: '/api/c/rewards?summary=true', credentials: 'omit' }]);
    root.lang = 'te';
    w.dispatchEvent(new w.Event('wr-lang'));
    assert.equal(link.textContent, 'రివార్డ్స్ చూడండి');
    assert.equal(link.href, 'https://www.waverise.in/ringtones#rewards');
  } finally { w.close(); }
});

test('promo stays hidden for inactive events and when status is unavailable', async () => {
  for (const fixture of [
    open('home', { available: true, active: false }),
    open('home', { available: false, active: true }),
    open('home', null, { offline: true }),
  ]) {
    try { await flush(); assert.equal(fixture.promo.hidden, true); }
    finally { fixture.w.close(); }
  }
});

test('non-home screens never show or request the promo', async () => {
  const { w, root, promo, fetches } = open('guide', { available: true, active: true });
  try {
    await flush();
    assert.equal(promo.hidden, true);
    assert.equal(fetches.length, 0);
    root.dataset.view = 'home';
    w.dispatchEvent(new w.Event('wr-route'));
    await flush();
    assert.equal(promo.hidden, false);
    root.dataset.view = 'guide';
    w.dispatchEvent(new w.Event('wr-route'));
    assert.equal(promo.hidden, true);
    assert.equal(fetches.length, 1);
  } finally { w.close(); }
});

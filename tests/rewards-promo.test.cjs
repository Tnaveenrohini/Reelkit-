const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { JSDOM } = require('jsdom');
const fromRepo = file => fs.readFileSync(path.resolve(__dirname, '..', file), 'utf8');
const source = fromRepo('public/rewards-promo.js');
const markup = fromRepo('templates/index.html');
const flush = () => new Promise(resolve => setImmediate(resolve));

function open(view, state, { offline = false, seen = false } = {}) {
  const dom = new JSDOM(markup, { url: 'https://www.waverise.in/', runScripts: 'outside-only', pretendToBeVisual: true });
  const w = dom.window, root = w.document.documentElement, fetches = [];
  root.dataset.view = view;
  w.document.getElementById('home2').hidden = view !== 'home';
  if (seen) w.localStorage.setItem('wr_rewards_popup_seen_v1', '1');
  let sequence = 0;
  const timers = new Map();
  w.setTimeout = (fn, ms) => { assert.equal(ms, 2400); timers.set(++sequence, fn); return sequence; };
  w.clearTimeout = id => timers.delete(id);
  function tick() {
    for (const [id, fn] of [...timers]) { timers.delete(id); fn(); }
  }
  w.fetch = async (url, options) => {
    fetches.push({ url, credentials: options.credentials });
    if (offline) throw new Error('Unavailable');
    return { ok: true, json: async () => state };
  };
  w.eval(source);
  return { w, root, fetches, tick, popup: w.document.getElementById('wr-rewards-popup'), promo: w.document.getElementById('wr-rewards-promo') };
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

test('popup waits for typing, then shows once without taking focus and closes with Escape', async () => {
  const { w, root, promo, popup, tick } = open('home', { available: true, active: true });
  try {
    await flush();
    assert.equal(popup.hidden, true);
    const input = w.document.createElement('input');
    w.document.body.append(input);
    input.focus();
    assert.equal(w.document.activeElement, input);
    tick();
    assert.equal(popup.hidden, true);
    input.blur();
    tick();
    assert.equal(popup.hidden, false);
    assert.equal(popup.querySelector('a').hash, '#rewards');
    assert.equal(popup.querySelector('a').target, '');
    assert.equal(w.document.activeElement, w.document.body);
    assert.equal(w.localStorage.getItem('wr_rewards_popup_seen_v1'), '1');
    popup.querySelector('button').focus();
    w.dispatchEvent(new w.KeyboardEvent('keydown', {key: 'Escape'}));
    assert.equal(popup.hidden, true);
    assert.equal(w.document.activeElement, promo.querySelector('a'));
    root.dataset.view = 'guide';
    w.dispatchEvent(new w.Event('wr-route'));
    root.dataset.view = 'home';
    w.dispatchEvent(new w.Event('wr-route'));
    tick();
    assert.equal(popup.hidden, true);
    assert.equal(promo.hidden, false);
  } finally { w.close(); }
});

test('previously seen popup stays closed on a new page load and does not hide the banner', async () => {
  const { w, promo, popup, tick } = open('home', { available: true, active: true }, {seen: true});
  try {
    await flush();
    tick();
    assert.equal(popup.hidden, true);
    assert.equal(promo.hidden, false);
  } finally { w.close(); }
});

test('popup opens only during an active event, and leaving Home cancels a pending popup', async () => {
  const inactive = open('home', { available: true, active: false });
  const active = open('home', { available: true, active: true });
  try {
    await flush();
    active.root.dataset.view = 'guide';
    active.w.dispatchEvent(new active.w.Event('wr-route'));
    active.tick();
    inactive.tick();
    assert.equal(active.popup.hidden, true);
    assert.equal(inactive.popup.hidden, true);
    assert.equal(active.w.localStorage.getItem('wr_rewards_popup_seen_v1'), null);
  } finally { inactive.w.close(); active.w.close(); }
});

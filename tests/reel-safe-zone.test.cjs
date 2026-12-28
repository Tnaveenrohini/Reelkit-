const assert = require('node:assert/strict');
const { readFileSync } = require('node:fs');
const { join } = require('node:path');
const test = require('node:test');
const { JSDOM } = require('jsdom');

const read = (path) => readFileSync(join(__dirname, '..', path), 'utf8');
const template = read('templates/reel-safe-zone.html');
const script = read('public/reel-safe-zone.js');
const fixtures = (lang = 'en') => {
  const dom = new JSDOM(template.replace('{{LANG}}', lang), { runScripts: 'outside-only', url: 'https://www.waverise.in/reel-safe-zone' });
  const { document, URL, Event } = dom.window;
  const get = (id) => document.getElementById('rs-' + id);
  const calls = { created: [], revoked: [] };
  URL.createObjectURL = (file) => {
    calls.created.push(file);
    return 'blob:https://www.waverise.in/' + calls.created.length;
  };
  URL.revokeObjectURL = (url) => calls.revoked.push(url);
  let captionRect = { left: 60, right: 120, top: 105, bottom: 140 };
  get('caption').getBoundingClientRect = () => captionRect;
  get('guide').getBoundingClientRect = () => ({ left: 20, right: 180, top: 20, bottom: 230 });
  dom.window.eval(script);
  return { dom, get, calls, setCaptionRect: (rect) => { captionRect = rect; }, emit: (id, ev) => get(id).dispatchEvent(new Event(ev)), use: (name, type) => {
    const f = new dom.window.File(['test'], name, { type });
    Object.defineProperty(get('file'), 'files', { value: [f], configurable: true });
    get('file').dispatchEvent(new Event('change'));
    return f;
  } };
};

test('adjusts preview geometry and reports caption overlap without interpreting user HTML', () => {
  const { dom, get, setCaptionRect, emit } = fixtures();
  try {
    assert.match(get('status').textContent, /inside/);
    setCaptionRect({left: 10, right: 120, top: 25, bottom: 50});
    get('top').value = '35';
    emit('top', 'input');
    assert.equal(get('frame').style.getPropertyValue('--top'), '35%');
    assert.equal(get('top').getAttribute('aria-valuetext'), '35%');
    assert.match(get('status').textContent, /crosses/);
    get('text').value = '<b>test</b>';
    emit('text', 'input');
    assert.equal(get('caption').textContent, '<b>test</b>');
    assert.equal(get('caption').children.length, 0);
    get('reset').click();
    assert.equal(get('top').value, '10');
    assert.equal(get('frame').style.getPropertyValue('--top'), '10%');
    get('text').value = '';
    emit('text', 'input');
    assert.equal(get('caption').hidden, true);
    assert.match(get('status').textContent, /hidden/);
  } finally { dom.window.close(); }
});

test('shows local image only after it loads, then revokes URLs on replace and reset', () => {
  const { dom, get, calls, use, emit } = fixtures();
  try {
    const f = use('portrait.png', 'image/png');
    assert.equal(calls.created[0], f);
    assert.equal(get('image').hidden, true);
    assert.equal(get('image').src, 'blob:https://www.waverise.in/1');
    emit('image', 'load');
    assert.equal(get('demo').hidden, true);
    assert.equal(get('image').hidden, false);
    use('another.webp', '');
    assert.deepEqual(calls.revoked, ['blob:https://www.waverise.in/1']);
    get('use-sample').click();
    assert.equal(get('image').hidden, true);
    assert.equal(get('demo').hidden, false);
    assert.deepEqual(calls.revoked, ['blob:https://www.waverise.in/1', 'blob:https://www.waverise.in/2']);
    use('bad.exe', 'application/octet-stream');
    assert.equal(calls.created.length, 2);
    assert.equal(get('file-message').dataset.error, 'true');
  } finally { dom.window.close(); }
});

test('loads video metadata, updates seek, and recovers from decoder error using Telugu messages', () => {
  const { dom, get, calls, use, emit } = fixtures('te');
  try {
    const video = get('video');
    video.pause = () => {};
    video.load = () => {};
    Object.defineProperties(video, { duration: { value: 12 }, videoWidth: { value: 1080 }, videoHeight: { value: 1920 } });
    assert.match(get('text').value, /క్యాప్షన్/);
    use('portrait.webm', 'video/webm');
    emit('video', 'loadedmetadata');
    assert.equal(get('video-tools').hidden, false);
    assert.equal(get('seek').max, '12');
    get('seek').value = '6';
    emit('seek', 'input');
    assert.equal(video.currentTime, 6);
    assert.match(get('file-message').textContent, /ఫైల్ సిద్ధం/);
    emit('video', 'error');
    assert.equal(get('video-tools').hidden, true);
    assert.equal(get('demo').hidden, false);
    assert.match(get('file-message').textContent, /తెరవలేకపోయాం/);
    assert.deepEqual(calls.revoked, ['blob:https://www.waverise.in/1']);
  } finally { dom.window.close(); }
});

test('each margin and position slider has an associated label and updates its display', () => {
  const {dom, get, emit} = fixtures();
  try {
    for (const name of ['top', 'bottom', 'left', 'right', 'x', 'y']) {
      assert.equal(get(name).labels.length, 1);
      const value = get(name).parentElement.querySelector('.rs-value');
      assert.equal(value.getAttribute('aria-hidden'), 'true');
      get(name).value = 20;
      emit(name, 'input');
      assert.equal(value.textContent, '20%');
      assert.equal(get(name).getAttribute('aria-valuetext'), '20%');
    }
  } finally { dom.window.close(); }
});

test('shows playback/seek timestamps, one-second nudges and resets timing when replacing a clip', () => {
  const { dom, get, emit, use } = fixtures();
  try {
    const video = get('video');
    video.pause = () => {};
    video.load = () => {};
    Object.defineProperty(video, 'duration', { value: 62.5, configurable: true });
    assert.equal(get('back').disabled, true);
    use('clip.mp4', 'video/mp4');
    emit('video', 'loadedmetadata');
    assert.equal(get('back').disabled, false);
    assert.equal(get('forward').disabled, false);
    assert.equal(get('time').textContent, '0:00.0 / 1:02.5');
    assert.equal(get('seek').getAttribute('aria-valuetext'), '0:00.0 of 1:02.5');
    get('back').click();
    assert.equal(video.currentTime, 0);
    get('seek').value = '12.3';
    emit('seek', 'input');
    assert.equal(get('time').textContent, '0:12.3 / 1:02.5');
    get('forward').click();
    assert.equal(video.currentTime, 13.3);
    get('back').click();
    assert.equal(video.currentTime, 12.3);
    video.currentTime = 62.1;
    emit('video', 'timeupdate');
    assert.equal(get('seek').value, '62.1');
    get('forward').click();
    assert.equal(video.currentTime, 62.5);
    assert.equal(get('time').textContent, '1:02.5 / 1:02.5');
    get('use-sample').click();
    assert.equal(get('back').disabled, true);
    assert.equal(get('forward').disabled, true);
    assert.equal(get('time').textContent, '0:00.0 / 0:00.0');
  } finally { dom.window.close(); }
});

test('unknown video duration keeps seeks disabled until duration is finite, with Telugu time labels', () => {
  const { dom, get, emit, use } = fixtures('te');
  try {
    const video = get('video');
    video.pause = () => {};
    video.load = () => {};
    Object.defineProperty(video, 'duration', { value: Infinity, configurable: true });
    use('clip.webm', 'video/webm');
    emit('video', 'loadedmetadata');
    assert.equal(get('seek').disabled, true);
    assert.equal(get('forward').disabled, true);
    Object.defineProperty(video, 'duration', { value: 3661.3, configurable: true });
    emit('video', 'durationchange');
    assert.equal(get('seek').disabled, false);
    video.currentTime = 3600.5;
    emit('video', 'timeupdate');
    assert.equal(get('time').textContent, '1:00:00.5 / 1:01:01.3');
    assert.equal(get('seek').getAttribute('aria-valuetext'), 'మొత్తం 1:01:01.3 లో 1:00:00.5');
    emit('video', 'error');
    assert.equal(get('forward').disabled, true);
    assert.equal(get('time').textContent, '0:00.0 / 0:00.0');
  } finally { dom.window.close(); }
});

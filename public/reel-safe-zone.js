(() => {
  'use strict';
  const byId = (id) => document.getElementById('rs-' + id);
  if (!byId('frame')) return;
  const te = document.documentElement.lang === 'te';
  const tr = (en, tel) => te ? tel : en;
  const preview = byId('frame');
  const guide = byId('guide');
  const caption = byId('caption');
  const captionText = byId('text');
  const sample = byId('demo');
  const image = byId('image');
  const video = byId('video');
  const file = byId('file');
  const message = byId('file-message');
  const status = byId('status');
  const videoTools = byId('video-tools');
  const playButton = byId('play');
  const seek = byId('seek');
  const settings = ['top', 'bottom', 'left', 'right', 'x', 'y'];
  const sampleText = tr('Your caption here', 'మీ క్యాప్షన్ ఇక్కడ');
  let objectUrl = null;
  let active = null;

  function checkCaption() {
    const shown = !caption.hidden;
    const c = caption.getBoundingClientRect();
    const g = guide.getBoundingClientRect();
    const outside = shown && (c.left < g.left || c.right > g.right || c.top < g.top || c.bottom > g.bottom);
    caption.dataset.outside = status.dataset.outside = String(outside);
    const next = !shown ? tr('Caption hidden. Type text to test one.', 'క్యాప్షన్ కనిపించడం లేదు. పరీక్షించడానికి టెక్స్ట్ రాయండి.')
      : outside ? tr('Caption crosses the dashed guide.', 'క్యాప్షన్ సేఫ్ జోన్ గీత దాటుతోంది.')
      : tr('Caption is inside the dashed guide.', 'క్యాప్షన్ సేఫ్ జోన్ గీతల మధ్య ఉంది.');
    if (status.textContent !== next) status.textContent = next;
  }

  function updateGuide() {
    for (const name of settings) {
      const input = byId(name);
      const value = input.value + '%';
      preview.style.setProperty('--' + name, value);
      const output = input.parentElement.querySelector('.rs-value');
      if (output) output.textContent = value;
      input.setAttribute('aria-valuetext', value);
    }
    caption.textContent = captionText.value.trim();
    caption.hidden = !caption.textContent;
    checkCaption();
  }

  function showMessage(text = '', error = false) {
    message.dataset.error = String(error);
    message.hidden = !text;
    message.textContent = text;
  }

  function updatePlayButton() {
    playButton.textContent = video.paused ? tr('Play', 'ప్లే') : tr('Pause', 'పాజ్');
  }

  function closeMedia() {
    const wasVideo = active === video;
    active = null;
    if (wasVideo) {
      video.pause();
      video.removeAttribute('src');
      video.load();
    }
    image.removeAttribute('src');
    if (objectUrl) URL.revokeObjectURL(objectUrl);
    objectUrl = null;
    image.hidden = video.hidden = videoTools.hidden = true;
    sample.hidden = false;
    seek.disabled = true;
    seek.max = seek.value = '0';
  }

  function mediaError() {
    closeMedia();
    file.value = '';
    showMessage(tr('This file could not be opened. Try a JPG, PNG, WebP, MP4, or WebM supported by your browser.', 'ఈ ఫైల్ తెరవలేకపోయాం. మీ బ్రౌజర్‌లో సపోర్ట్ ఉన్న JPG, PNG, WebP, MP4 లేదా WebM ఫైల్ వాడండి.'), true);
  }

  function geometryMessage(width, height) {
    if (!width || !height || Math.abs(width / height - 9 / 16) < 0.025) {
      showMessage(tr('File ready. It stays on your device.', 'ఫైల్ సిద్ధం. అది మీ డివైస్‌లోనే ఉంటుంది.'));
    } else {
      showMessage(tr('This file is not 9:16. It fits inside the preview without cropping, so you may see blank space.', 'ఈ ఫైల్ 9:16లో లేదు. ఫ్రేమ్‌లో కట్ కాకుండా చూపిస్తాం కాబట్టి కొంత ఖాళీ కనిపించవచ్చు.'));
    }
  }

  function kind(selected) {
    if (selected.type.startsWith('image/')) return image;
    if (selected.type.startsWith('video/')) return video;
    if (selected.type && selected.type !== 'application/octet-stream') return null;
    if (/\.(avif|bmp|gif|heic|heif|jpe?g|png|webp)$/i.test(selected.name)) return image;
    if (/\.(m4v|mov|mp4|ogv|webm)$/i.test(selected.name)) return video;
    return null;
  }

  file.addEventListener('change', () => {
    const selected = file.files[0];
    if (!selected) return;
    closeMedia();
    active = kind(selected);
    if (!active || !selected.size) {
      mediaError();
      return;
    }
    showMessage(tr('Opening locally…', 'ఈ డివైస్‌లో ఫైల్ తెరుస్తున్నాం…'));
    try {
      objectUrl = URL.createObjectURL(selected);
      active.src = objectUrl;
    } catch {
      mediaError();
    }
  });
  byId('use-sample').addEventListener('click', () => {
    closeMedia();
    file.value = '';
    showMessage(tr('Sample preview restored.', 'నమూనా ప్రివ్యూ మళ్లీ చూపిస్తున్నాం.'));
  });
  byId('reset').addEventListener('click', () => {
    for (const name of settings) byId(name).value = byId(name).defaultValue;
    updateGuide();
  });
  image.addEventListener('load', () => {
    if (active !== image) return;
    sample.hidden = true;
    image.hidden = false;
    geometryMessage(image.naturalWidth, image.naturalHeight);
  });
  video.addEventListener('loadedmetadata', () => {
    if (active !== video) return;
    sample.hidden = true;
    video.hidden = videoTools.hidden = false;
    geometryMessage(video.videoWidth, video.videoHeight);
    if (Number.isFinite(video.duration) && video.duration > 0) {
      seek.max = String(video.duration);
      seek.disabled = false;
    }
    updatePlayButton();
  });
  for (const media of [image, video]) {
    media.addEventListener('error', () => { if (active === media) mediaError(); });
  }
  playButton.addEventListener('click', () => {
    if (active !== video) return;
    if (video.paused) {
      video.play().catch(() => {
        if (active === video) showMessage(tr('Playback was not available. Try seeking or choose another video.', 'వీడియో ప్లే కాలేదు. స్లైడర్ జరపండి లేదా వేరే వీడియో ఎంచుకోండి.'), true);
      });
    } else {
      video.pause();
    }
  });
  for (const event of ['play', 'pause', 'ended']) video.addEventListener(event, updatePlayButton);
  video.addEventListener('timeupdate', () => {
    if (active === video && !seek.disabled) seek.value = String(video.currentTime);
  });
  seek.addEventListener('input', () => {
    if (active === video && !seek.disabled) video.currentTime = Number(seek.value);
  });
  for (const name of settings) byId(name).addEventListener('input', updateGuide);
  captionText.addEventListener('input', updateGuide);
  if (typeof ResizeObserver !== 'undefined') new ResizeObserver(checkCaption).observe(preview);
  window.addEventListener('resize', checkCaption);
  window.addEventListener('pagehide', (event) => { if (!event.persisted) closeMedia(); });
  captionText.value = sampleText;
  updateGuide();
})();

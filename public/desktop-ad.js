/* Keep the fixed-width sponsor unit off phones and out of tool workflows. */
(() => {
  const slot = document.getElementById('wr-desktop-ad');
  if (!slot || !window.matchMedia) return;
  const desktop = matchMedia('(min-width: 1024px) and (hover: hover) and (pointer: fine)');
  let frame;
  const sync = () => {
    const home = /^\/(?:te\/?|hi\/?|ta\/?)?$/.test(location.pathname);
    if (!desktop.matches || !home) {
      if (frame) frame.remove();
      frame = null;
      slot.hidden = true;
      return;
    }
    if (frame) return;
    frame = document.createElement('iframe');
    frame.title = slot.firstElementChild.textContent;
    frame.setAttribute('sandbox', 'allow-scripts');
    frame.referrerPolicy = 'strict-origin';
    frame.setAttribute('loading', 'lazy');
    frame.style.cssText = 'display:block;width:100%;height:90px;border:0';
    frame.src = slot.dataset.src;
    slot.append(frame);
    slot.hidden = false;
  };
  if (desktop.addEventListener) desktop.addEventListener('change', sync);
  else if (desktop.addListener) desktop.addListener(sync);
  addEventListener('wr-route', sync);
  addEventListener('popstate', sync);
  sync();
})();

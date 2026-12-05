/* A first-party homepage promo. Use the server's active event flag, not browser time. */
(() => {
  const banner = document.getElementById('wr-rewards-promo');
  if (!banner) return;
  const root = document.documentElement;
  const seenKey = 'wr_rewards_popup_seen_v1';
  const closeCopy = {en: 'Close rewards popup', te: 'రివార్డ్స్ పాపప్ మూసివేయండి',
    hi: 'रिवॉर्ड पॉपअप बंद करें', ta: 'வெகுமதிகள் பாப்அப்பை மூடுங்கள்'};
  const popup = document.createElement('aside');
  popup.id = 'wr-rewards-popup';
  popup.className = 'wr-rewards-popup';
  popup.hidden = true;
  popup.setAttribute('aria-labelledby', 'wr-rewards-popup-title');
  const title = document.createElement('h2');
  title.id = 'wr-rewards-popup-title';
  const desc = document.createElement('p');
  const link = document.createElement('a');
  link.href = banner.querySelector('a').getAttribute('href');
  const close = document.createElement('button');
  close.type = 'button';
  close.className = 'wr-popup-close';
  close.textContent = '×';
  popup.append(title, desc, link, close);
  document.body.append(popup);

  const copy = {
    en: ['WaveRise Creator Rewards', 'Upload your next favorite.', 'Share original ringtones or wallpapers. Approved uploads earn points.', 'View rewards'],
    te: ['WaveRise క్రియేటర్ రివార్డ్స్', 'మీ సొంత క్రియేషన్‌ని షేర్ చేయండి.', 'మీ సొంత రింగ్‌టోన్స్ లేదా వాల్‌పేపర్స్ అప్‌లోడ్ చేయండి. ఆమోదించిన అప్‌లోడ్‌లకు పాయింట్లు వస్తాయి.', 'రివార్డ్స్ చూడండి'],
    hi: ['WaveRise क्रिएटर रिवॉर्ड्स', 'अपनी नई रचना शेयर करें।', 'अपनी बनाई रिंगटोन या वॉलपेपर अपलोड करें। मंज़ूर किए गए अपलोड पर पॉइंट मिलते हैं।', 'रिवॉर्ड्स देखें'],
    ta: ['WaveRise படைப்பாளர் வெகுமதிகள்', 'உங்கள் புதிய படைப்பைப் பகிருங்கள்.', 'நீங்கள் உருவாக்கிய ரிங்டோன் அல்லது வால்பேப்பரைப் பதிவேற்றுங்கள். அங்கீகரிக்கப்பட்ட பதிவுகளுக்குப் புள்ளிகள் கிடைக்கும்.', 'வெகுமதிகளைப் பாருங்கள்'],
  };
  function localize() {
    const strings = copy[document.documentElement.lang] || copy.en;
    banner.querySelectorAll('[data-reward-copy]').forEach(el => { el.textContent = strings[Number(el.dataset.rewardCopy)]; });
    title.textContent = strings[0];
    desc.textContent = strings[2];
    link.textContent = strings[3];
    close.setAttribute('aria-label', closeCopy[root.lang] || closeCopy.en);
  }
  let timer = 0;
  let shown = false;
  function closePopup(restoreFocus = false) {
    clearTimeout(timer);
    timer = 0;
    const hadFocus = popup.contains(document.activeElement);
    popup.hidden = true;
    if (restoreFocus && hadFocus && !banner.hidden) banner.querySelector('a').focus({preventScroll: true});
  }
  function alreadySeen() {
    try { return window.localStorage.getItem(seenKey) === '1'; }
    catch { return true; } // With storage blocked, only show the inline banner.
  }
  function queuePopup() {
    if (timer || shown || alreadySeen() || !active || root.dataset.view !== 'home' || document.hidden) return;
    timer = window.setTimeout(() => {
      timer = 0;
      if (!active || root.dataset.view !== 'home' || document.hidden || alreadySeen()) return;
      if (root.classList.contains('wr-lock') || document.body.classList.contains('sheet-open') ||
          document.activeElement?.matches('input, textarea, select, [contenteditable=true]')) {
        queuePopup(); // Wait for the intro, open menus or typing to finish.
        return;
      }
      try { window.localStorage.setItem(seenKey, '1'); }
      catch { return; }
      shown = true;
      popup.hidden = false;
    }, 2400);
  }
  close.addEventListener('click', () => closePopup(true));
  link.addEventListener('click', () => closePopup());
  window.addEventListener('keydown', event => {
    if (event.key === 'Escape' && !popup.hidden) closePopup(true);
  });
  window.addEventListener('storage', event => {
    if (event.key === seenKey && event.newValue === '1') closePopup();
  });
  document.addEventListener('visibilitychange', () => {
    if (document.hidden && timer) closePopup();
    else if (!document.hidden) queuePopup();
  });

  let checked = false;
  let active = false;
  let pending = false;
  function showOnHome() {
    const onHome = document.documentElement.dataset.view === 'home';
    banner.hidden = !onHome || !active;
    if (banner.hidden) closePopup();
    else queuePopup();
    return onHome;
  }
  async function refresh() {
    if (!showOnHome() || checked || pending) return;
    pending = true;
    try {
      const response = await fetch('/api/c/rewards?summary=true', {credentials: 'omit', cache: 'no-store'});
      if (!response.ok) return;
      const summary = await response.json();
      active = summary.available === true && summary.active === true;
      checked = true;
    } catch { /* Hide this optional promo when the event status is unavailable. */ }
    finally {
      pending = false;
      showOnHome();
    }
  }
  window.addEventListener('wr-route', refresh);
  window.addEventListener('wr-lang', localize);
  window.addEventListener('pageshow', event => {
    if (!event.persisted) return;
    checked = false;
    active = false;
    refresh();
  });
  localize();
  refresh();
})();

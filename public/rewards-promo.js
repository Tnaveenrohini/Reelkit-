/* A first-party homepage promo. Use the server's active event flag, not browser time. */
(() => {
  const banner = document.getElementById('wr-rewards-promo');
  if (!banner) return;
  const copy = {
    en: ['WaveRise Creator Rewards', 'Upload your next favorite.', 'Share original ringtones or wallpapers. Approved uploads earn points.', 'View rewards'],
    te: ['WaveRise క్రియేటర్ రివార్డ్స్', 'మీ సొంత క్రియేషన్‌ని షేర్ చేయండి.', 'మీ సొంత రింగ్‌టోన్స్ లేదా వాల్‌పేపర్స్ అప్‌లోడ్ చేయండి. ఆమోదించిన అప్‌లోడ్‌లకు పాయింట్లు వస్తాయి.', 'రివార్డ్స్ చూడండి'],
    hi: ['WaveRise क्रिएटर रिवॉर्ड्स', 'अपनी नई रचना शेयर करें।', 'अपनी बनाई रिंगटोन या वॉलपेपर अपलोड करें। मंज़ूर किए गए अपलोड पर पॉइंट मिलते हैं।', 'रिवॉर्ड्स देखें'],
    ta: ['WaveRise படைப்பாளர் வெகுமதிகள்', 'உங்கள் புதிய படைப்பைப் பகிருங்கள்.', 'நீங்கள் உருவாக்கிய ரிங்டோன் அல்லது வால்பேப்பரைப் பதிவேற்றுங்கள். அங்கீகரிக்கப்பட்ட பதிவுகளுக்குப் புள்ளிகள் கிடைக்கும்.', 'வெகுமதிகளைப் பாருங்கள்'],
  };
  function localize() {
    const strings = copy[document.documentElement.lang] || copy.en;
    banner.querySelectorAll('[data-reward-copy]').forEach(el => { el.textContent = strings[Number(el.dataset.rewardCopy)]; });
  }
  let checked = false;
  let active = false;
  let pending = false;
  function showOnHome() {
    const onHome = document.documentElement.dataset.view === 'home';
    banner.hidden = !onHome || !active;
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

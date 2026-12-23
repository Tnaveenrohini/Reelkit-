(() => {
  'use strict';
  const root = document.querySelector('#wr-launch');
  if (!root) return;
  const key = 'wr_quick_tools_v1';
  const cards = [...root.querySelectorAll('.wl-card')];
  const byId = new Map(cards.map(card => [card.dataset.id, card]));
  const buttons = [...root.querySelectorAll('.wl-filters button')];
  const field = root.querySelector('input');
  const status = root.querySelector('.wl-status');
  const recent = root.querySelector('.wl-recent');
  const clear = root.querySelector('.wl-clear');
  const strings = [...root.querySelectorAll('[data-wl]')];
  const english = Object.fromEntries(strings.map(el => [el.dataset.wl, el.textContent]));
  const defaults = cards.map(el => [el.querySelector('b').textContent, el.querySelector('small').textContent]);
  defaults.forEach(([name, desc], i) => { cards[i].dataset.english = name + ' ' + desc; });
  const copy = {
    te: ['త్వరగా మొదలుపెట్టండి','మీకు కావాల్సిన టూల్','నేరుగా పని మొదలుపెట్టండి. ఖాతా అవసరం లేదు.', 'టూల్స్ వెతకండి','ముఖ్యమైనవి','ఫోటోలు, ఫారాలు','వీడియో','ఆడియో','ఏ టూల్ దొరకలేదు. మరో పదం ప్రయత్నించండి.','ఇటీవల తెరిచినవి','తొలగించు'],
    hi: ['जल्दी शुरू करें','अपना टूल ढूँढें','सीधे काम शुरू करें। खाते की ज़रूरत नहीं।','टूल खोजें','चुने हुए','फ़ोटो और फ़ॉर्म','वीडियो','ऑडियो','कोई टूल नहीं मिला। दूसरा शब्द आज़माएँ।','हाल में खोले गए','हटाएँ'],
    ta: ['விரைவாகத் தொடங்குங்கள்','உங்கள் கருவியைக் கண்டறியுங்கள்','நேரடியாகத் தொடங்குங்கள். கணக்கு தேவையில்லை.','கருவிகளைத் தேடுங்கள்','சிறந்தவை','படங்கள், படிவங்கள்','வீடியோ','ஆடியோ','கருவி கிடைக்கவில்லை. வேறொரு சொல்லை முயலுங்கள்.','சமீபத்தில் திறந்தவை','அழி']
  };
  const labels = {
    te: [['ఫోటో MB నుంచి KB','ఫారం కోసం ఫోటో సైజు తగ్గించండి'],['మోషన్ స్టూడియో','టెక్స్ట్, ఫోటోలు, క్లిప్‌లను యానిమేట్ చేయండి'],['పాస్‌పోర్ట్ ఫోటో','ఫారాల కోసం ఫోటో సిద్ధం చేయండి'],['రీల్ సేఫ్ జోన్','క్యాప్షన్ ఎక్కడ సరిపోతుందో చూడండి'],['బీట్ మేకర్','బీట్ తయారు చేసి WAV గా సేవ్ చేయండి'],['ఫోటోల నుంచి PDF','ఫోటోలన్నీ ఒకే PDF లో పెట్టండి'],['వీడియో ట్రిమ్మర్','కావాల్సిన భాగాన్ని మాత్రమే ఉంచండి'],['వీడియో నుంచి MP3','వీడియోలోని ఆడియో సేవ్ చేయండి']],
    hi: [['फ़ोटो MB से KB','फ़ॉर्म के लिए फ़ोटो का आकार घटाएँ'],['मोशन स्टूडियो','टेक्स्ट, फ़ोटो और क्लिप ऐनिमेट करें'],['पासपोर्ट फ़ोटो','फ़ॉर्म के लिए फ़ोटो तैयार करें'],['रील सेफ़ ज़ोन','कैप्शन की जगह जाँचें'],['बीट मेकर','बीट बनाएँ और WAV में सेव करें'],['फ़ोटो से PDF','कई फ़ोटो एक PDF में रखें'],['वीडियो ट्रिमर','वीडियो का ज़रूरी हिस्सा रखें'],['वीडियो से MP3','वीडियो का ऑडियो सेव करें']],
    ta: [['படம் MB முதல் KB','படிவத்துக்காகப் படத்தின் அளவைக் குறையுங்கள்'],['மோஷன் ஸ்டுடியோ','உரை, படம், வீடியோவை அசைவூட்டுங்கள்'],['பாஸ்போர்ட் படம்','படிவத்துக்கான படத்தைத் தயாரியுங்கள்'],['ரீல் பாதுகாப்புப் பகுதி','தலைப்புக்கான இடத்தைச் சரிபாருங்கள்'],['பீட் மேக்கர்','பீட் உருவாக்கி WAV ஆகச் சேமியுங்கள்'],['படங்கள் முதல் PDF','பல படங்களை ஒரு PDF இல் சேருங்கள்'],['வீடியோ டிரிம்மர்','தேவையான பகுதியை மட்டும் வையுங்கள்'],['வீடியோ முதல் MP3','வீடியோவின் ஒலியைச் சேமியுங்கள்']]
  };
  const baseIds = ['kb','motion','passport','safe','music','pdf','trim','mp3'];
  const extraLabels = {
    te: {'thumbnail-maker':['థంబ్‌నెయిల్ & రీల్ కవర్','మీ వీడియో కవర్‌ను తయారు చేయండి'],'pdf-splitter':['PDF పేజీలు విడదీయండి','పేజీలు ఎంపిక చేసి క్రమం మార్చండి']},
    hi: {'thumbnail-maker':['थंबनेल और रील कवर','अपने वीडियो का कवर बनाएँ'],'pdf-splitter':['PDF पेज अलग करें','पेज चुनें और क्रम बदलें']},
    ta: {'thumbnail-maker':['தம்ப்நெயில் மற்றும் ரீல் கவர்','வீடியோவுக்கான கவர் உருவாக்குங்கள்'],'pdf-splitter':['PDF பக்கங்களைப் பிரி','பக்கங்களைத் தேர்ந்தெடுத்து வரிசை மாற்றுங்கள்']}
  };
  const placeholders = {te:'PDF, 50 KB లేదా వీడియో',hi:'जैसे PDF, 50 KB या वीडियो',ta:'PDF, 50 KB அல்லது வீடியோ'};
  const normalize = value => value.normalize('NFC').toLowerCase().replace(/[^\p{L}\p{M}\p{N}]+/gu, ' ').trim();
  let category = 'all';
  function readRecents() {
    try {
      const data = JSON.parse(localStorage.getItem(key) || '[]');
      return Array.isArray(data) ? [...new Set(data.filter(id => byId.has(id)))].slice(0,3) : [];
    } catch { return []; }
  }
  function showRecents() {
    recent.querySelectorAll('a').forEach(el => el.remove());
    const ids = readRecents();
    recent.hidden = !ids.length;
    for (const id of ids) {
      const card = byId.get(id);
      if (card.dataset.unavailable) continue;
      const a = document.createElement('a');
      a.href = card.getAttribute('href');
      a.dataset.id = id;
      a.textContent = card.querySelector('b').textContent;
      recent.insertBefore(a, clear);
    }
    recent.hidden = !recent.querySelector('a');
  }
  function showCards() {
    const terms = normalize(field.value).split(' ').filter(Boolean);
    let count = 0;
    for (const card of cards) {
      const haystack = normalize(card.textContent + ' ' + card.dataset.english + ' ' + card.dataset.terms);
      const inCategory = category === 'all' ? (terms.length > 0 || card.hasAttribute('data-pick')) : card.dataset.kind === category;
      card.hidden = Boolean(card.dataset.unavailable) || !inCategory || !terms.every(term => haystack.includes(term));
      if (!card.hidden) count++;
    }
    status.hidden = count > 0;
  }
  function language() {
    const lang = document.documentElement.lang;
    strings.forEach((el,i) => { el.textContent = copy[lang]?.[i] ?? english[el.dataset.wl]; });
    field.placeholder = placeholders[lang] ?? 'Try PDF, 50 KB or keyframes';
    const group = root.querySelector('.wl-filters');
    group.setAttribute('aria-label', {te:'టూల్ విభాగాలు',hi:'टूल श्रेणियाँ',ta:'கருவி வகைகள்'}[lang] ?? 'Tool categories');
    cards.forEach((card,i) => {
      const [name, desc] = extraLabels[lang]?.[card.dataset.id] ?? labels[lang]?.[baseIds.indexOf(card.dataset.id)] ?? defaults[i];
      card.querySelector('b').textContent = name;
      card.querySelector('small').textContent = desc;
    });
    showCards();
    showRecents();
  }
  // Keep managed tool visibility in sync with the existing page navigation.
  function syncTools() {
    for (const card of cards) {
      if (card.getAttribute('aria-disabled') === 'true') card.dataset.unavailable = '1';
      else delete card.dataset.unavailable;
    }
    showCards();
    showRecents();
  }
  field.closest('label').hidden = false;
  root.querySelector('.wl-filters').hidden = false;
  buttons.forEach(button => button.addEventListener('click', () => {
    category = button.dataset.kind;
    buttons.forEach(other => other.setAttribute('aria-pressed', String(other === button)));
    showCards();
  }));
  field.addEventListener('input', showCards);
  field.addEventListener('keydown', event => {
    if (event.key === 'Escape' && field.value) { field.value = ''; showCards(); }
  });
  root.addEventListener('click', event => {
    const link = event.target.closest('a[data-id]');
    if (!link || !byId.has(link.dataset.id)) return;
    const id = link.dataset.id;
    try { localStorage.setItem(key, JSON.stringify([id, ...readRecents().filter(x => x !== id)].slice(0,3))); } catch {}
  });
  clear.addEventListener('click', () => {
    try { localStorage.removeItem(key); } catch {}
    field.focus();
    showRecents();
  });
  new MutationObserver(syncTools).observe(root, {subtree:true, attributes:true, attributeFilter:['aria-disabled']});
  window.addEventListener('wr-lang', language);
  window.addEventListener('pageshow', syncTools);
  window.addEventListener('wr-route', syncTools);
  document.addEventListener('visibilitychange', () => { if (!document.hidden) syncTools(); });
  language();
  syncTools();
})();

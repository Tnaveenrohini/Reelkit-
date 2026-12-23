/* ============ Mini Wavi · floating chat bubble on every WaveRise page ============
   Uses Wavi's existing backend: window.wrHelp.reply() on the main site (local answers + /api/help),
   or POST /api/help directly on pages without it. No new endpoint, nothing sent anywhere else.
   Never covers ads: when an ad slot is under the bubble, the bubble fades away until it isn't. */
(() => {
  if (window.__miniWavi || !document.body) return;
  window.__miniWavi = true;

  const T = {
    en: { tip: 'Ask Wavi', sub: 'Online · replies in seconds', hi: "Hi! I'm Mini Wavi. Ask me anything about WaveRise tools.",
      ph: 'Ask Wavi…', send: 'Send', close: 'Close chat', open: 'Open Mini Wavi chat', full: 'Open full chat',
      unsure: "I'm not sure about that one. Try asking another way, or send us a message on the [Contact page](/contact).",
      busy: 'Wavi is busy right now. Please try again in a minute.', note: "Automatic answers. Don't share private details.",
      s: ['Photo under 50 KB', 'Download a Reel', 'Make a passport photo'] },
    te: { tip: 'Wavi ని అడగండి', sub: 'ఆన్‌లైన్ · వెంటనే సమాధానం', hi: 'నమస్తే! నేను Mini Wavi. WaveRise టూల్స్ గురించి ఏదైనా అడగండి.',
      ph: 'Wavi ని అడగండి…', send: 'పంపండి', close: 'చాట్ మూసివేయండి', open: 'Mini Wavi చాట్ తెరవండి', full: 'పూర్తి చాట్ తెరవండి',
      unsure: 'దీని గురించి నాకు సరిగ్గా తెలియదు. వేరేలా అడిగి చూడండి, లేదా [Contact పేజీ](/contact)లో మాకు మెసేజ్ పంపండి.',
      busy: 'Wavi ఇప్పుడు బిజీగా ఉంది. ఒక నిమిషం తర్వాత మళ్లీ ప్రయత్నించండి.', note: 'ఆటోమేటిక్ సమాధానాలు. వ్యక్తిగత వివరాలు పంపవద్దు.',
      s: ['ఫోటోని 50 KB లోపు చేయడం', 'Reel డౌన్‌లోడ్ చేయడం', 'పాస్‌పోర్ట్ ఫోటో చేయడం'] },
    hi: { tip: 'Wavi से पूछें', sub: 'ऑनलाइन · तुरंत जवाब', hi: 'नमस्ते! मैं Mini Wavi हूँ। WaveRise टूल्स के बारे में कुछ भी पूछें।',
      ph: 'Wavi से पूछें…', send: 'भेजें', close: 'चैट बंद करें', open: 'Mini Wavi चैट खोलें', full: 'पूरी चैट खोलें',
      unsure: 'इसके बारे में मुझे पक्का नहीं पता। दूसरे तरीके से पूछें, या [Contact पेज](/contact) पर हमें संदेश भेजें।',
      busy: 'Wavi अभी व्यस्त है। एक मिनट बाद फिर कोशिश करें।', note: 'अपने-आप जवाब। निजी जानकारी न भेजें।',
      s: ['फ़ोटो 50 KB से कम करें', 'Reel डाउनलोड करें', 'पासपोर्ट फ़ोटो बनाएं'] },
    ta: { tip: 'Wavi-யிடம் கேளுங்கள்', sub: 'ஆன்லைன் · உடனே பதில்', hi: 'வணக்கம்! நான் Mini Wavi. WaveRise கருவிகள் பற்றி எதையும் கேளுங்கள்.',
      ph: 'Wavi-யிடம் கேளுங்கள்…', send: 'அனுப்பு', close: 'சாட்டை மூடு', open: 'Mini Wavi சாட்டைத் திற', full: 'முழு சாட்டைத் திற',
      unsure: 'இதைப் பற்றி எனக்குச் சரியாகத் தெரியவில்லை. வேறு விதமாகக் கேளுங்கள், அல்லது [Contact பக்கத்தில்](/contact) எங்களுக்குச் செய்தி அனுப்புங்கள்.',
      busy: 'Wavi இப்போது பிஸியாக உள்ளது. ஒரு நிமிடம் கழித்து மீண்டும் முயலுங்கள்.', note: 'தானியங்கி பதில்கள். தனிப்பட்ட விவரங்களைப் பகிர வேண்டாம்.',
      s: ['புகைப்படத்தை 50 KB-க்குள் குறைக்க', 'Reel பதிவிறக்க', 'பாஸ்போர்ட் புகைப்படம் செய்ய'] }
  };
  const getLang = () => {
    let l = window.WR_LANG;
    try { l = l || localStorage.getItem('rk_lang'); } catch {}
    l = l || (navigator.language || 'en').slice(0, 2);
    return T[l] ? l : 'en';
  };
  let lang = getLang();
  const L = k => T[lang][k] || T.en[k];

  const SVG = 'http://www.w3.org/2000/svg';
  const icon = d => {
    const s = document.createElementNS(SVG, 'svg');
    s.setAttribute('viewBox', '0 0 24 24'); s.setAttribute('aria-hidden', 'true');
    for (const p of d) { const e = document.createElementNS(SVG, 'path'); e.setAttribute('d', p); s.append(e); }
    return s;
  };
  const WAVE = ['M3 14c3-6 6-6 9 0s6 6 9 0'];
  const h = (tag, attrs = {}, ...kids) => {
    const e = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs)) {
      if (k === 'on') for (const [ev, fn] of Object.entries(v)) e.addEventListener(ev, fn);
      else if (v !== null && v !== undefined && v !== false) e.setAttribute(k, v === true ? '' : v);
    }
    for (const c of kids) if (c !== null && c !== undefined && c !== false) e.append(c);
    return e;
  };

  /* Wavi answers use **bold**, [text](/path) links and "-" lists. Only same-site paths become links. */
  const safePath = u => /^\/(?!\/)[\w\-\/?=&%.#]*$/.test(u);
  const inline = line => {
    const out = [], re = /\*\*([^*]+)\*\*|\[([^\]]+)\]\(([^)\s]+)\)/g;
    let i = 0, m;
    while ((m = re.exec(line))) {
      if (m.index > i) out.push(line.slice(i, m.index));
      if (m[1]) out.push(h('b', {}, m[1]));
      else out.push(safePath(m[3]) ? h('a', { href: m[3] }, m[2]) : m[2]);
      i = re.lastIndex;
    }
    if (i < line.length) out.push(line.slice(i));
    return out;
  };
  const rich = t => {
    const box = document.createDocumentFragment();
    let list = null;
    for (const raw of String(t).split('\n')) {
      const line = raw.trim();
      if (!line) { list = null; continue; }
      const li = line.match(/^(?:[-•*]|\d+[.)])\s+(.*)$/);
      if (li) {
        if (!list) { list = h(/^\d/.test(line) ? 'ol' : 'ul'); box.append(list); }
        list.append(h('li', {}, ...inline(li[1])));
      } else { list = null; box.append(h('p', {}, ...inline(line))); }
    }
    return box;
  };

  /* tool shortcuts Wavi suggests (keys like "reduce") → the tool's own page and heading */
  let SEO = null;
  try { const el = document.getElementById('wr-seo'); SEO = el ? JSON.parse(el.textContent) : null; } catch { SEO = null; }
  const toolChips = keys => {
    if (!SEO || !Array.isArray(keys)) return null;
    const ok = [...new Set(keys)].filter(k => typeof k === 'string' && SEO[k] && SEO[k].h && (k === 'home' || SEO[k].s)).slice(0, 3);
    if (!ok.length) return null;
    return h('div', { class: 'mwv-chips' }, ...ok.map(k => h('a', { class: 'mwv-chip', href: k === 'home' ? '/' : '/' + SEO[k].s }, SEO[k].h)));
  };

  /* ---- build ---- */
  const live = () => h('i', { class: 'mwv-live', 'aria-hidden': 'true' });
  const tip = h('span', { class: 'mwv-tip', hidden: true });
  const fab = h('button', { type: 'button', class: 'mwv-fab', 'aria-haspopup': 'dialog', 'aria-expanded': 'false', 'aria-controls': 'mwv-panel' }, icon(WAVE), live());
  const log = h('div', { class: 'mwv-log', 'aria-live': 'polite' });
  const inp = h('input', { class: 'mwv-in', maxlength: '500', enterkeyhint: 'send', autocomplete: 'off' });
  const send = h('button', { type: 'submit', class: 'mwv-send' }, icon(['M21 3L10 14M21 3l-7 18-4-7-7-4z']));
  const form = h('form', { class: 'mwv-form', autocomplete: 'off' }, inp, send);
  const sub = h('small');
  const ttl = h('b', { id: 'mwv-title' }, 'Mini Wavi');
  const full = h('a', { class: 'mwv-x', href: '/chat' }, icon(['M14 4h6v6', 'M20 4l-7 7', 'M10 20H4v-6', 'M4 20l7-7']));
  const x = h('button', { type: 'button', class: 'mwv-x' }, icon(['M6 6l12 12', 'M18 6L6 18']));
  const note = h('p', { class: 'mwv-note' });
  const panel = h('div', { class: 'mwv-panel', id: 'mwv-panel', role: 'dialog', 'aria-labelledby': 'mwv-title', hidden: true },
    h('div', { class: 'mwv-head' }, h('span', { class: 'mwv-av' }, icon(WAVE), live()), h('div', { class: 'mwv-tt' }, ttl, sub), full, x),
    log, form, note);
  const root = h('div', { class: 'mwv', id: 'mini-wavi' }, tip, fab, panel);
  document.body.append(root);

  const paint = () => {
    tip.textContent = L('tip'); sub.textContent = L('sub'); note.textContent = L('note');
    inp.placeholder = L('ph'); inp.setAttribute('aria-label', L('ph'));
    send.setAttribute('aria-label', L('send')); x.setAttribute('aria-label', L('close'));
    full.setAttribute('aria-label', L('full')); full.title = L('full'); fab.setAttribute('aria-label', L('open'));
  };
  paint();

  /* ---- chat ---- */
  const KEY = 'wr_mini_wavi';
  let hist = [];
  try { hist = JSON.parse(sessionStorage.getItem(KEY) || '[]'); if (!Array.isArray(hist)) hist = []; } catch { hist = []; }
  const save = () => { try { sessionStorage.setItem(KEY, JSON.stringify(hist.slice(-30))); } catch {} };
  const scroll = el => { log.scrollTop = log.scrollHeight; if (el && el.scrollIntoView) el.scrollIntoView({ block: 'nearest' }); };
  const bot = (t, go = [], rec = true) => {
    const b = h('div', { class: 'mwv-m mwv-bot' }, rich(t), toolChips(go));
    log.append(b); if (rec) { hist.push({ t, go }); save(); } scroll(b); return b;
  };
  const me = (t, rec = true) => {
    const b = h('p', { class: 'mwv-m mwv-me' }, t);
    log.append(b); if (rec) { hist.push({ t, me: 1 }); save(); } scroll(b);
  };
  const suggestions = () => h('div', { class: 'mwv-chips' },
    ...L('s').map(s => h('button', { type: 'button', class: 'mwv-chip', on: { click: () => ask(s) } }, s)));
  const greet = () => {
    log.replaceChildren();
    bot(L('hi'), [], false);
    if (hist.length) for (const m of hist) m.me ? me(m.t, false) : bot(m.t, m.go || [], false);
    else log.append(suggestions());
  };

  async function fetchAnswer(q, hh) {
    const help = window.wrHelp;
    if (help && typeof help.reply === 'function') {
      const r = await help.reply(q, hh);            // Wavi's own engine: local answers, then /api/help
      return r ? { answer: r[0], go: r[1] || [] } : null;
    }
    const r = await fetch('/api/help', { method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ q, lang, hist: hh }) });
    let j = {};
    try { j = await r.json(); } catch {}
    if (j.busy || r.status === 429) return { busy: true };
    return j.answer ? { answer: j.answer, go: j.go || [] } : null;
  }
  let busy = false;
  async function ask(q) {
    q = String(q || '').trim().slice(0, 500);
    if (!q || busy) return;
    busy = true; send.disabled = true;
    const sugg = log.querySelector(':scope > .mwv-chips'); if (sugg) sugg.remove();
    const hh = hist.slice(-6).map(m => ({ t: m.t, me: m.me ? 1 : 0 }));
    me(q);
    const dots = h('div', { class: 'mwv-m mwv-bot', 'aria-label': '…' }, h('span', { class: 'mwv-dots' }, h('i'), h('i'), h('i')));
    log.append(dots); scroll(dots);
    let res = null;
    try { res = await fetchAnswer(q, hh); } catch { res = null; }
    dots.remove();
    if (res && res.busy) bot(L('busy'), [], false);
    else if (res && res.answer) bot(res.answer, res.go);
    else bot(L('unsure'), [], false);
    busy = false; send.disabled = false;
  }
  form.addEventListener('submit', e => { e.preventDefault(); const q = inp.value; inp.value = ''; ask(q); });

  /* ---- open / close ---- */
  let lastFocus = null;
  const open = () => {
    if (root.classList.contains('open')) return;
    if (!log.children.length) greet();
    lastFocus = document.activeElement;
    root.classList.add('open'); panel.hidden = false; fab.setAttribute('aria-expanded', 'true'); tip.hidden = true;
    try { localStorage.setItem('wr_mini_seen', '1'); } catch {}
    scroll(); setTimeout(() => inp.focus(), 60);
  };
  const close = () => {
    if (!root.classList.contains('open')) return;
    root.classList.remove('open'); panel.hidden = true; fab.setAttribute('aria-expanded', 'false');
    if (lastFocus && lastFocus.focus && document.contains(lastFocus)) lastFocus.focus(); else fab.focus();
    place();
  };
  fab.addEventListener('click', open);
  x.addEventListener('click', close);
  panel.addEventListener('click', e => { const a = e.target.closest && e.target.closest('a[href^="/"]'); if (a) close(); });
  addEventListener('keydown', e => { if (e.key === 'Escape' && root.classList.contains('open')) close(); });
  window.wrMiniWavi = { open, close, ask };

  /* first visit: a short "Ask Wavi" hint next to the bubble for a few seconds */
  let seen = '1';
  try { seen = localStorage.getItem('wr_mini_seen'); } catch {}
  if (!seen) { tip.hidden = false; setTimeout(() => { tip.hidden = true; }, 6000); }

  /* ---- placement: not on the Wavi chat page, above the footer, never over an ad ---- */
  const AD = '.adanchor:not([hidden]),ins.adsbygoogle,#wr-desktop-ad:not([hidden]),iframe[id^="aswift"],[data-ad-slot]';
  const onChatPage = () => /^\/(?:te\/|hi\/|ta\/)?chat\/?$/i.test(location.pathname);
  let raf = 0;
  function place() {
    raf = 0;
    if (onChatPage()) { close(); root.setAttribute('data-off', ''); return; }
    root.removeAttribute('data-off');
    // sit above the floating quick-menu bar (#bnav), so Home/Tools/Chat/Me stay tappable
    const nav = document.getElementById('bnav');
    let base = 0;
    if (nav && getComputedStyle(nav).display !== 'none') {
      const r = nav.getBoundingClientRect();
      if (r.height && r.top < innerHeight) base = innerHeight - r.top + 12;
    }
    // and ride above the footer once it scrolls into view, so footer links stay tappable
    const foot = document.querySelector('footer');
    let lift = 0;
    if (foot) { const top = foot.getBoundingClientRect().top; if (top < innerHeight) lift = innerHeight - top + 12; }
    const isOpen = root.classList.contains('open');
    root.style.setProperty('--mwv-b', Math.round(isOpen ? base : Math.max(base, lift)) + 'px');
    if (isOpen) { root.classList.remove('away'); return; }
    // fade the bubble out while an ad (or a tall footer) is under it
    let away = lift - base > innerHeight * 0.45;
    if (!away) {
      const b = root.getBoundingClientRect(), pad = 8;   // the bubble's spot, unscaled
      for (const ad of document.querySelectorAll(AD)) {
        const r = ad.getBoundingClientRect();
        if (r.width && r.height && r.left < b.right + pad && r.right > b.left - pad && r.top < b.bottom + pad && r.bottom > b.top - pad) { away = true; break; }
      }
    }
    root.classList.toggle('away', away);
  }
  const queue = () => { if (!raf) raf = requestAnimationFrame(place); };
  addEventListener('scroll', queue, { passive: true });
  addEventListener('resize', queue);
  addEventListener('popstate', queue);
  addEventListener('wr-route', queue);
  addEventListener('wr-lang', () => { lang = getLang(); paint(); });
  setInterval(queue, 1500);   // ads load late and the site changes pages without reloading
  place();
})();

(() => {
  'use strict';
  const MAX_BYTES = 40 * 1024 * 1024;
  const MAX_PAGES = 200;
  const allPages = count => Array.from({ length: count }, (_, i) => i + 1);
  function parseRange(value, count) {
    if (!Number.isSafeInteger(count) || count < 1 || count > MAX_PAGES) throw new Error('Open a valid PDF first.');
    const text = String(value).trim();
    if (!text || text.length > 3000) throw new Error('Enter a page range, for example 2-4, 1.');
    const pages = [];
    const seen = new Set();
    for (const part of text.split(',')) {
      const match = part.trim().match(/^(\d+)(?:\s*-\s*(\d+))?$/);
      if (!match) throw new Error('Use page numbers and ranges separated by commas, such as 1, 3-5.');
      const start = Number(match[1]), end = Number(match[2] || match[1]);
      if (!Number.isSafeInteger(start) || !Number.isSafeInteger(end) || start < 1 || end < start || end > count) throw new Error('Use ascending ranges between 1 and ' + count + '.');
      for (let i = start; i <= end; i++) {
        if (seen.has(i)) throw new Error('Page ' + i + ' is listed twice. Each page may appear once.');
        seen.add(i);
        pages.push(i);
      }
    }
    return pages;
  }
  function movePage(pages, index, delta) {
    const other = index + delta;
    if (!Number.isInteger(index) || ![-1, 1].includes(delta) || index < 0 || index >= pages.length || other < 0 || other >= pages.length) return pages.slice();
    const out = pages.slice();
    [out[index], out[other]] = [out[other], out[index]];
    return out;
  }
  async function extract(lib, source, order) {
    const count = source.getPageCount();
    if (!Array.isArray(order) || !order.length || order.some(p => !Number.isInteger(p) || p < 1 || p > count) || new Set(order).size !== order.length) throw new Error('Select at least one valid page.');
    const pdf = await lib.PDFDocument.create();
    const copied = await pdf.copyPages(source, order.map(p => p - 1));
    copied.forEach(page => pdf.addPage(page));
    return pdf.save({useObjectStreams:true});
  }
  if (typeof module !== 'undefined' && module.exports) module.exports = {parseRange, movePage, extract, allPages, MAX_BYTES, MAX_PAGES};
  if (typeof document === 'undefined') return;
  const get = id => document.getElementById('ps-' + id);
  if (!get('file')) return;
  const file = get('file'), sample = get('sample'), clear = get('clear'), range = get('range'), apply = get('apply'), all = get('all'), list = get('pages'), output = get('export'), status = get('status');
  let source = null, fileName = '', order = [], busy = false;
  let downloadUrl = null;
  const notify = (message, error = false) => {
    status.textContent = message;
    status.dataset.error = String(error);
  };
  function readableBytes(size) { return size < 1024 * 1024 ? Math.max(1, Math.round(size / 1024)) + ' KB' : (size / 1024 / 1024).toFixed(1) + ' MB'; }
  function setBusy(value) {
    busy = value;
    file.disabled = sample.disabled = clear.disabled = busy;
    render();
  }
  function render(focusPage, focusAction) {
    const loaded = Boolean(source);
    get('meta').hidden = clear.hidden = !loaded;
    range.disabled = apply.disabled = all.disabled = busy || !loaded;
    output.disabled = busy || !loaded || !order.length;
    get('count').textContent = order.length + ' page' + (order.length === 1 ? '' : 's') + ' selected' + (loaded ? ' / ' + source.getPageCount() : '');
    get('empty').hidden = order.length > 0;
    get('empty').textContent = loaded ? 'No pages selected. Apply a range or reset to all pages.' : 'Load a PDF to see the page order here.';
    const frag = document.createDocumentFragment();
    for (let i = 0; i < order.length; i++) {
      const p = order[i];
      const li = document.createElement('li'); li.className = 'ps-page';
      const info = document.createElement('div'); info.className = 'ps-page-info';
      const paper = document.createElement('span'); paper.className = 'ps-paper'; paper.textContent = p; paper.setAttribute('aria-hidden','true');
      const label = document.createElement('div');
      const title = document.createElement('strong'); title.textContent = 'Page ' + p;
      const position = document.createElement('div'); position.className = 'ps-page-position'; position.textContent = 'Output #' + (i + 1);
      label.append(title,position);info.append(paper,label);
      const controls = document.createElement('div'); controls.className = 'ps-page-controls';
      for (const [action, symbol, isDisabled] of [['up','↑',i === 0],['down','↓',i === order.length - 1],['remove','Remove',false]]) {
        const btn = document.createElement('button'); btn.type = 'button'; btn.className = action === 'remove' ? 'ps-remove' : 'ps-second'; btn.textContent = symbol;
        btn.dataset.action = action; btn.dataset.page = String(p);
        btn.setAttribute('aria-label', (action === 'remove' ? 'Remove page ' : 'Move page ') + p + (action === 'remove' ? '' : ' ' + action));
        btn.disabled = busy || isDisabled;
        controls.append(btn);
      }
      li.append(info,controls);frag.append(li);
    }
    list.replaceChildren(frag);
    if (focusPage) {
      const buttons = Array.from(list.querySelectorAll('button'));
      const next = buttons.find(b => b.dataset.page === String(focusPage) && b.dataset.action === focusAction && !b.disabled)
        || buttons.find(b => b.dataset.page === String(focusPage) && !b.disabled);
      if (next) next.focus(); else all.focus();
    }
  }
  function reset() {
    source = null; fileName = ''; order = []; file.value = ''; range.value = '';
    get('name').textContent = ''; get('size').textContent = '';
    revokeDownload();
    render();
  }
  function revokeDownload() { if (downloadUrl) { URL.revokeObjectURL(downloadUrl); downloadUrl = null; } }
  function acceptDocument(doc, name, size) {
    const count = doc.getPageCount();
    if (!count || count > MAX_PAGES) throw new Error('Choose a PDF with 1 to ' + MAX_PAGES + ' pages.');
    source = doc; fileName = name; order = allPages(count); range.value = '';
    get('name').textContent = name;
    get('size').textContent = readableBytes(size) + ' · ' + count + ' pages';
    notify('PDF ready. Choose pages or change their order.');
  }
  function lib() {
    if (!window.PDFLib || !window.PDFLib.PDFDocument) throw new Error('PDF tools failed to load. Refresh this page and try again.');
    return window.PDFLib;
  }
  file.addEventListener('change', async () => {
    const f = file.files && file.files[0];
    if (!f || busy) return;
    // A new file never uses stale pages if loading fails.
    reset();
    if (f.size > MAX_BYTES || f.size === 0) { notify('Choose a nonempty PDF under 40 MB.', true); return; }
    if (f.type && f.type !== 'application/pdf' && !/\.pdf$/i.test(f.name)) { notify('Only PDF files are supported.',true); return; }
    setBusy(true); notify('Reading PDF locally…');
    try {
      const bytes = await f.arrayBuffer();
      const doc = await lib().PDFDocument.load(bytes, {ignoreEncryption:false,updateMetadata:false});
      acceptDocument(doc, f.name, f.size);
    } catch (error) {
      notify(/encrypt|password/i.test(String(error)) ? 'This PDF is encrypted. Use an authorized unencrypted copy.' : 'Could not open this PDF. It may be damaged, unsupported or too large; try another file.',true);
      if (/PDF tools failed|1 to 200 pages/.test(String(error))) notify(error.message,true);
    } finally { setBusy(false); }
  });
  sample.addEventListener('click', async () => {
    if (busy) return;
    reset(); setBusy(true); notify('Generating a 5-page sample…');
    try {
      const L = lib(), pdf = await L.PDFDocument.create();
      const font = await pdf.embedFont(L.StandardFonts.HelveticaBold);
      const titles = ['Cover sheet','Application','Receipt','Checklist','Notes'];
      for (let i = 0; i < titles.length; i++) {
        const page = pdf.addPage([595.28,841.89]);
        page.drawRectangle({x:0,y:0,width:595.28,height:841.89,color:L.rgb(.96,.98,1)});
        page.drawRectangle({x:36,y:745,width:523,height:58,color:L.rgb(.10,.26,.41)});
        page.drawText('WaveRise sample - Page ' + (i+1), {x:54,y:766,size:23,font,color:L.rgb(1,1,1)});
        page.drawText(titles[i],{x:54,y:660,size:32,font,color:L.rgb(.10,.26,.41)});
        page.drawText('Original practice document. No personal data.',{x:54,y:610,size:14,font,color:L.rgb(.18,.26,.35)});
      }
      const bytes = await pdf.save();
      acceptDocument(await L.PDFDocument.load(bytes,{updateMetadata:false}), 'WaveRise-sample.pdf', bytes.length);
    } catch (error) { notify(error.message || 'Could not create the sample PDF.', true); }
    finally { setBusy(false); }
  });
  clear.addEventListener('click', () => { if (!busy) { reset(); notify('Document cleared. Choose another PDF.'); file.focus(); } });
  function applyRange() {
    if (busy || !source) return;
    try {
      order = parseRange(range.value, source.getPageCount());
      render(); notify('Selected ' + order.length + ' page(s).');
    } catch (error) { notify(error.message,true); }
  }
  apply.addEventListener('click', applyRange);
  range.addEventListener('keydown', e => { if (e.key === 'Enter') { e.preventDefault(); applyRange(); } });
  all.addEventListener('click', () => {
    if (busy || !source) return;
    order = allPages(source.getPageCount()); range.value = ''; render(); notify('Restored all original pages in order.');
  });
  list.addEventListener('click', e => {
    const btn = e.target.closest('button[data-action]');
    if (busy || !btn || btn.disabled || !source || !list.contains(btn)) return;
    const page = Number(btn.dataset.page), index = order.indexOf(page);
    if (index < 0) return;
    if (btn.dataset.action === 'remove') {
      order = order.filter(p => p !== page);
      render(order[Math.min(index,order.length-1)] || page,'remove'); notify('Removed page ' + page + ' from the output.');
    } else {
      order = movePage(order,index,btn.dataset.action === 'up' ? -1 : 1);
      render(page,btn.dataset.action); notify('Moved page ' + page + ' to position ' + (order.indexOf(page)+1) + '.');
    }
  });
  output.addEventListener('click', async () => {
    if (busy || !source || !order.length) return;
    const selected = order.slice();
    setBusy(true); notify('Creating your new PDF…');
    try {
      const bytes = await extract(lib(), source, selected);
      revokeDownload();
      const url = URL.createObjectURL(new Blob([bytes],{type:'application/pdf'})); downloadUrl = url;
      const anchor = document.createElement('a');
      const stem = fileName.replace(/\.pdf$/i,'').replace(/[^\p{L}\p{N} ._-]+/gu,'_').slice(0,100) || 'WaveRise';
      anchor.download = stem + '-selected.pdf'; anchor.href = url; document.body.append(anchor); anchor.click(); anchor.remove();
      setTimeout(() => { if (downloadUrl === url) revokeDownload(); }, 60000);
      notify('Prepared ' + selected.length + '-page PDF (' + readableBytes(bytes.length) + '). Check Downloads for the new file.');
    } catch (error) { notify('Could not create the new PDF. Select fewer pages or try a simpler PDF.',true); }
    finally { setBusy(false); }
  });
  window.addEventListener('pagehide', revokeDownload);
  render();
})();

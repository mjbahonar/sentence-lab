'use strict';
/* Anki view: saved decks, sentence picker, live card preview, build and download (.apkg and/or HTML).
   Needs: shell.js, ui.js, state.js */
const ANKI_TYPES = [
  ['listen', 'Listen', 'headphones', 'Front: Norwegian audio', 'Back: Norwegian and English text', true],
  ['translate', 'Translate', 'edit', 'Front: English text', 'Back: Norwegian text and audio', true],
  ['dictation', 'Dictation', 'mic', 'Front: audio and a typing box', 'Back: your typing compared with the sentence', false],
  ['read', 'Read', 'eye', 'Front: Norwegian text', 'Back: English text and audio', false]
];
const A = {decks: [], cur: null, form: null, q: '', tags: '', lmin: '', lmax: '', status: '', inDeck: '', page: 1, size: 50,
  sel: new Set(), all: false, data: null, pv: null, pvTheme: null};
const akDraft = () => ({id: String(Date.now()), name: '', saved: false, settings: {types: ['listen', 'translate'], order: 'sequential', subdecks: 'none', en_audio: false, formats: ['apkg'], footer: '', footer_front: false}});
const akFilter = () => ({q: A.q, tags: A.tags, lmin: A.lmin, lmax: A.lmax, status: A.status, ...(A.form.saved && A.inDeck ? {anki_deck: A.form.id, anki_in: A.inDeck} : {})});
const akTarget = () => A.all ? {all_matching: true, filter: akFilter()} : {ids: [...A.sel]};
const akCount = () => A.all ? (A.data ? A.data.total : 0) : A.sel.size;
const akEngine = () => ({engine: P.engine === 'browser' ? 'auto' : P.engine, voice: P.voice});
const akRemember = () => { const m = LS.get('ankiDeck', {}); m[S.db] = A.form.saved ? A.form.id : null; LS.set('ankiDeck', m); };

/* Library hands over its selection (ids) or its filter (all matching). */
function openAnki(target) {
  A.sel = new Set(target.ids || []); A.all = !!target.all_matching; A.page = 1;
  if (target.filter) Object.assign(A, {q: target.filter.q || '', tags: target.filter.tags || '', lmin: target.filter.lmin || '', lmax: target.filter.lmax || '', status: target.filter.status || '', inDeck: ''});
  go('anki');
}

async function vAnki() {
  A.decks = (await api('anki/decks')).decks; S.tags = (await api('tags')).tags;
  if (!A.form || A.formDb !== S.db) {
    const last = LS.get('ankiDeck', {})[S.db], d = A.decks.find(x => x.id === last) || A.decks[0];
    A.form = d ? {...d, saved: true, settings: {...akDraft().settings, ...d.settings}} : akDraft(); A.formDb = S.db;
  }
  A.pvTheme = A.pvTheme || document.documentElement.dataset.theme;
  const lv = v => `<option value="">${v}</option>` + [...Array(10)].map((_, i) => `<option value="${i + 1}">${i + 1}</option>`).join('');
  $('#view').innerHTML = `<div class="anki">
    <div class="akcol">
      <section class="card"><div class="row" style="justify-content:space-between;margin-bottom:10px"><h3 style="margin:0">Decks</h3><button class="btn sm" data-act="ak-new">${ic('plus', 15)} New deck</button></div><div id="akDecks" class="decklist"></div></section>
      <section class="card" id="akForm"></section>
    </div>
    <div class="akcol">
      <section class="card"><div class="row" style="justify-content:space-between"><h3 style="margin:0">Sentences</h3><span class="muted" id="akSelInfo"></span></div>
        <div class="toolbar" style="margin:12px 0 8px"><div class="grow">${ic('search', 18)}<input class="input" data-inp="akq" placeholder="Search" value="${esc(A.q)}"></div>
          <select data-chg="akf" data-k="tags"><option value="">All topics</option>${S.tags.map(x => `<option value="${esc(x.tag)}">${esc(x.tag)} (${x.n})</option>`).join('')}</select>
          <label class="row" style="gap:6px">Level<select data-chg="akf" data-k="lmin">${lv('min')}</select>–<select data-chg="akf" data-k="lmax">${lv('max')}</select></label>
          <select data-chg="akf" data-k="status"><option value="">Any status</option><option value="new">New</option><option value="learning">Learning</option><option value="mastered">Mastered</option><option value="missed">Missed</option><option value="starred">Starred</option></select>
          <select data-chg="akf" data-k="inDeck" id="akInDeck"><option value="">In this deck or not</option><option value="no">Not in this deck yet</option><option value="yes">Already in this deck</option></select></div>
        <div id="aprog"></div><div id="akList"></div></section>
      <section class="card"><div class="row" style="justify-content:space-between;margin-bottom:8px"><h3 style="margin:0">Card preview</h3>
        <div class="seg" id="akPvTheme">${[['light', 'Light'], ['dark', 'Dark']].map(t => `<button data-act="ak-pvtheme" data-v="${t[0]}" class="${A.pvTheme === t[0] ? 'on' : ''}">${t[1]}</button>`).join('')}</div></div>
        <p class="hint" id="akPvNote" style="margin-bottom:8px"></p><iframe id="akPreview" title="Card preview" class="akpreview"></iframe></section>
    </div></div>
    <div class="buildbar"><div><b id="akSum">–</b><div class="hint" id="akSumSub"></div></div><span style="flex:1"></span>
      <button class="btn" data-act="ak-save">Save deck</button><button class="btn primary lg" data-act="ak-build" id="akBuild">${ic('cards', 18)} Build</button></div>`;
  $$('[data-chg=akf]').forEach(e => e.value = A[e.dataset.k] ?? '');
  drawDecks(); drawForm(); await loadAk();
}

function drawDecks() {
  $('#akDecks').innerHTML = (A.form.saved ? '' : `<div class="deckitem on"><b>${esc(A.form.name || 'New deck')}</b><small>#${esc(A.form.id)} · not saved yet</small></div>`) +
    (A.decks.map(d => `<button class="deckitem ${A.form.saved && A.form.id === d.id ? 'on' : ''}" data-act="ak-pick" data-id="${d.id}"><b>${esc(d.name)}</b>
      <small>#${d.id} · ${d.items} sentence${d.items === 1 ? '' : 's'}${d.last_export ? ` · exported ${ago(d.last_export)}${d.exports > 1 ? ` (${d.exports}×)` : ''}` : ' · never exported'}</small></button>`).join('') ||
      (A.form.saved ? '' : '<p class="hint" style="margin-top:6px">Saved decks appear here, so you can add to them later.</p>'));
}
function drawForm() {
  const f = A.form, s = f.settings;
  $('#akForm').innerHTML = `<h3>${f.saved ? 'Deck settings' : 'New deck'}</h3><div class="fgrid">
    <label class="f">Deck name<input class="input" id="ak-name" data-inp="akname" value="${esc(f.name)}" placeholder="Norsk::A1"><span class="hint">Use :: for a sub-deck, e.g. Norsk::A1</span></label>
    <label class="f">Deck number (unique id)<span class="row" style="gap:6px;flex-wrap:nowrap"><input class="input" id="ak-id" data-inp="akid" inputmode="numeric" value="${esc(f.id)}" ${f.saved ? 'readonly' : ''}>${f.saved ? '' : `<button class="btn sm" data-act="ak-newid" type="button">New</button>`}</span>
      <span class="hint">${f.saved ? 'Exporting this deck again updates its cards in Anki.' : 'Kept with the deck, so later exports update the same cards.'}</span></label>
    <div class="f"><span class="flabel">Card types <span class="hint">(one or more)</span></span><div class="modes ankitypes">${ANKI_TYPES.map(t => { const on = s.types.includes(t[0]); return `<button type="button" class="mode ${on ? 'on' : ''}" data-act="ak-type" data-v="${t[0]}" aria-pressed="${on}">
      <b>${ic(on ? 'check' : t[2], 18)} ${t[1]}${t[5] ? ' <span class="pill new">Main</span>' : ''}</b><small>${t[3]}<br>${t[4]}</small></button>`; }).join('')}</div></div>
    <div class="row"><span class="flabel">New cards</span><div class="seg">${[['sequential', 'In order'], ['random', 'Random']].map(o => `<button data-act="ak-set" data-k="order" data-v="${o[0]}" class="${s.order === o[0] ? 'on' : ''}">${o[1]}</button>`).join('')}</div></div>
    <div class="row"><span class="flabel">Sub-decks</span><div class="seg">${[['none', 'None'], ['topic', 'By topic'], ['level', 'By level']].map(o => `<button data-act="ak-set" data-k="subdecks" data-v="${o[0]}" class="${s.subdecks === o[0] ? 'on' : ''}">${o[1]}</button>`).join('')}</div></div>
    <div class="row"><span class="flabel">Files</span><label class="switch"><input type="checkbox" data-chg="akfmt" data-v="apkg" ${s.formats.includes('apkg') ? 'checked' : ''}> Anki deck (.apkg)</label><label class="switch"><input type="checkbox" data-chg="akfmt" data-v="html" ${s.formats.includes('html') ? 'checked' : ''}> HTML page with all cards</label></div>
    <label class="switch"><input type="checkbox" data-chg="akset" data-k="en_audio" ${s.en_audio ? 'checked' : ''}> Also add English audio on the back</label>
    <div class="f"><div class="row" style="justify-content:space-between"><span class="flabel">Text at the end of every card</span><button class="btn sm" data-act="ak-link" type="button">${ic('link', 14)} Insert link</button></div>
      <textarea class="input" id="ak-footer" data-inp="akfooter" rows="3" placeholder="For example: Source: [Ordbøkene](https://ordbokene.no)">${esc(s.footer || '')}</textarea>
      <span class="hint">Links: [text](https://…) or paste a web address. New lines are kept. Leave empty for none.</span>
      <label class="switch"><input type="checkbox" data-chg="akset" data-k="footer_front" ${s.footer_front ? 'checked' : ''}> Show it on the front too, not only on the back</label></div>
    ${f.saved ? `<div class="row" style="gap:8px"><button class="btn sm" data-act="ak-copy">Copy as new deck</button><button class="btn sm danger" data-act="ak-del">${ic('trash', 14)} Remove from list</button></div>` : ''}</div>`;
  const inDeck = $('#akInDeck'); if (inDeck) { inDeck.disabled = !f.saved; if (!f.saved) { inDeck.value = ''; A.inDeck = ''; } }
}

async function loadAk() {
  A.data = await api('sentences', {params: {...akFilter(), sort: 'id', dir: 'asc', page: A.page, size: A.size}});
  if (A.page > A.data.pages) { A.page = A.data.pages; return loadAk(); }
  drawAkList(); akRefresh();
}
function drawAkList() {
  const d = A.data, rows = d.rows, allOnPage = rows.length && rows.every(r => A.sel.has(r.id)), n = akCount();
  $('#akSelInfo').textContent = n ? `${n} selected` : 'none selected';
  $('#akList').innerHTML = `<div class="row aksel">${A.all ? `<b>All ${d.total} matching are selected</b><a href="#" data-act="ak-none">Clear</a>`
      : `<a href="#" data-act="ak-all">Select all ${d.total} matching</a>${A.sel.size ? `<a href="#" data-act="ak-none">Clear selection</a>` : ''}`}</div>
    ${rows.length ? `<div class="tblwrap"><table class="tbl aktbl"><thead><tr><th><input type="checkbox" data-chg="ak-page" ${A.all || allOnPage ? 'checked' : ''} aria-label="Select page"></th><th>Norwegian</th><th>English</th><th>Level</th><th title="Norwegian audio saved">Audio</th><th></th></tr></thead><tbody>
    ${rows.map(r => { const on = A.all || A.sel.has(r.id); return `<tr class="${on ? 'sel' : ''} ${A.pv === r.id ? 'pv' : ''}"><td><input type="checkbox" data-chg="ak-sel" data-id="${r.id}" ${on ? 'checked' : ''} aria-label="Select"></td>
      <td class="nor">${esc(r.norwegian)}</td><td class="muted">${esc(r.english)}</td><td>${lvPill(r.level)}</td><td title="${r.audio.no ? 'Audio saved' : 'No audio yet: it is downloaded when you build'}"><i class="adot ${r.audio.no ? 'y' : ''}"></i></td>
      <td><button class="icon-btn sm" data-act="ak-pv" data-id="${r.id}" aria-label="Preview" title="Preview this sentence">${ic('eye', 16)}</button></td></tr>`; }).join('')}</tbody></table></div>
    <div class="pager"><span>${d.total} sentence${d.total === 1 ? '' : 's'} · page ${d.page} of ${d.pages}</span><span class="row"><button class="btn sm" data-act="ak-page" data-v="-1" ${d.page <= 1 ? 'disabled' : ''}>Previous</button><button class="btn sm" data-act="ak-page" data-v="1" ${d.page >= d.pages ? 'disabled' : ''}>Next</button></span></div>`
    : '<div class="empty"><p class="muted">No sentences match these filters.</p></div>'}`;
}

/* summary line and preview, both debounced */
const akRefresh = debounce(async () => {
  const s = A.form.settings, n = akCount();
  $('#akBuild').disabled = !n;
  if (!n) { $('#akSum').textContent = 'Select one or more sentences'; $('#akSumSub').textContent = 'Tick them in the list, or use "Select all matching".'; }
  else {
    try { const c = await api('anki/count', {method: 'POST', body: {...akTarget(), types: s.types, en_audio: s.en_audio, ...akEngine()}});
      const miss = c.missing_no + c.missing_en;
      $('#akSum').textContent = `${c.sentences} sentence${c.sentences === 1 ? '' : 's'} → about ${c.cards} cards`;
      $('#akSumSub').innerHTML = `${esc(A.form.name || 'Unnamed deck')} · ${s.formats.map(f => f === 'apkg' ? 'Anki deck' : 'HTML page').join(' + ')} · ` +
        (miss ? `<span class="warn">${miss} audio file${miss === 1 ? '' : 's'} missing, downloaded when you build</span> <a href="#" data-act="ak-dlaudio">Download now</a>` : '<span class="ok">all audio ready</span>'); } catch (e) { $('#akSum').textContent = e.message; }
  }
  const id = A.pv || (A.sel.size ? [...A.sel][0] : A.data?.rows[0]?.id);
  const fr = $('#akPreview'); if (!fr) return;
  if (!id || !s.types.length) { fr.srcdoc = ''; $('#akPvNote').textContent = s.types.length ? 'No sentence to show.' : 'Choose a card type.'; return; }
  try {
    const r = await api('anki/preview', {method: 'POST', body: {id, types: s.types, en_audio: s.en_audio, footer: s.footer, footer_front: s.footer_front, theme: A.pvTheme, ...akEngine()}});
    const row = A.data.rows.find(x => x.id === id);
    $('#akPvNote').textContent = `Front and back of every card for “${row ? row.norwegian : 'this sentence'}”. Click a play button to listen.`;
    fr.onload = () => { try { fr.style.height = Math.max(240, fr.contentDocument.documentElement.scrollHeight) + 'px'; } catch (e) {} };
    fr.srcdoc = r.html;
  } catch (e) { $('#akPvNote').textContent = e.message; }
}, 300);

function akCollect() {
  const f = A.form, s = f.settings, name = $('#ak-name').value.trim(), id = $('#ak-id').value.trim();
  if (!name) { toast('Give the deck a name.', 'bad'); $('#ak-name').focus(); return null; }
  if (!/^\d+$/.test(id) || +id < 2 || !Number.isSafeInteger(+id)) { toast('The deck number must be a whole number of up to 15 digits.', 'bad'); return null; }
  if (!s.types.length) { toast('Choose at least one card type.', 'bad'); return null; }
  if (!s.formats.length) { toast('Choose at least one file: Anki deck or HTML page.', 'bad'); return null; }
  return {name, deck_id: id, ...s};
}
async function akAfterSave(id) {
  A.decks = (await api('anki/decks')).decks; const d = A.decks.find(x => x.id === String(id));
  if (d) { A.form = {...d, saved: true, settings: {...akDraft().settings, ...d.settings}}; akRemember(); }
  drawDecks(); drawForm();
}

function ankiProgress() {
  const el = document.createElement('div'); el.className = 'overlay';
  el.innerHTML = `<div class="modal" role="dialog" aria-label="Building deck"><div class="mh"><h3>Building deck</h3></div><div class="mb" id="ak-body"></div><div class="mf" id="ak-foot"><button class="btn" data-ak-act="cancel">Cancel</button></div></div>`;
  $('#modal-root').appendChild(el);
  let stop = false;
  const close = () => { stop = true; el.remove(); if (S.view === 'anki') vAnki(); };
  el.addEventListener('click', async e => {
    const b = e.target.closest('[data-ak-act]'); if (!b) return;
    const a = b.dataset.akAct;
    if (a === 'cancel') await api('anki/cancel', {method: 'POST'});
    if (a === 'close') close();
    if (a === 'dl') ankiDownload(b.dataset.kind);
    if (a === 'retry') { await api('anki/build', {method: 'POST', body: A.lastBuild}); stop = false; $('#ak-foot', el).innerHTML = '<button class="btn" data-ak-act="cancel">Cancel</button>'; tick(); }
  });
  const tick = async () => {
    if (stop) return;
    let j; try { j = await api('anki/status'); } catch (err) { toast(err.message, 'bad'); return close(); }
    const body = $('#ak-body', el);
    if (j.running) {
      const p = j.phase === 'pack' ? 100 : pct(j.done, j.total);
      const what = {pack: 'Packing the cards…', retry: 'Trying the missing audio once more…'}[j.phase] || `Checking audio: ${j.done} of ${j.total} sentences${j.downloaded ? ` · ${j.downloaded} downloaded` : ''}`;
      body.innerHTML = `<p>${what}</p>
        <div class="bar" style="margin:12px 0 6px"><i style="width:${p}%"></i></div>${j.failed ? `<p class="hint">${j.failed} audio file${j.failed === 1 ? '' : 's'} failed. ${esc(j.message)}</p>` : ''}`;
      return setTimeout(tick, 600);
    }
    const names = {apkg: 'Anki deck (.apkg)', html: 'HTML page'};
    if (j.error) body.innerHTML = `<p>${esc(j.error === 'Cancelled' ? 'The deck was not built.' : j.error)}</p>`;
    else {
      body.innerHTML = `<div class="row" style="gap:12px;align-items:center;flex-wrap:nowrap"><span class="dot y" style="width:34px;height:34px">${ic('check', 18)}</span><div><b>${esc(j.filename)}</b><p class="muted">${j.cards} cards from ${j.notes} sentences · ${j.audio} audio files</p></div></div>
        ${j.downloaded ? `<p class="hint">${j.downloaded} audio file${j.downloaded === 1 ? ' was' : 's were'} downloaded for this deck.</p>` : ''}
        ${j.missing ? `<div class="akwarn"><b>${j.missing} sentence${j.missing === 1 ? ' has' : 's have'} no audio</b>, so ${j.missing === 1 ? 'its' : 'their'} Listen and Dictation cards were left out.
          <span class="hint">${j.missing_examples.map(esc).join(' · ')}${j.missing > j.missing_examples.length ? ' …' : ''}</span><span class="hint">${esc(j.message)} Check your internet connection or voice setting, then press Try again.</span></div>` : ''}
        ${j.ready.includes('apkg') ? '<p class="hint">Open the .apkg with Anki (double-click it, or File → Import). On a phone, open it in AnkiDroid or AnkiMobile.</p>' : ''}
        ${j.ready.includes('html') ? '<p class="hint">The HTML page works in any browser, even offline: study mode with keyboard keys, a list of all cards, search, print and light or dark theme.</p>' : ''}`;
      ankiDownload(j.ready[0]);
    }
    $('#ak-foot', el).innerHTML = `${j.missing || j.error ? '<button class="btn" data-ak-act="retry">Try again</button>' : ''}${j.error ? '' : j.ready.map(k => `<button class="btn" data-ak-act="dl" data-kind="${k}">${ic('download', 16)} ${names[k]}</button>`).join('')}<button class="btn primary" data-ak-act="close">Close</button>`;
  };
  tick();
}
function ankiDownload(kind) {
  const a = document.createElement('a'); a.href = '/api/anki/file?' + new URLSearchParams({db: S.db || '', kind}); a.download = ''; document.body.appendChild(a); a.click(); a.remove();
}

Object.assign(ACT, {
  'ak-new': () => { A.form = akDraft(); A.inDeck = ''; akRemember(); drawDecks(); drawForm(); $('#ak-name').focus(); akRefresh(); },
  'ak-pick': b => { const d = A.decks.find(x => x.id === b.dataset.id); A.form = {...d, saved: true, settings: {...akDraft().settings, ...d.settings}}; akRemember(); drawDecks(); drawForm(); loadAk(); },
  'ak-copy': () => { A.form = {...A.form, id: String(Date.now()), name: A.form.name + ' (copy)', saved: false, settings: {...A.form.settings}}; drawDecks(); drawForm(); loadAk(); },
  'ak-del': async () => { if (!await confirmBox('Remove deck from the list', `“${esc(A.form.name)}” and the record of which sentences were exported to it are removed here. Your sentences and the deck inside Anki stay as they are.`, 'Remove', true)) return;
    await api(`anki/decks/${A.form.id}/delete`, {method: 'POST'}); A.form = null; vAnki(); },
  'ak-newid': () => { $('#ak-id').value = String(Date.now()); A.form.id = $('#ak-id').value; },
  'ak-type': b => { const t = A.form.settings.types, k = b.dataset.v; A.form.settings.types = t.includes(k) ? t.filter(x => x !== k) : ANKI_TYPES.map(x => x[0]).filter(x => x === k || t.includes(x)); drawForm(); akRefresh(); },
  'ak-set': b => { A.form.settings[b.dataset.k] = b.dataset.v; drawForm(); akRefresh(); },
  'ak-pvtheme': b => { A.pvTheme = b.dataset.v; $$('#akPvTheme button').forEach(x => x.classList.toggle('on', x === b)); akRefresh(); },
  'ak-pv': b => { A.pv = +b.dataset.id; drawAkList(); akRefresh(); },
  'ak-all': () => { A.all = true; drawAkList(); akRefresh(); },
  'ak-none': () => { A.all = false; A.sel.clear(); drawAkList(); akRefresh(); },
  'ak-page': b => { A.page += +b.dataset.v; loadAk(); },
  'ak-link': async () => {
    const r = await modal({title: 'Insert link', body: `<label class="f">Text to show<input class="input" id="lk-t" placeholder="Ordbøkene"></label><label class="f">Web address<input class="input" id="lk-u" placeholder="https://ordbokene.no"></label>`,
      actions: [{label: 'Cancel', value: null}, {label: 'Insert', cls: 'primary', collect: el => { let u = $('#lk-u', el).value.trim(); const t = $('#lk-t', el).value.trim().replace(/[\[\]]/g, '');
        if (!u) { toast('Write the web address.', 'bad'); return false; } if (!/^(https?:\/\/|mailto:)/i.test(u)) u = 'https://' + u; return t ? `[${t}](${u})` : u; }}]});
    if (!r) return;
    const ta = $('#ak-footer'), at = ta.selectionStart ?? ta.value.length;
    ta.value = ta.value.slice(0, at) + r + ta.value.slice(ta.selectionEnd ?? at); ta.focus();
    A.form.settings.footer = ta.value; akRefresh();
  },
  'ak-dlaudio': async () => {
    const ids = A.all ? (await api('bulk', {method: 'POST', body: {action: 'ids', ...akTarget()}})).ids : [...A.sel];
    const r = await api('audio/generate', {method: 'POST', body: {ids, langs: A.form.settings.en_audio ? ['no', 'en'] : ['no'], ...akEngine()}});
    if (!r.total) return toast('All audio is already saved.', 'ok');
    toast(`Downloading ${r.total} audio file${r.total === 1 ? '' : 's'}…`);
    await pollAudio(); if (S.view === 'anki') loadAk();
  },
  'ak-save': async () => { const r = akCollect(); if (!r) return; const s = await api('anki/decks', {method: 'POST', body: r}); toast('Deck saved', 'ok'); await akAfterSave(s.id); },
  'ak-build': async () => {
    const r = akCollect(); if (!r) return;
    if (!akCount()) return toast('Select one or more sentences first.', 'bad');
    A.lastBuild = {...r, ...akTarget(), ...akEngine()};
    await api('anki/build', {method: 'POST', body: A.lastBuild});
    await akAfterSave(r.deck_id); ankiProgress();
  }
});
INP.akq = el => { A.q = el.value; A.page = 1; A.all = false; loadAk(); };
INP.akid = el => { if (!A.form.saved) { A.form.id = el.value.trim(); drawDecks(); } };
INP.akfooter = el => { A.form.settings.footer = el.value; akRefresh(); };
INP.akname = el => { A.form.name = el.value; if (!A.form.saved) drawDecks(); akRefresh(); };
Object.assign(CHG, {
  akf: el => { A[el.dataset.k] = el.value; A.page = 1; A.all = false; loadAk(); },
  akset: el => { A.form.settings[el.dataset.k] = el.checked; akRefresh(); },
  akfmt: el => { const f = A.form.settings.formats.filter(x => x !== el.dataset.v); if (el.checked) f.push(el.dataset.v); A.form.settings.formats = ['apkg', 'html'].filter(x => f.includes(x)); akRefresh(); },
  'ak-sel': el => { const id = +el.dataset.id; if (A.all) { A.all = false; A.data.rows.forEach(r => A.sel.add(r.id)); } el.checked ? A.sel.add(id) : A.sel.delete(id); drawAkList(); akRefresh(); },
  'ak-page': el => { if (A.all) { A.all = false; A.sel.clear(); } A.data.rows.forEach(r => el.checked ? A.sel.add(r.id) : A.sel.delete(r.id)); drawAkList(); akRefresh(); }
});

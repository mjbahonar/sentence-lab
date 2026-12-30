'use strict';
/* Anki view: saved decks, sentence picker, live card preview, build and download (.apkg and/or HTML).
   Needs: shell.js, ui.js, state.js */
const ANKI_TYPES = [
  ['listen', 'Listen', 'headphones', 'Front: {t} audio', 'Back: {t} and {s} text', true],
  ['translate', 'Translate', 'edit', 'Front: {s} text', 'Back: {t} text and audio', true],
  ['dictation', 'Dictation', 'keyboard', 'Front: audio and a typing box', 'Back: your typing compared with the sentence', false],
  ['read', 'Read', 'eye', 'Front: {t} text', 'Back: {s} text and audio', false]
];
/* card types this database can make: without translations only Listen and Dictation */
const akTypes = () => ANKI_TYPES.filter(t => LX.s || !needsTranslation(t[0]));
const AK_DEFAULTS = {types: ['listen', 'translate'], order: 'sequential', subdecks: 'none', en_audio: false, formats: ['apkg'], footer: '', footer_front: false};
const A = {decks: [], form: null, q: '', tags: [], tag_mode: 'any', lmin: '', lmax: '', status: '', inDeck: '', page: 1, size: 50,
  sel: new Set(), all: false, data: null, pv: null, pvTheme: null, saveTimer: null, saving: null};
const akFilter = () => ({q: A.q, ...topicParams(A), lmin: A.lmin, lmax: A.lmax, status: A.status, ...(A.form && A.inDeck ? {anki_deck: A.form.id, anki_in: A.inDeck} : {})});
const akTarget = () => A.all ? {all_matching: true, filter: akFilter()} : {ids: [...A.sel]};
const akCount = () => A.all ? (A.data ? A.data.total : 0) : A.sel.size;
const akEngine = audioEngine;
const akRemember = () => { const m = LS.get('ankiDeck', {}); m[S.db] = A.form ? A.form.id : null; LS.set('ankiDeck', m); };
const akFit = s => { if (LX.s) return s; const types = s.types.filter(k => !needsTranslation(k)); return {...s, types: types.length ? types : ['listen'], en_audio: false}; };
const akOpen = d => { A.form = d ? {id: d.id, name: d.name, settings: akFit({...AK_DEFAULTS, ...d.settings})} : null; A.formDb = S.db; akRemember(); };
const akBody = () => ({name: A.form.name, deck_id: A.form.id, ...A.form.settings});

/* Library hands over its selection (ids) or its filter (all matching). */
async function openAnki(target) {
  const f = target.filter;
  if (f && (f.anki_deck || f.audio)) target = {ids: (await api('bulk', {method: 'POST', body: {action: 'ids', ...target}})).ids, filter: {...f, anki_deck: '', audio: ''}};   /* filters this page does not have: hand over the sentences themselves */
  A.sel = new Set(target.ids || []); A.all = !!target.all_matching; A.page = 1;
  if (f) Object.assign(A, {q: f.q || '', tags: f.tags ? f.tags.split(',') : [], tag_mode: f.tag_mode || 'any', lmin: f.lmin || '', lmax: f.lmax || '', status: f.status || '', inDeck: ''});
  go('anki');
}

async function vAnki() {
  const here = onPage('anki'); if (!here()) return;
  await akSaveNow();
  const [dk, t] = await Promise.all([api('anki/decks'), api('tags')]); if (!here()) return; A.decks = dk.decks; S.tags = t.tags;
  if (!A.form || A.formDb !== S.db || !A.decks.find(d => d.id === A.form.id)) {
    const last = LS.get('ankiDeck', {})[S.db];
    akOpen(A.decks.find(x => x.id === last) || A.decks[0]);
  }
  A.pvTheme = A.pvTheme || document.documentElement.dataset.theme;
  const lv = v => `<option value="">${v}</option>` + [...Array(10)].map((_, i) => `<option value="${i + 1}">${i + 1}</option>`).join('');
  const newDeck = `<button class="btn sm primary" data-act="ak-new">${ic('plus', 15)} New deck</button>`;
  const work = `<section class="card"><div class="row" style="justify-content:space-between"><h3 style="margin:0">Sentences</h3><span class="muted" id="akSelInfo"></span></div>
        <div class="toolbar" style="margin:12px 0 8px"><div class="grow">${ic('search', 18)}<input class="input" data-inp="akq" placeholder="Search" value="${esc(A.q)}"></div>
          <label class="row" style="gap:6px">Level<select data-chg="akf" data-k="lmin">${lv('min')}</select>–<select data-chg="akf" data-k="lmax">${lv('max')}</select></label>
          <select data-chg="akf" data-k="status"><option value="">Any status</option><option value="new">New</option><option value="learning">Learning</option><option value="mastered">Mastered</option><option value="due">Due</option><option value="missed">Missed</option><option value="starred">Starred</option></select>
          <select data-chg="akf" data-k="inDeck" id="akInDeck"><option value="">In this deck or not</option><option value="no">Not in this deck yet</option><option value="yes">Already in this deck</option></select></div>
        <details class="tpbox" ${A.tags.length ? 'open' : ''}><summary>Topics <span id="akTopicSum" class="muted"></span></summary>${topicPicker('anki')}</details>
        <div id="akList"></div></section>
      <section class="card"><div class="row" style="justify-content:space-between;margin-bottom:8px"><h3 style="margin:0">Card preview</h3>
        <div class="seg" id="akPvTheme">${[['light', 'Light'], ['dark', 'Dark']].map(t => `<button data-act="ak-pvtheme" data-v="${t[0]}" class="${A.pvTheme === t[0] ? 'on' : ''}">${t[1]}</button>`).join('')}</div></div>
        <p class="hint" id="akPvNote" style="margin-bottom:8px"></p><iframe id="akPreview" title="Card preview" class="akpreview"></iframe></section>`;
  const build = `<div class="buildbar"><div><b id="akSum">–</b><div class="hint" id="akSumSub"></div></div><span style="flex:1"></span>
      <button class="btn primary lg" data-act="ak-build" id="akBuild">${ic('cards', 18)} Build</button></div>`;
  $('#view').innerHTML = cols(fold('a-decks', 'Your decks', '<div id="akDecks" class="decklist"></div>', {extra: newDeck}) + fold('a-form', 'Deck settings', '<div id="akForm"></div>'), work + build);
  $$('[data-chg=akf]').forEach(e => e.value = A[e.dataset.k] ?? '');
  drawDecks(); drawForm(); await loadAk();
}

const AK_NAME_HINT = 'Use :: for a sub-deck, e.g. Spanish::A1. Renaming here makes a new deck in Anki on the next import, so rename it in Anki too.';
const AK_TONES = {listen: 'var(--fjord)', translate: 'var(--rorbu)', dictation: 'var(--amber)', read: 'var(--birch)'};
function drawDecks() {
  const box = $('#akDecks'); if (!box) return;
  box.innerHTML = A.decks.length ? A.decks.map(d => {
    const on = A.form && A.form.id === d.id, s = on ? A.form.settings : {...AK_DEFAULTS, ...d.settings}, name = on ? A.form.name : d.name;
    return `<button class="deckitem ${on ? 'on' : ''}" data-act="ak-pick" data-id="${d.id}">
      <span class="dk-top"><span class="dk-ic">${ic('cards', 18)}</span><b class="dk-name">${esc(name || 'Unnamed deck')}</b><span class="dk-id" title="Deck number">#${d.id}</span></span>
      <span class="dk-types">${ANKI_TYPES.filter(t => s.types.includes(t[0])).map(t => `<span class="dk-type" style="--t:${AK_TONES[t[0]]}"><i></i>${t[1]}</span>`).join('')}${s.subdecks !== 'none' ? `<span class="dk-type plain">sub-decks by ${s.subdecks === 'type' ? 'card type' : s.subdecks}</span>` : ''}</span>
      <span class="dk-stats"><span>${ic('database', 13)} ${d.items} sentence${d.items === 1 ? '' : 's'}</span><span>${ic('clock', 13)} ${d.last_export ? `exported ${ago(d.last_export)}${d.exports > 1 ? ` · ${d.exports}×` : ''}` : 'not exported yet'}</span></span></button>`;
  }).join('') : `<div class="dk-empty">${ic('cards', 28)}<b>No decks yet</b><p class="hint">Make a deck, pick sentences and press Build. Every deck keeps its name, number and settings.</p><button class="btn primary" data-act="ak-new">${ic('plus', 16)} Create your first deck</button></div>`;
}
function drawForm() {
  const f = A.form, el = $('#akForm');
  const inDeck = $('#akInDeck'); if (inDeck) { inDeck.disabled = !f; if (!f) { inDeck.value = ''; A.inDeck = ''; } }
  if (!f) { el.innerHTML = `<h3>Deck settings</h3><p class="muted">Create a deck first.</p>`; return; }
  const s = f.settings;
  el.innerHTML = `<div class="row" style="justify-content:space-between;margin-bottom:12px"><h3 style="margin:0">Deck settings</h3><span class="savestate" id="akSaveState">${ic('check', 14)} Saved</span></div><div class="fgrid">
    <label class="f">Deck name<input class="input" id="ak-name" data-inp="akname" value="${esc(f.name)}" placeholder="${esc(tName())}::A1" maxlength="150"><span class="hint" id="akNameHint">${AK_NAME_HINT}</span></label>
    <div class="f"><span class="flabel">Deck number</span><div class="dk-number"><code>${esc(f.id)}</code><span class="hint">Fixed for this deck: exporting it again updates the same cards in Anki instead of adding copies.</span></div></div>
    <div class="f"><span class="flabel">Card types <span class="hint">(one or more)</span></span><div class="modes ankitypes">${akTypes().map(t => { const on = s.types.includes(t[0]); return `<button type="button" class="mode ${on ? 'on' : ''}" data-act="ak-type" data-v="${t[0]}" aria-pressed="${on}">
      <b>${ic(on ? 'check' : t[2], 18)} ${t[1]}${t[5] ? ' <span class="pill new">Main</span>' : ''}</b><small>${fill(t[3])}<br>${LX.s || t[0] !== 'listen' ? fill(t[4]) : fill('Back: {t} text')}</small></button>`; }).join('')}</div></div>
    <div class="row"><span class="flabel">New cards</span><div class="seg">${[['sequential', 'In order'], ['random', 'Random']].map(o => `<button data-act="ak-set" data-k="order" data-v="${o[0]}" class="${s.order === o[0] ? 'on' : ''}">${o[1]}</button>`).join('')}</div></div>
    <div class="row"><span class="flabel">Sub-decks</span><div class="seg">${[['none', 'None'], ['type', 'Card type'], ['topic', 'Topic'], ['level', 'Level']].map(o => `<button data-act="ak-set" data-k="subdecks" data-v="${o[0]}" class="${s.subdecks === o[0] ? 'on' : ''}">${o[1]}</button>`).join('')}</div></div>
    <div class="row"><span class="flabel">Files</span><label class="switch"><input type="checkbox" data-chg="akfmt" data-v="apkg" ${s.formats.includes('apkg') ? 'checked' : ''}> Anki deck (.apkg)</label><label class="switch"><input type="checkbox" data-chg="akfmt" data-v="html" ${s.formats.includes('html') ? 'checked' : ''}> HTML page with all cards</label></div>
    ${LX.s ? `<label class="switch"><input type="checkbox" data-chg="akset" data-k="en_audio" ${s.en_audio ? 'checked' : ''}> Also add ${sName()} audio on the back</label>` : ''}
    <div class="f"><div class="row" style="justify-content:space-between"><span class="flabel">Info at the end of every card</span><button class="btn sm" data-act="ak-link" type="button">${ic('link', 14)} Insert link</button></div>
      <textarea class="input" id="ak-footer" data-inp="akfooter" rows="3" placeholder="For example: Source: [My book](https://example.com)">${esc(s.footer || '')}</textarea>
      <span class="hint">Links: [text](https://…) or paste a web address. New lines are kept. Leave empty for none.</span>
      <label class="switch"><input type="checkbox" data-chg="akset" data-k="footer_front" ${s.footer_front ? 'checked' : ''}> Show it on the front too, not only on the back</label></div>
    <div class="row" style="gap:8px"><button class="btn sm" data-act="ak-copy">Copy as new deck</button><button class="btn sm" data-act="ak-forgetall" title="For a deck you deleted in Anki">Empty its list</button><button class="btn sm danger" data-act="ak-del">${ic('trash', 14)} Remove from list</button></div></div>`;
}

/* Saving: every change of the open deck is saved by itself shortly after it happens. */
function akSaveState(kind, text) {
  const el = $('#akSaveState'); if (!el) return;
  el.className = 'savestate ' + kind;
  el.innerHTML = kind === 'saving' ? `<span class="spin sm"></span> Saving…` : kind === 'bad' ? `${ic('x', 14)} ${esc(text)}` : `${ic('check', 14)} Saved`;
}
function akChanged({list = true} = {}) {
  if (!A.form) return;
  A.dirty = true; akSaveState('saving'); if (list) drawDecks(); akRefresh();
  clearTimeout(A.saveTimer); A.saveTimer = setTimeout(akSaveNow, 600);
}
async function akSaveNow() {
  clearTimeout(A.saveTimer); A.saveTimer = null;
  if (A.saving) await A.saving.catch(() => {});
  if (!A.form || !A.dirty) return true;
  const body = akBody();
  if (!body.name.trim()) { akSaveState('bad', 'Not saved: the deck needs a name'); return false; }
  A.saving = api('anki/decks', {method: 'POST', body, params: {db: A.formDb}});   /* the deck's own database, even after switching */
  try {
    await A.saving;
    const d = A.decks.find(x => x.id === body.deck_id); if (d) { d.name = body.name.trim(); d.settings = {...A.form.settings}; }
    if (JSON.stringify(akBody()) === JSON.stringify(body)) A.dirty = false;
    akSaveState(A.dirty ? 'saving' : 'ok'); const h = $('#akNameHint'); if (h && h.classList.contains('bad')) { h.textContent = AK_NAME_HINT; h.classList.remove('bad'); } return true;
  } catch (e) { akSaveState('bad', 'Not saved'); const h = $('#akNameHint'); if (h) { h.textContent = e.message; h.classList.add('bad'); } return false; }
  finally { A.saving = null; }
}
/* New deck / copy: ask for the name (and show the number) in a dialog, then create it right away. */
async function akCreate(copyFrom) {
  if (!await akSaveNow()) return toast('Fix the open deck first (see the message under its name).', 'bad');
  let id = String(Date.now());
  const res = await modal({title: copyFrom ? 'Copy deck' : 'New deck', body: `<label class="f">Deck name<input class="input" id="nd-name" maxlength="150" value="${esc(copyFrom ? copyFrom.name + ' (copy)' : '')}" placeholder="${esc(tName())}::A1"><span class="hint">Use :: for a sub-deck, e.g. Spanish::A1. Names must be unique, because Anki joins decks with the same name.</span></label>
      <label class="f">Deck number<span class="row" style="gap:6px;flex-wrap:nowrap"><input class="input" id="nd-id" inputmode="numeric" value="${id}"><button class="btn sm" type="button" id="nd-new">New</button></span><span class="hint">A unique number for this deck. Keep the suggested one unless you want to continue a deck you made before with a known number.</span></label>
      ${copyFrom ? '<p class="hint">The copy gets the same card types and options, and its own new set of cards.</p>' : ''}`,
    onOpen: el => $('#nd-new', el).addEventListener('click', () => { $('#nd-id', el).value = String(Date.now()); }),
    actions: [{label: 'Cancel', value: null}, {label: copyFrom ? 'Copy deck' : 'Create deck', cls: 'primary', collect: el => {
      const name = $('#nd-name', el).value.trim(), num = $('#nd-id', el).value.trim();
      if (!name) { toast('Give the deck a name.', 'bad'); return false; }
      if (!/^\d+$/.test(num) || +num < 2 || !Number.isSafeInteger(+num)) { toast('The deck number must be a whole number of up to 15 digits.', 'bad'); return false; }
      if (A.decks.some(d => d.id === num)) { toast('A deck with this number already exists. Press New for another number.', 'bad'); return false; }
      if (A.decks.some(d => d.name.toLowerCase() === name.toLowerCase())) { toast('A deck with this name already exists.', 'bad'); return false; }
      return {name, num}; }}]});
  if (!res) return;
  const settings = copyFrom ? {...copyFrom.settings} : akFit({...AK_DEFAULTS});
  await api('anki/decks', {method: 'POST', body: {name: res.name, deck_id: res.num, create: true, ...settings}});
  A.decks = (await api('anki/decks')).decks;
  akOpen(A.decks.find(d => d.id === res.num)); A.inDeck = ''; toast('Deck created', 'ok');
  if (S.view !== 'anki') return; drawDecks(); drawForm(); return loadAk();
}
async function loadAk() {
  const run = A.run = (A.run || 0) + 1, here = onPage('anki'), d = await api('sentences', {params: {...akFilter(), sort: 'id', dir: 'asc', page: A.page, size: A.size}});
  if (run !== A.run || !here() || !$('#akList')) return;   /* a newer search is on its way */
  A.data = d;
  if (A.page > A.data.pages) { A.page = A.data.pages; return loadAk(); }
  drawAkList(); akRefresh();
}
async function akReloadDecks() { const d = (await api('anki/decks')).decks; A.decks.forEach(x => { const y = d.find(z => z.id === x.id); if (y) x.items = y.items; }); drawDecks(); return loadAk(); }
function drawAkList() {
  $('#akTopicSum').textContent = A.tags.length ? A.tags.join(A.tag_mode === 'all' ? ' + ' : ', ') : 'all';
  const d = A.data, rows = d.rows, allOnPage = rows.length && rows.every(r => A.sel.has(r.id)), n = akCount();
  $('#akSelInfo').textContent = n ? `${n} selected` : 'none selected';
  $('#akList').innerHTML = `<div class="row aksel">${A.all ? `<b>All ${d.total} matching are selected</b><a href="#" data-act="ak-none">Clear</a>`
      : `<a href="#" data-act="ak-all">Select all ${d.total} matching</a>${A.sel.size ? `<a href="#" data-act="ak-none">Clear selection</a>` : ''}`}${n && A.form ? `<a href="#" data-act="ak-forget" title="For cards you deleted in Anki">Remove the selected from this deck’s list</a>` : ''}</div>
    ${rows.length ? `<div class="tblwrap"><table class="tbl aktbl"><thead><tr><th><input type="checkbox" data-chg="ak-page" ${A.all || allOnPage ? 'checked' : ''} aria-label="Select page"></th><th>${tName()}</th>${LX.s ? `<th>${sName()}</th>` : ''}<th>Level</th><th>Already in</th><th title="${tName()} audio saved">Audio</th><th></th></tr></thead><tbody>
    ${rows.map(r => { const on = A.all || A.sel.has(r.id); return `<tr class="${on ? 'sel' : ''} ${A.pv === r.id ? 'pv' : ''}"><td><input type="checkbox" data-chg="ak-sel" data-id="${r.id}" ${on ? 'checked' : ''} aria-label="Select"></td>
      <td class="nor" ${tAttr()}>${esc(r.norwegian)}</td>${LX.s ? `<td class="muted en" ${sAttr()}>${esc(r.english)}</td>` : ''}<td>${lvPill(r.level)}</td><td>${deckCell(r)}</td><td title="${r.audio[LX.t] ? 'Audio saved' : 'No audio yet: it is downloaded when you build'}"><i class="adot ${r.audio[LX.t] ? 'y' : ''}"></i></td>
      <td><button class="icon-btn sm" data-act="ak-pv" data-id="${r.id}" aria-label="Preview" title="Preview this sentence">${ic('eye', 16)}</button></td></tr>`; }).join('')}</tbody></table></div>
    <div class="pager"><span>${d.total} sentence${d.total === 1 ? '' : 's'} · page ${d.page} of ${d.pages}</span><span class="row"><button class="btn sm" data-act="ak-page" data-v="-1" ${d.page <= 1 ? 'disabled' : ''}>Previous</button><button class="btn sm" data-act="ak-page" data-v="1" ${d.page >= d.pages ? 'disabled' : ''}>Next</button></span></div>`
    : '<div class="empty"><p class="muted">No sentences match these filters.</p></div>'}`;
}

/* summary line and preview, both debounced */
const akRefresh = debounce(async () => {
  const s = A.form ? A.form.settings : AK_DEFAULTS, n = akCount();
  const go = $('#akBuild'); if (!go) return; go.disabled = !n || !A.form;
  if (!n) { $('#akSum').textContent = 'Select one or more sentences'; $('#akSumSub').textContent = 'Tick them in the list, or use "Select all matching".'; }
  else {
    try { const c = await api('anki/count', {method: 'POST', body: {...akTarget(), types: s.types, en_audio: s.en_audio, ...akEngine()}});
      if (!$('#akSum')) return; const miss = c.missing_no + c.missing_en;
      $('#akSum').textContent = `${c.sentences} sentence${c.sentences === 1 ? '' : 's'} → about ${c.cards} cards`;
      $('#akSumSub').innerHTML = `${esc(A.form ? A.form.name || 'Unnamed deck' : 'No deck yet')} · ${s.formats.map(f => f === 'apkg' ? 'Anki deck' : 'HTML page').join(' + ')} · ` +
        (miss ? `<span class="warn">${miss} audio file${miss === 1 ? '' : 's'} missing, downloaded when you build</span> <a href="#" data-act="ak-dlaudio">Download now</a>` : '<span class="ok">all audio ready</span>'); } catch (e) { if ($('#akSum')) $('#akSum').textContent = e.message; else return; }
  }
  const id = A.pv || (A.sel.size ? [...A.sel][0] : A.data?.rows[0]?.id);
  const fr = $('#akPreview'); if (!fr) return;
  if (!id || !s.types.length) { fr.srcdoc = ''; $('#akPvNote').textContent = s.types.length ? 'No sentence to show.' : 'Choose a card type.'; return; }
  try {
    const r = await api('anki/preview', {method: 'POST', body: {id, types: s.types, en_audio: s.en_audio, footer: s.footer, footer_front: s.footer_front, theme: A.pvTheme, ...akEngine()}}); if (!fr.isConnected) return;
    const row = A.data.rows.find(x => x.id === id);
    $('#akPvNote').textContent = `Front and back of every card for “${row ? row.norwegian : 'this sentence'}”. Click a play button to listen.`;
    fr.onload = () => { try { fr.style.height = Math.max(240, fr.contentDocument.documentElement.scrollHeight + 4) + 'px'; } catch (e) {} };
    fr.srcdoc = r.html;
  } catch (e) { if (fr.isConnected) $('#akPvNote').textContent = e.message; }
}, 300);

function akCheck() {
  const s = A.form.settings;
  if (!A.form.name.trim()) { toast('Give the deck a name.', 'bad'); $('#ak-name')?.focus(); return false; }
  if (!s.types.length) { toast('Choose at least one card type.', 'bad'); return false; }
  if (!s.formats.length) { toast('Choose at least one file: Anki deck or HTML page.', 'bad'); return false; }
  return true;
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
  'ak-new': () => akCreate(null),
  'ak-copy': () => akCreate(A.form),
  'ak-pick': async b => {
    if (A.form && b.dataset.id === A.form.id) return;
    if (!await akSaveNow()) return toast('This deck could not be saved. Fix the message under its name first.', 'bad');
    akOpen(A.decks.find(x => x.id === b.dataset.id)); A.inDeck = ''; $('#akInDeck').value = ''; drawDecks(); drawForm(); loadAk();
  },
  'ak-del': async () => { if (!await confirmBox('Remove deck from the list', `“${esc(A.form.name)}” and the record of which sentences were exported to it are removed here. Your sentences and the deck inside Anki stay as they are.`, 'Remove', true)) return;
    A.dirty = false; await api(`anki/decks/${A.form.id}/delete`, {method: 'POST'}); A.form = null; toast('Deck removed from the list'); vAnki(); },
  'ak-forget': async () => {
    const n = akCount(); if (!await confirmBox('Remove from this deck’s list', `Up to ${n} selected sentence${n === 1 ? '' : 's'} will count as <b>not exported</b> to “${esc(A.form.name)}”. ${DECK_NOTE}`, 'Remove')) return;
    const r = await api('anki/items', {method: 'POST', body: {deck: A.form.id, present: false, ...akTarget()}});
    toast(r.changed ? `Removed from the list: ${r.changed}` : 'None of them was in this deck.', r.changed ? 'ok' : ''); await akReloadDecks();
  },
  'ak-forgetall': async () => {
    if (!await confirmBox('Empty this deck’s list', `Did you delete “${esc(A.form.name)}” in Anki? All its sentences will count as <b>not exported</b> again. The deck stays here with its settings, so you can build it again.`, 'Empty the list')) return;
    await api('anki/items', {method: 'POST', body: {deck: A.form.id, present: false, all_matching: true, filter: {}}}); toast('The list is empty', 'ok'); await akReloadDecks();
  },
  'ak-type': b => { const t = A.form.settings.types, k = b.dataset.v;
    if (t.includes(k) && t.length === 1) return toast('A deck needs at least one card type.', 'bad');
    A.form.settings.types = t.includes(k) ? t.filter(x => x !== k) : ANKI_TYPES.map(x => x[0]).filter(x => x === k || t.includes(x)); drawForm(); akChanged(); },
  'ak-set': b => { A.form.settings[b.dataset.k] = b.dataset.v; drawForm(); akChanged(); },
  'ak-pvtheme': b => { A.pvTheme = b.dataset.v; $$('#akPvTheme button').forEach(x => x.classList.toggle('on', x === b)); akRefresh(); },
  'ak-pv': b => { A.pv = +b.dataset.id; drawAkList(); akRefresh(); },
  'ak-all': () => { A.all = true; drawAkList(); akRefresh(); },
  'ak-none': () => { A.all = false; A.sel.clear(); drawAkList(); akRefresh(); },
  'ak-page': b => { A.page += +b.dataset.v; return loadAk(); },
  'ak-link': async () => {
    const r = await modal({title: 'Insert link', body: `<label class="f">Text to show<input class="input" id="lk-t" placeholder="My book"></label><label class="f">Web address<input class="input" id="lk-u" placeholder="https://example.com"></label>`,
      actions: [{label: 'Cancel', value: null}, {label: 'Insert', cls: 'primary', collect: el => { let u = $('#lk-u', el).value.trim(); const t = $('#lk-t', el).value.trim().replace(/[\[\]]/g, '');
        if (!u) { toast('Write the web address.', 'bad'); return false; } if (!/^(https?:\/\/|mailto:)/i.test(u)) u = 'https://' + u; return t ? `[${t}](${u})` : u; }}]});
    if (!r) return;
    const ta = $('#ak-footer'), at = ta.selectionStart ?? ta.value.length;
    ta.value = ta.value.slice(0, at) + r + ta.value.slice(ta.selectionEnd ?? at); ta.focus();
    A.form.settings.footer = ta.value; akChanged({list: false});
  },
  'ak-dlaudio': async () => {
    const ids = A.all ? (await api('bulk', {method: 'POST', body: {action: 'ids', ...akTarget()}})).ids : [...A.sel];
    await startAudio({ids, langs: A.form.settings.en_audio ? LX.codes : [LX.t]}); akRefresh();
  },
  'ak-build': async () => {
    if (!A.form) return toast('Create a deck first.', 'bad');
    if (!akCheck()) return;
    if (!akCount()) return toast('Select one or more sentences first.', 'bad');
    if (!await akSaveNow()) return toast('The deck could not be saved. Fix the message under its name first.', 'bad');
    A.lastBuild = {...akBody(), ...akTarget(), ...akEngine()};
    await api('anki/build', {method: 'POST', body: A.lastBuild});
    ankiProgress();
  }
});
TOPICS.anki = {st: A, changed: () => { A.page = 1; A.all = false; return loadAk(); }};
INP.akq = el => { A.q = el.value; A.page = 1; A.all = false; return loadAk(); };
INP.akfooter = el => { A.form.settings.footer = el.value; akChanged({list: false}); };
INP.akname = el => { A.form.name = el.value; akChanged(); };
Object.assign(CHG, {
  akf: el => { A[el.dataset.k] = el.value; A.page = 1; A.all = false; return loadAk(); },
  akset: el => { A.form.settings[el.dataset.k] = el.checked; akChanged({list: false}); },
  akfmt: el => { const f = A.form.settings.formats.filter(x => x !== el.dataset.v); if (el.checked) f.push(el.dataset.v);
    if (!f.length) { el.checked = true; return toast('Keep at least one file: Anki deck or HTML page.', 'bad'); }
    A.form.settings.formats = ['apkg', 'html'].filter(x => f.includes(x)); akChanged({list: false}); },
  'ak-sel': async el => { const id = +el.dataset.id, on = el.checked; if (A.all) { A.sel = await idsOf(akTarget()); A.all = false; } on ? A.sel.add(id) : A.sel.delete(id); drawAkList(); akRefresh(); },
  'ak-page': el => { if (A.all) { A.all = false; A.sel.clear(); } A.data.rows.forEach(r => el.checked ? A.sel.add(r.id) : A.sel.delete(r.id)); drawAkList(); akRefresh(); }
});
/* Closing or reloading the tab right after a change: send the last change anyway. */
window.addEventListener('pagehide', () => {
  if (!A.dirty || !A.form || !A.form.name.trim()) return;
  fetch('/api/anki/decks?' + new URLSearchParams({db: A.formDb || ''}), {method: 'POST', keepalive: true, headers: {'Content-Type': 'application/json'}, body: JSON.stringify(akBody())});
});

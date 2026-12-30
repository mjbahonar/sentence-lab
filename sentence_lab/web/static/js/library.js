'use strict';
/* Library view: browse, search, edit and bulk-edit sentences.
   Needs: shell.js, practice_setup.js (beginSession) */
const L = {q: '', lmin: '', lmax: '', tags: [], tag_mode: 'any', status: '', deck: '', audio: '', sort: 'id', dir: 'asc', page: 1, size: 25, sel: new Set(), all: false, data: null, decks: []};
const LSORTS = [['id:asc', 'Oldest first'], ['id:desc', 'Newest first'], ['norwegian:asc', '{t} A–Z'], ['level:asc', 'Level, easy first'], ['level:desc', 'Level, hard first'],
  ['accuracy:asc', 'Weakest first'], ['accuracy:desc', 'Strongest first'], ['last_at:desc', 'Practised recently'], ['due_at:asc', 'Next review']];
const LSTATUS = [['', 'All'], ['new', 'New'], ['learning', 'Learning'], ['mastered', 'Mastered'], ['due', 'Due'], ['missed', 'Missed'], ['starred', 'Starred']];
const LAUDIO = [['', 'Any'], ['no_missing', '{t} missing'], ['en_missing', '{s} missing'], ['ready', 'All saved']];
/* L.deck is '<deck number or any>:<yes|no>' */
const libFilter = () => {
  const [deck, yes] = L.deck.split(':');
  return {q: L.q, lmin: L.lmin, lmax: L.lmax, ...topicParams(L), status: L.status, ...(deck ? {anki_deck: deck, anki_in: yes} : {}), ...(L.audio ? {audio: L.audio, ...audioEngine()} : {})};
};
const libTarget = () => L.all ? {all_matching: true, filter: libFilter()} : {ids: [...L.sel]};
const libReload = () => { L.page = 1; L.sel.clear(); L.all = false; return loadLib(); };
const deckName = v => { const [id, yes] = v.split(':'); return id === 'any' ? (yes === 'yes' ? 'In an Anki deck' : 'Not in Anki yet') : `${yes === 'yes' ? 'In' : 'Not in'} “${L.decks.find(d => d.id === id)?.name || '?'}”`; };
/* Anki column: a tick and the decks this sentence was exported to */
function deckCell(r) {
  if (!r.decks.length) return `<button class="indeck" data-act="deckedit" data-id="${r.id}" title="Not exported to Anki yet. Click to change."><span class="muted">–</span></button>`;
  const tip = r.decks.map(d => `${d.name} · exported ${when(d.at)}`).join('\n');
  return `<button class="indeck" data-act="deckedit" data-id="${r.id}" title="${esc(tip)}
Click to change">${ic('check', 15)}<span>${r.decks.slice(0, 2).map(d => `<span class="dkn">${esc(d.name)}</span>`).join('')}${r.decks.length > 2 ? `<span class="muted">+${r.decks.length - 2} more</span>` : ''}</span></button>`;
}
const DECK_NOTE = 'This corrects only the list in this app. Anki itself is not changed, and the next export puts the sentence back if you select it.';
/* the decks of one sentence: untick what was deleted in Anki, tick what was added there by hand */
async function deckDialog(r) {
  const decks = (await api('anki/decks')).decks; if (!decks.length) return toast('There are no Anki decks yet. Make one on the Anki page.');
  const was = r.decks.map(d => d.id);
  const now = await modal({title: 'Anki decks', body: `<p><b ${tAttr()}>${esc(r.norwegian)}</b></p><p class="muted">Deleted the card in Anki? Untick the deck here.</p>
    ${decks.map(d => { const x = r.decks.find(y => y.id === d.id); return `<label class="switch aulang"><input type="checkbox" data-d="${d.id}" ${x ? 'checked' : ''}><span><b>${esc(d.name)}</b><span class="hint">${x ? `in the deck since ${when(x.at)}` : 'not in this deck'}</span></span></label>`; }).join('')}<p class="hint">${DECK_NOTE}</p>`,
    actions: [{label: 'Cancel', value: null}, {label: 'Save', cls: 'primary', collect: el => $$('[data-d]:checked', el).map(x => x.dataset.d)}]});
  if (!now) return;
  for (const d of decks) if (now.includes(d.id) !== was.includes(d.id)) await api('anki/items', {method: 'POST', body: {deck: d.id, present: now.includes(d.id), ids: [r.id]}});
  return S.view === 'anki' ? loadAk() : loadLib();
}
/* the same for many sentences: take them off one deck's list, or off all of them */
async function deckForget(target, n) {
  const decks = (await api('anki/decks')).decks.filter(d => d.items); if (!decks.length) return toast('No deck has sentences recorded.');
  const deck = await modal({title: 'Remove from a deck’s list', body: `<p>Use this when you deleted the cards in Anki. The ${n === 1 ? 'sentence counts' : `${n} sentences count`} as not exported again.</p>
    <label class="f">Deck<select id="mv"><option value="any">All decks</option>${decks.map(d => `<option value="${d.id}">${esc(d.name)} (${d.items})</option>`).join('')}</select></label><p class="hint">${DECK_NOTE}</p>`,
    actions: [{label: 'Cancel', value: null}, {label: 'Remove', cls: 'primary', collect: el => $('#mv', el).value}]});
  if (!deck) return false;
  const r = await api('anki/items', {method: 'POST', body: {deck, present: false, ...target}});
  toast(r.changed ? `Removed from the list: ${r.changed}` : 'None of them was in that deck.', r.changed ? 'ok' : ''); return true;
}
async function vLibrary() {
  const here = onPage('library'); if (!here()) return;
  const [t, dk] = await Promise.all([api('tags'), api('anki/decks')]); if (!here()) return; S.tags = t.tags; L.decks = dk.decks;
  const [deck] = L.deck.split(':'); if (deck && deck !== 'any' && !L.decks.some(d => d.id === deck)) L.deck = '';
  const lv = v => `<option value="">${v}</option>` + [...Array(10)].map((_, i) => `<option value="${i + 1}">${i + 1}</option>`).join('');
  const stat = `<div class="statusbar" id="lstat"></div>`;
  const search = `<div class="grow">${ic('search', 18)}<input class="input" id="lq" data-inp="libq" placeholder="Search sentences or tags" value="${esc(L.q)}"></div>`;
  const level = `<label class="row" style="gap:6px">Level<select data-chg="lib" data-k="lmin">${lv('min')}</select>–<select data-chg="lib" data-k="lmax">${lv('max')}</select></label>`;
  const opt = v => `<option value="${esc(v)}">${esc(deckName(v))}</option>`;
  const anki = `<select data-chg="lib" data-k="deck"><option value="">Any</option>${opt('any:no')}${opt('any:yes')}${L.decks.map(d => opt(d.id + ':yes') + opt(d.id + ':no')).join('')}</select>`;
  const audio = `<select data-chg="lib" data-k="audio">${LAUDIO.filter(o => LX.s || o[0] !== 'en_missing').map(o => `<option value="${o[0]}">${fill(o[1])}</option>`).join('')}</select>`;
  const sort = `<select data-chg="libsort" id="lsort" aria-label="Sort by">${LSORTS.map(o => `<option value="${o[0]}" ${L.sort + ':' + L.dir === o[0] ? 'selected' : ''}>${fill(o[1])}</option>`).join('')}</select>`;
  const tools = `<button class="btn primary" data-act="addsent">${ic('plus', 16)} Add sentence</button>
     <button class="btn" data-act="ankiall" title="Make an Anki deck from the sentences shown">${ic('cards', 16)} Anki deck</button>
     <button class="btn" data-act="audioshown" title="Make the audio of the sentences shown">${ic('volume', 16)} Make audio</button>
     <button class="btn" data-act="drillall" title="Make one MP3 of the sentences shown, for listening and repeating">${ic('headphones', 16)} MP3 drill</button>
     <a class="btn" id="expcsv" href="#">${ic('download', 16)} Export CSV</a>`;
  $('#view').innerHTML = cols(`<div class="psearch">${search}</div>` + fold('l-status', 'Show', stat) + fold('l-topics', 'Topics', topicPicker('lib')) +
        fold('l-filter', 'Filter and sort', `<div class="fgrid">${level}<label class="f">Anki${anki}</label><label class="f">Audio${audio}</label><label class="f">Sort by${sort}</label></div>`),
      `<div class="toolbar">${tools}</div><div id="libBody"></div>`);
  $$('[data-chg=lib]').forEach(e => e.value = L[e.dataset.k] ?? '');
  await loadLib();
}
async function loadLib() {
  const p = {...libFilter(), sort: L.sort, dir: L.dir, page: L.page, size: L.size, counts: 1}, run = L.run = (L.run || 0) + 1, here = onPage('library');
  const d = await api('sentences', {params: p}); if (run !== L.run || !here() || !$('#libBody')) return;   /* a newer search is on its way */
  L.data = d; if (L.page > d.pages) { L.page = d.pages; return loadLib(); }
  const ex = $('#expcsv'); if (ex) ex.href = '/api/export?' + new URLSearchParams({db: S.db, format: 'csv', ...libFilter()});
  drawLib();
}
/* what the list is filtered by; a click removes one */
function libActive() {
  const f = [], add = (k, label) => f.push(`<button class="chip on" data-act="lclear" data-k="${k}" title="Remove this filter">${esc(label)} ${ic('x', 13)}</button>`);
  if (L.q) add('q', `“${L.q}”`);
  if (L.status) add('status', LSTATUS.find(x => x[0] === L.status)[1]);
  if (L.tags.length) add('tags', L.tags.join(L.tag_mode === 'all' ? ' + ' : ' or '));
  if (L.lmin || L.lmax) add('level', `Level ${L.lmin || 1}–${L.lmax || 10}`);
  if (L.deck) add('deck', deckName(L.deck));
  if (L.audio) add('audio', L.audio === 'ready' ? 'All audio saved' : fill(LAUDIO.find(x => x[0] === L.audio)[1]).replace(' missing', ' audio missing'));
  return f.length ? `<div class="row lactive">${f.join('')}${f.length > 1 ? '<a href="#" data-act="lclear" data-k="all">Clear all</a>' : ''}</div>` : '';
}
function drawLib() {
  const d = L.data, rows = d.rows, nSel = L.all ? d.total : L.sel.size, allOnPage = rows.length && rows.every(r => L.sel.has(r.id));
  const st = $('#lstat'); if (st) st.innerHTML = LSTATUS.map(c => `<button class="chip ${L.status === c[0] ? 'on' : ''}" data-act="lstatus" data-v="${c[0]}"><span>${c[1]}</span><span class="n">${d.counts[c[0] || 'total']}</span></button>`).join('');
  const th = (k, label, cls = '') => `<th class="${cls}" data-act="sort" data-sort="${k}">${label}${L.sort === k ? (L.dir === 'asc' ? ' ▲' : ' ▼') : ''}</th>`;
  const act = (a, icon, label) => `<button class="btn" data-act="bulk" data-a="${a}">${ic(icon, 15)} ${label}</button>`;
  const bulk = nSel ? `<div class="bulk"><b>${nSel} selected</b>${!L.all && allOnPage && d.total > rows.length ? `<a data-act="selall">Select all ${d.total} matching</a>` : ''}<a data-act="selnone">Clear</a><span style="flex:1"></span>
    ${act('practice', 'play', 'Practise')}${act('anki', 'cards', 'Anki deck')}${act('audio', 'volume', 'Make audio')}${act('drill', 'headphones', 'MP3 drill')}${act('add_tags', 'plus', 'Add topic')}
    <select data-chg="bulkmore" aria-label="More actions"><option value="">More…</option>${[['set_level', 'Set level'], ['remove_tags', 'Remove topic'], ['set_tags', 'Replace topics'], ['star', 'Star'], ['unstar', 'Unstar'], ['due_now', 'Make due now'], ['reset_progress', 'Reset progress'], ['undeck', 'Remove from a deck’s list']].map(b => `<option value="${b[0]}">${b[1]}</option>`).join('')}</select>
    <button class="btn danger" data-act="bulk" data-a="delete">${ic('trash', 15)} Delete</button></div>` : '';
  const au = (r, l) => r.audio[l] == null ? '' : `<span class="aud ${r.audio[l] ? 'y' : ''}" title="${LX.name(l)} audio ${r.audio[l] ? 'saved' : 'not made yet'}">${tag(l)}</span>`;
  $('#libBody').innerHTML = `${libActive()}${bulk}${rows.length ? `<div class="tblwrap lib"><table class="tbl"><thead><tr><th><input type="checkbox" data-chg="selall" ${L.all || allOnPage ? 'checked' : ''} aria-label="Select page"></th>${th('norwegian', tName())}${LX.s ? th('english', sName()) : ''}<th class="c-top">Topics</th>${th('level', 'Level', 'c-lv')}${th('accuracy', 'Accuracy', 'c-acc')}${th('box', 'Status')}${th('last_at', 'Last practised', 'c-last')}${th('due_at', 'Next review', 'c-next')}<th>Anki</th><th class="c-aud">Audio</th><th></th></tr></thead><tbody>
    ${rows.map(r => { const [sc, sl] = statusOf(r), isDue = r.attempts && r.due_at <= Date.now() / 1000; return `<tr class="${L.all || L.sel.has(r.id) ? 'sel' : ''}"><td class="c-sel"><input type="checkbox" data-chg="sel" data-id="${r.id}" ${L.all || L.sel.has(r.id) ? 'checked' : ''} aria-label="Select"></td>
      <td class="nor"><div class="row" style="gap:4px;flex-wrap:nowrap"><button class="icon-btn sm" data-play="${esc(r.norwegian)}" data-lang="${LX.t}" aria-label="Play">${ic('volume', 16)}</button><span class="txt" ${tAttr()}>${nwords(r.norwegian)}</span></div></td>${LX.s ? `<td class="en">${r.english ? `<div class="row" style="gap:4px;flex-wrap:nowrap"><span class="txt" ${sAttr()}>${esc(r.english)}</span><button class="icon-btn sm" data-play="${esc(r.english)}" data-lang="${LX.s}" title="Play translation" aria-label="Play translation">${ic('volume', 16)}</button></div>` : ''}</td>` : ''}
      <td class="c-top">${r.tags.map(t => `<button class="chip ${L.tags.includes(t) ? 'on' : ''}" style="margin:1px" data-act="tptag" data-id="lib" data-v="${esc(t)}" title="Show or hide this topic in the filter">${esc(t)}</button>`).join('')}</td><td class="c-lv">${lvPill(r.level)}</td>
      <td class="c-acc">${r.attempts ? `${r.accuracy}% <span class="muted">(${r.correct}/${r.attempts})</span>` : '–'}</td><td class="c-st"><span class="pill ${sc}">${sl}</span>${isDue ? ' <span class="pill due">Due</span>' : ''}</td>
      <td class="muted c-last">${ago(r.last_at)}</td><td class="muted c-next">${r.attempts ? dueIn(r.due_at) : '–'}</td><td class="c-anki ${r.decks.length ? '' : 'none'}">${deckCell(r)}</td><td class="c-aud" data-id="${r.id}">${LX.codes.map(l => au(r, l)).join('')}</td>
      <td class="c-act"><button class="icon-btn sm ${r.starred ? 'on' : ''}" data-act="star" data-id="${r.id}" aria-label="Star">${ic('star', 16)}</button><button class="icon-btn sm" data-act="edit" data-id="${r.id}" aria-label="Edit">${ic('edit', 16)}</button></td></tr>`; }).join('')}</tbody></table></div>
    <div class="pager"><span>${d.total} sentence${d.total === 1 ? '' : 's'} · page ${d.page} of ${d.pages}</span><span class="row"><select data-chg="libsize" aria-label="Rows per page">${[25, 50, 100, 200].map(n => `<option value="${n}" ${L.size === n ? 'selected' : ''}>${n} per page</option>`).join('')}</select><button class="btn sm" data-act="page" data-v="-1" ${d.page <= 1 ? 'disabled' : ''}>Previous</button><button class="btn sm" data-act="page" data-v="1" ${d.page >= d.pages ? 'disabled' : ''}>Next</button></span></div>`
    : `<div class="card empty"><h3>No sentences found</h3><p class="muted">${L.tags.length > 1 && L.tag_mode === 'all' ? 'No sentence has all the topics you chose. Try “Any of them”.' : 'Change the filters, or add and import sentences.'}</p></div>`}`;
  markWords($('#libBody'));
}
/* playing a sentence saves its audio on the server: show it at once */
document.addEventListener('audio-saved', e => {
  if (S.view !== 'library' || !L.data) return; const {text, lang} = e.detail;
  L.data.rows.filter(r => (lang === LX.t ? r.norwegian : r.english) === text && !r.audio[lang]).forEach(r => {
    r.audio[lang] = true; const t = $$(`.c-aud[data-id="${r.id}"] .aud`).find(x => x.textContent === tag(lang)); if (t) { t.classList.add('y'); t.title = `${LX.name(lang)} audio saved`; } });
});
async function sentenceDialog(row) {
  const isNew = !row; row = row || {norwegian: '', english: '', tags: [], level: 1, starred: 0, notes: ''};
  let hist = []; if (!isNew) hist = (await api(`sentences/${row.id}/history`)).history;
  const body = `<label class="f">${tName()}<textarea id="f-no" rows="2" ${tAttr()}>${esc(row.norwegian)}</textarea></label><label class="f" ${LX.s ? '' : 'hidden'}>${LX.s ? sName() : 'Translation'}<textarea id="f-en" rows="2" ${sAttr()}>${esc(row.english)}</textarea></label>
    <div class="row" style="align-items:flex-end"><label class="f" style="flex:1">Topics (separate with commas)<input class="input" id="f-tags" list="tl" value="${esc(row.tags.join(', '))}"><datalist id="tl">${S.tags.map(t => `<option value="${esc(t.tag)}">`).join('')}</datalist></label>
      <label class="f">Level<select id="f-lv">${[...Array(10)].map((_, i) => `<option ${row.level === i + 1 ? 'selected' : ''}>${i + 1}</option>`).join('')}</select></label></div>
    <label class="f">Notes<input class="input" id="f-notes" dir="auto" value="${esc(row.notes || '')}"></label>
    <label class="switch"><input type="checkbox" id="f-star" ${row.starred ? 'checked' : ''}> Star this sentence</label>
    ${isNew ? '' : `<div><b>History</b> <span class="muted">${row.attempts ? `${row.correct} right out of ${row.attempts}` : 'not practised yet'}</span>
      <div class="feed" style="max-height:170px;overflow:auto;margin-top:6px">${hist.map(h => `<div class="it"><span class="dot ${h.correct ? 'y' : 'n'}">${ic(h.correct ? 'check' : 'x', 13)}</span><span style="flex:1">${when(h.ts)}</span><span class="muted">${esc(h.mode)}${h.ms ? ', ' + Math.round(h.ms / 1000) + ' s' : ''}</span></div>`).join('') || '<p class="muted">No attempts yet.</p>'}</div></div>`}`;
  const res = await modal({title: isNew ? 'Add sentence' : 'Edit sentence', wide: true, body, actions: [!isNew && {label: 'Delete', cls: 'danger', value: 'delete'}, {label: 'Cancel', value: null},
    {label: 'Save', cls: 'primary', collect: el => { const no = $('#f-no', el).value.trim(); if (!no) { toast('Write the sentence first.', 'bad'); return false; }
      return {norwegian: no, english: $('#f-en', el).value.trim(), tags: $('#f-tags', el).value, level: +$('#f-lv', el).value, notes: $('#f-notes', el).value, starred: $('#f-star', el).checked}; }}].filter(Boolean)});
  if (!res) return;
  if (res === 'delete') { if (await confirmBox('Delete sentence', 'This also removes its practice history.', 'Delete', true)) { await api('bulk', {method: 'POST', body: {action: 'delete', ids: [row.id]}}); toast('Deleted'); vLibrary(); } return; }
  if (isNew) await api('sentences', {method: 'POST', body: res}); else await api('sentences/' + row.id, {method: 'PUT', body: res});
  toast('Saved', 'ok'); vLibrary();
}


Object.assign(ACT, {
  lstatus: b => { L.status = b.dataset.v; return libReload(); },
  lclear: b => { const k = b.dataset.k, is = x => k === x || k === 'all';
    if (is('q')) L.q = ''; if (is('status')) L.status = ''; if (is('tags')) L.tags = []; if (is('level')) L.lmin = L.lmax = ''; if (is('deck')) L.deck = ''; if (is('audio')) L.audio = '';
    $('#lq').value = L.q; $$('[data-chg=lib]').forEach(e => e.value = L[e.dataset.k] ?? ''); drawTopics('lib'); return libReload(); },
  audioshown: () => audioDialog({all_matching: true, filter: libFilter()}),
  page: async b => { L.page += +b.dataset.v; await loadLib(); $('#libBody')?.scrollIntoView({block: 'nearest'}); },
  selall: () => { L.all = true; drawLib(); },
  selnone: () => { L.all = false; L.sel.clear(); drawLib(); },
  star: async b => { const r = L.data.rows.find(x => x.id == b.dataset.id); await api('sentences/' + r.id, {method: 'PUT', body: {starred: !r.starred}}); return loadLib(); },
  edit: b => sentenceDialog(L.data.rows.find(x => x.id == b.dataset.id)),
  deckedit: b => deckDialog((S.view === 'anki' ? A : L).data.rows.find(x => x.id == b.dataset.id)),
  addsent: () => sentenceDialog(null),
  ankiall: () => openAnki({all_matching: true, filter: libFilter()}),
  bulk: b => libBulk(b.dataset.a)
});
/* "all matching" as a set of numbers, to take single ones out of it */
const idsOf = async target => new Set((await api('bulk', {method: 'POST', body: {action: 'ids', ...target}})).ids);
async function libBulk(a) {
  const target = libTarget(); let value = null;
  if (a === 'anki') return openAnki(target);
  if (a === 'set_level') { value = await askLevel(); if (!value) return; }
  if (['add_tags', 'remove_tags', 'set_tags'].includes(a)) { value = await askText({add_tags: 'Add topic', remove_tags: 'Remove topic', set_tags: 'Replace topics'}[a], 'Topics (separate with commas)', '', S.tags.map(t => t.tag)); if (value === null || value === false) return; }
  if (a === 'delete' && !await confirmBox('Delete sentences', 'The selected sentences and their practice history will be deleted for good.', 'Delete', true)) return;
  if (a === 'reset_progress' && !await confirmBox('Reset progress', 'Attempts and review dates of the selected sentences will be cleared.', 'Reset', true)) return;
  if (a === 'audio') return audioDialog(target);
  if (a === 'drill') return drillDialog(target);
  if (a === 'undeck') { if (await deckForget(target, L.all ? L.data.total : L.sel.size)) return libReload(); return; }
  if (a === 'practice') {
    const ids = (await api('bulk', {method: 'POST', body: {action: 'ids', ...target}})).ids;
    const q = await api('practice/queue', {method: 'POST', body: {ids, strategy: 'random', count: 0}}); return beginSession(q.rows);
  }
  const r = await api('bulk', {method: 'POST', body: {action: a, value, ...target}}); toast(`${r.affected} sentence${r.affected === 1 ? '' : 's'} updated`, 'ok'); L.sel.clear(); L.all = false; vLibrary();
}
TOPICS.lib = {st: L, changed: libReload};
ACT.sort = b => { const k = b.dataset.sort; L.dir = L.sort === k && L.dir === 'asc' ? 'desc' : 'asc'; L.sort = k; const o = $('#lsort'); if (o) o.value = L.sort + ':' + L.dir; return loadLib(); };
INP.libq = el => { L.q = el.value; return libReload(); };
Object.assign(CHG, {
  libsort: el => { [L.sort, L.dir] = el.value.split(':'); L.page = 1; return loadLib(); },
  lib: el => { L[el.dataset.k] = el.value; return libReload(); },
  libsize: el => { L.size = +el.value; L.page = 1; return loadLib(); },
  bulkmore: el => { const a = el.value; el.value = ''; if (a) return libBulk(a); },
  sel: async el => { const id = +el.dataset.id, on = el.checked; if (L.all) { L.sel = await idsOf(libTarget()); L.all = false; } on ? L.sel.add(id) : L.sel.delete(id); drawLib(); },
  selall: el => { L.all = false; L.data.rows.forEach(r => el.checked ? L.sel.add(r.id) : L.sel.delete(r.id)); drawLib(); }
});

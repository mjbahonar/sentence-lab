'use strict';
/* Library view: browse, search, edit and bulk-edit sentences.
   Needs: shell.js, practice_setup.js (beginSession) */
const L = {q: '', lmin: '', lmax: '', tags: '', status: '', sort: 'id', dir: 'asc', page: 1, size: 25, sel: new Set(), all: false, data: null, stats: null};
const LSORTS = [['id:asc', 'Oldest first'], ['id:desc', 'Newest first'], ['norwegian:asc', 'Norwegian A–Z'], ['level:asc', 'Level, easy first'], ['level:desc', 'Level, hard first'],
  ['accuracy:asc', 'Weakest first'], ['accuracy:desc', 'Strongest first'], ['last_at:desc', 'Practised recently'], ['due_at:asc', 'Next review']];
const libFilter = () => ({q: L.q, lmin: L.lmin, lmax: L.lmax, tags: L.tags, status: L.status});
async function vLibrary() {
  const [t, st] = await Promise.all([api('tags'), api('stats')]); S.tags = t.tags; L.stats = st;
  const chips = [['', 'All', st.total], ['new', 'New', st.new], ['learning', 'Learning', st.learning], ['mastered', 'Mastered', st.mastered], ['due', 'Due', st.due], ['missed', 'Missed', st.missed], ['starred', 'Starred', st.starred]];
  const lv = v => `<option value="">${v}</option>` + [...Array(10)].map((_, i) => `<option value="${i + 1}">${i + 1}</option>`).join('');
  const stat = `<div class="statusbar" id="lstat">${chips.map(c => `<button class="chip ${L.status === c[0] ? 'on' : ''}" data-act="lstatus" data-v="${c[0]}"><span>${c[1]}</span><span class="n">${c[2]}</span></button>`).join('')}</div>`;
  const search = `<div class="grow">${ic('search', 18)}<input class="input" id="lq" data-inp="libq" placeholder="Search Norwegian, English or tags" value="${esc(L.q)}"></div>`;
  const level = `<label class="row" style="gap:6px">Level<select data-chg="lib" data-k="lmin">${lv('min')}</select>–<select data-chg="lib" data-k="lmax">${lv('max')}</select></label>`;
  const topic = `<select data-chg="lib" data-k="tags" aria-label="Topic"><option value="">All topics</option>${S.tags.map(x => `<option value="${esc(x.tag)}">${esc(x.tag)} (${x.n})</option>`).join('')}</select>`;
  const sort = `<select data-chg="libsort" aria-label="Sort by">${LSORTS.map(o => `<option value="${o[0]}" ${L.sort + ':' + L.dir === o[0] ? 'selected' : ''}>${o[1]}</option>`).join('')}</select>`;
  const tools = `<button class="btn primary" data-act="addsent">${ic('plus', 16)} Add sentence</button>
     <button class="btn" data-act="ankiall" title="Make an Anki deck from the sentences shown">${ic('cards', 16)} Anki deck</button>
     <a class="btn" id="expcsv" href="#">${ic('download', 16)} Export CSV</a>`;
  $('#view').innerHTML = cols(`<div class="psearch">${search}</div>` + fold('l-status', 'Show', stat) + fold('l-filter', 'Filter and sort', `<div class="fgrid">${level}<label class="f">Topic${topic}</label><label class="f">Sort by${sort}</label></div>`),
      `<div class="toolbar">${tools}</div><div id="libBody"></div>`);
  $$('[data-chg=lib]').forEach(e => e.value = L[e.dataset.k] ?? '');
  await loadLib();
}
async function loadLib() {
  const p = {...libFilter(), sort: L.sort, dir: L.dir, page: L.page, size: L.size};
  L.data = await api('sentences', {params: p}); if (L.page > L.data.pages) { L.page = L.data.pages; return loadLib(); }
  const ex = $('#expcsv'); if (ex) ex.href = '/api/export?' + new URLSearchParams({db: S.db, format: 'csv', ...libFilter()});
  drawLib();
}
function drawLib() {
  const d = L.data, rows = d.rows, nSel = L.all ? d.total : L.sel.size, allOnPage = rows.length && rows.every(r => L.sel.has(r.id));
  const th = (k, label) => `<th data-act="sort" data-sort="${k}">${label}${L.sort === k ? (L.dir === 'asc' ? ' ▲' : ' ▼') : ''}</th>`;
  const bulk = nSel ? `<div class="bulk"><b>${nSel} selected</b>${!L.all && allOnPage && d.total > rows.length ? `<a data-act="selall">Select all ${d.total} matching</a>` : ''}${L.all ? '<a data-act="selnone">Clear selection</a>' : ''}
    <span style="flex:1"></span>${[['set_level', 'Set level'], ['add_tags', 'Add tag'], ['remove_tags', 'Remove tag'], ['set_tags', 'Replace tags'], ['star', 'Star'], ['unstar', 'Unstar'], ['due_now', 'Make due now'], ['reset_progress', 'Reset progress'], ['audio', 'Make audio'], ['anki', 'Anki deck'], ['practice', 'Practise these']].map(b => `<button class="btn" data-act="bulk" data-a="${b[0]}">${b[1]}</button>`).join('')}<button class="btn danger" data-act="bulk" data-a="delete">${ic('trash', 15)} Delete</button></div>` : '';
  $('#libBody').innerHTML = `${bulk}${rows.length ? `<div class="tblwrap lib"><table class="tbl"><thead><tr><th><input type="checkbox" data-chg="selall" ${allOnPage ? 'checked' : ''} aria-label="Select page"></th>${th('norwegian', 'Norwegian')}${th('english', 'English')}<th>Topics</th>${th('level', 'Level')}${th('accuracy', 'Accuracy')}${th('box', 'Status')}${th('last_at', 'Last practised')}${th('due_at', 'Next review')}<th>Audio</th><th></th></tr></thead><tbody>
    ${rows.map(r => { const [sc, sl] = statusOf(r), isDue = r.attempts && r.due_at <= Date.now() / 1000; return `<tr class="${L.all || L.sel.has(r.id) ? 'sel' : ''}"><td><input type="checkbox" data-chg="sel" data-id="${r.id}" ${L.all || L.sel.has(r.id) ? 'checked' : ''} aria-label="Select"></td>
      <td class="nor"><div class="row" style="gap:4px;flex-wrap:nowrap"><button class="icon-btn sm" data-play="${esc(r.norwegian)}" data-lang="no" aria-label="Play">${ic('volume', 16)}</button><span>${nwords(r.norwegian)}</span></div></td><td class="en">${r.english ? `<div class="row" style="gap:4px;flex-wrap:nowrap"><button class="icon-btn sm" data-play="${esc(r.english)}" data-lang="en" aria-label="Play English">${ic('volume', 16)}</button><span>${esc(r.english)}</span></div>` : ''}</td>
      <td>${r.tags.map(t => `<span class="chip" style="margin:1px">${esc(t)}</span>`).join('')}</td><td>${lvPill(r.level)}</td>
      <td>${r.attempts ? `${r.accuracy}% <span class="muted">(${r.correct}/${r.attempts})</span>` : '–'}</td><td><span class="pill ${sc}">${sl}</span>${isDue ? ' <span class="pill due">Due</span>' : ''}</td>
      <td class="muted">${ago(r.last_at)}</td><td class="muted">${r.attempts ? dueIn(r.due_at) : '–'}</td>
      <td title="Norwegian / English audio saved"><i class="adot ${r.audio.no ? 'y' : ''}"></i><i class="adot ${r.audio.en ? 'y' : ''}" ${r.audio.en === null ? 'style="opacity:.25"' : ''}></i></td>
      <td style="white-space:nowrap"><button class="icon-btn sm ${r.starred ? 'on' : ''}" data-act="star" data-id="${r.id}" aria-label="Star">${ic('star', 16)}</button><button class="icon-btn sm" data-act="edit" data-id="${r.id}" aria-label="Edit">${ic('edit', 16)}</button></td></tr>`; }).join('')}</tbody></table></div>
    <div class="pager"><span>${d.total} sentence${d.total === 1 ? '' : 's'} · page ${d.page} of ${d.pages}</span><span class="row"><select data-chg="lib" data-k="size">${[25, 50, 100, 200].map(n => `<option value="${n}" ${L.size === n ? 'selected' : ''}>${n} per page</option>`).join('')}</select><button class="btn sm" data-act="page" data-v="-1" ${d.page <= 1 ? 'disabled' : ''}>Previous</button><button class="btn sm" data-act="page" data-v="1" ${d.page >= d.pages ? 'disabled' : ''}>Next</button></span></div>`
    : '<div class="card empty"><h3>No sentences found</h3><p class="muted">Change the filters, or add and import sentences.</p></div>'}`;
  markWords($('#libBody'));
}
async function sentenceDialog(row) {
  const isNew = !row; row = row || {norwegian: '', english: '', tags: [], level: 1, starred: 0, notes: ''};
  let hist = []; if (!isNew) hist = (await api(`sentences/${row.id}/history`)).history;
  const body = `<label class="f">Norwegian<textarea id="f-no" rows="2">${esc(row.norwegian)}</textarea></label><label class="f">English<textarea id="f-en" rows="2">${esc(row.english)}</textarea></label>
    <div class="row" style="align-items:flex-end"><label class="f" style="flex:1">Topics (separate with commas)<input class="input" id="f-tags" list="tl" value="${esc(row.tags.join(', '))}"><datalist id="tl">${S.tags.map(t => `<option value="${esc(t.tag)}">`).join('')}</datalist></label>
      <label class="f">Level<select id="f-lv">${[...Array(10)].map((_, i) => `<option ${row.level === i + 1 ? 'selected' : ''}>${i + 1}</option>`).join('')}</select></label></div>
    <label class="f">Notes<input class="input" id="f-notes" value="${esc(row.notes || '')}"></label>
    <label class="switch"><input type="checkbox" id="f-star" ${row.starred ? 'checked' : ''}> Star this sentence</label>
    ${isNew ? '' : `<div><b>History</b> <span class="muted">${row.attempts ? `${row.correct} right out of ${row.attempts}` : 'not practised yet'}</span>
      <div class="feed" style="max-height:170px;overflow:auto;margin-top:6px">${hist.map(h => `<div class="it"><span class="dot ${h.correct ? 'y' : 'n'}">${ic(h.correct ? 'check' : 'x', 13)}</span><span style="flex:1">${when(h.ts)}</span><span class="muted">${esc(h.mode)}${h.ms ? ', ' + Math.round(h.ms / 1000) + ' s' : ''}</span></div>`).join('') || '<p class="muted">No attempts yet.</p>'}</div></div>`}`;
  const res = await modal({title: isNew ? 'Add sentence' : 'Edit sentence', wide: true, body, actions: [!isNew && {label: 'Delete', cls: 'danger', value: 'delete'}, {label: 'Cancel', value: null},
    {label: 'Save', cls: 'primary', collect: el => { const no = $('#f-no', el).value.trim(); if (!no) { toast('Write the Norwegian sentence first.', 'bad'); return false; }
      return {norwegian: no, english: $('#f-en', el).value.trim(), tags: $('#f-tags', el).value, level: +$('#f-lv', el).value, notes: $('#f-notes', el).value, starred: $('#f-star', el).checked}; }}].filter(Boolean)});
  if (!res) return;
  if (res === 'delete') { if (await confirmBox('Delete sentence', 'This also removes its practice history.', 'Delete', true)) { await api('bulk', {method: 'POST', body: {action: 'delete', ids: [row.id]}}); toast('Deleted'); vLibrary(); } return; }
  if (isNew) await api('sentences', {method: 'POST', body: res}); else await api('sentences/' + row.id, {method: 'PUT', body: res});
  toast('Saved', 'ok'); vLibrary();
}


Object.assign(ACT, {
  lstatus: b => { L.status = b.dataset.v; L.page = 1; L.sel.clear(); L.all = false; $$('#lstat .chip').forEach(c => c.classList.toggle('on', c.dataset.v === L.status)); loadLib(); },
  page: b => { L.page += +b.dataset.v; loadLib(); },
  selall: () => { L.all = true; drawLib(); },
  selnone: () => { L.all = false; L.sel.clear(); drawLib(); },
  star: async b => { const r = L.data.rows.find(x => x.id == b.dataset.id); await api('sentences/' + r.id, {method: 'PUT', body: {starred: !r.starred}}); loadLib(); },
  edit: b => sentenceDialog(L.data.rows.find(x => x.id == b.dataset.id)),
  addsent: () => sentenceDialog(null),
  ankiall: () => openAnki({all_matching: true, filter: libFilter()}),
  bulk: async b => {
    const a = b.dataset.a, target = L.all ? {all_matching: true, filter: libFilter()} : {ids: [...L.sel]}; let value = null;
    if (a === 'anki') return openAnki(target);
    if (a === 'set_level') { value = await askLevel(); if (!value) return; }
    if (['add_tags', 'remove_tags', 'set_tags'].includes(a)) { value = await askText({add_tags: 'Add tag', remove_tags: 'Remove tag', set_tags: 'Replace tags'}[a], 'Tags (separate with commas)', '', S.tags.map(t => t.tag)); if (value === null || value === false) return; }
    if (a === 'delete' && !await confirmBox('Delete sentences', 'The selected sentences and their practice history will be deleted for good.', 'Delete', true)) return;
    if (a === 'reset_progress' && !await confirmBox('Reset progress', 'Attempts and review dates of the selected sentences will be cleared.', 'Reset', true)) return;
    if (a === 'practice' || a === 'audio') {
      const ids = (await api('bulk', {method: 'POST', body: {action: 'ids', ...target}})).ids;
      if (a === 'practice') { const q = await api('practice/queue', {method: 'POST', body: {ids, strategy: 'random', count: 0}}); return beginSession(q.rows); }
      const r = await api('audio/generate', {method: 'POST', body: {ids, langs: ['no', 'en'], engine: P.engine === 'browser' ? 'auto' : P.engine, voice: P.voice}}); toast(r.total ? `Generating ${r.total} audio files in the background` : 'Audio already exists', 'ok'); if (r.total) pollAudio(); return;
    }
    const r = await api('bulk', {method: 'POST', body: {action: a, value, ...target}}); toast(`${r.affected} sentence${r.affected === 1 ? '' : 's'} updated`, 'ok'); L.sel.clear(); L.all = false; vLibrary();
  }
});
ACT.sort = b => { const k = b.dataset.sort; L.dir = L.sort === k && L.dir === 'asc' ? 'desc' : 'asc'; L.sort = k; loadLib(); };
INP.libq = el => { L.q = el.value; L.page = 1; L.sel.clear(); L.all = false; loadLib(); };
Object.assign(CHG, {
  libsort: el => { [L.sort, L.dir] = el.value.split(':'); L.page = 1; loadLib(); },
  lib: el => { L[el.dataset.k] = el.dataset.k === 'size' ? +el.value : el.value; L.page = 1; L.sel.clear(); L.all = false; loadLib(); },
  sel: el => { const id = +el.dataset.id; el.checked ? L.sel.add(id) : L.sel.delete(id); if (L.all) { L.all = false; L.data.rows.forEach(r => r.id !== id && L.sel.add(r.id)); } drawLib(); },
  selall: el => { L.all = false; L.data.rows.forEach(r => el.checked ? L.sel.add(r.id) : L.sel.delete(r.id)); drawLib(); }
});

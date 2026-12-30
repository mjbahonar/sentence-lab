'use strict';
/* Page frame, navigation and routing between views.
   Needs: util.js, state.js, ui.js */
/* the mark of the app: a flask with lines of text in it */
const logo = (w = 30) => `<svg class="logo" viewBox="0 0 32 32" width="${w}" height="${w}" aria-hidden="true"><rect width="32" height="32" rx="8" fill="var(--fjord)"/><path d="M12.5 6h7M14 6v7.2L8.3 23a2 2 0 0 0 1.7 3h12a2 2 0 0 0 1.7-3L18 13.2V6" fill="none" stroke="var(--on-fjord)" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><path d="M13.6 18h4.8M12 22h8" stroke="var(--on-fjord)" stroke-width="2" stroke-linecap="round"/></svg>`;
function renderShell() {
  $('#app').innerHTML = `<div class="app"><aside class="side"><div class="brand">${logo()}<span>Sentence Lab</span></div>
    <nav class="nav">${NAV.filter(n => n[0] !== 'words' || dictOn()).map(n => `<a href="#/${n[0]}" data-v="${n[0]}">${ic(n[2])}<span>${n[1]}</span></a>`).join('')}</nav>
    <div class="foot">v${esc(S.info.version || '')}</div></aside>
    <main class="main"><div class="top"><h1 id="ptitle"></h1><button id="auchip" class="auchip" data-act="auopen" title="Audio being made: click for details" hidden></button><div class="dbbar">${S.db ? `<button class="langchip" data-act="dblang" data-n="${esc(S.db)}" title="The languages of this database: click to change">${esc(pairName(LX.db))}</button>` : ''}${dbPicker()}</div></div><div id="view"></div></main></div>`;
  drawAudio();
}
function dbPicker() {
  return `<span class="muted">${ic('database', 18)}</span><select id="dbsel" data-chg="dbsel" aria-label="Database">${S.dbs.map(d => `<option ${d.name === S.db ? 'selected' : ''}>${esc(d.name)}</option>`).join('')}<option value="__new">+ New database…</option></select>`;
}
const TITLES = {dashboard: 'Dashboard', practice: 'Practice', library: 'Library', words: 'Words', anki: 'Anki decks', import: 'Import', settings: 'Settings'};
function go(v) { if (location.hash !== '#/' + v) location.hash = '#/' + v; else route(); }
/* A view waits for the server, and meanwhile another page or database may be opened. `const here = onPage('library')` before
   the waiting, and `if (!here()) return` after it: the late answer is then not drawn over the new page. */
let PAGE = 0;
const onPage = v => { const n = PAGE; return () => n === PAGE && S.view === v; };
async function route() {
  const n = ++PAGE;
  const v = (location.hash.replace(/^#\/?/, '') || 'dashboard').split('/')[0];
  S.view = TITLES[v] ? v : 'dashboard';
  $$('.nav a').forEach(a => a.classList.toggle('on', a.dataset.v === S.view));
  if (!S.db) return renderWelcome();
  $('#ptitle').textContent = TITLES[S.view];
  $('#view').innerHTML = '<div class="loading"><div class="spin"></div></div>';
  try { await ({dashboard: vDashboard, practice: vPractice, library: vLibrary, words: vWords, anki: vAnki, import: vImport, settings: vSettings})[S.view](); }
  catch (e) { if (n === PAGE) $('#view').innerHTML = `<div class="card empty"><h3>Something went wrong</h3><p class="muted">${esc(e.message)}</p><button class="btn" data-act="reload">Try again</button></div>`; }
}
/* the running session is no longer valid; Practice may have been opened while the server was busy: then draw it afresh */
function dropSes() { shStop(); SES = null; if (S.view === 'practice') route(); }
/* another database (or an older state of this one): nothing that was selected or being practised belongs to it */
function leaveDb() { AU.stop(); shStop(); micOff(); SES = null; L.page = A.page = 1; L.all = A.all = false; L.sel.clear(); A.sel.clear(); A.pv = null; }
async function refreshDbs() { const i = await api('info'); S.info = i; S.dbs = i.dbs; if (!S.dbs.find(d => d.name === S.db)) S.db = S.dbs[0]?.name || null; LS.set('db', S.db); }
function renderWelcome() {
  $('#ptitle').textContent = 'Welcome';
  $('#view').innerHTML = `<div class="card empty" style="max-width:560px;margin:30px auto"><div>${logo(52)}</div><h3>Welcome! Create your first database</h3>
    <p class="muted">A database holds the sentences of one language and your progress. Choose the language, then import your sentences or write them yourself.</p>
    <button class="btn primary lg" data-act="newdb">${ic('plus')} Create database</button></div>`;
}
async function createDbDialog() {
  const t = S.db ? LX.t : 'en', s = S.db ? LX.s : '';
  const auto = c => { const n = 'My ' + LX.name(c); let x = n, i = 2; while (S.dbs.some(d => d.name.toLowerCase() === x.toLowerCase())) x = `${n} ${i++}`; return x; };
  const v = await modal({title: 'New database', body: `${langFields(t, s)}<label class="f">Name<input class="input" id="mv" value="${esc(auto(t))}" maxlength="40"><span class="hint">Every database keeps its own languages, sentences and progress.</span></label>`,
    onOpen: el => { let last = auto(t); langNote(el); $('#lt', el).addEventListener('change', () => {
      const m = $('#mv', el), n = auto($('#lt', el).value); if (!m.value.trim() || m.value === last) m.value = last = n;
      if ($('#ls', el).value === $('#lt', el).value) $('#ls', el).value = ''; langNote(el); }); },
    actions: [{label: 'Cancel', value: null}, {label: 'Create', cls: 'primary', collect: el => { const l = langPick(el), name = $('#mv', el).value.trim(); if (!name) toast('Give the database a name.', 'bad'); return l && name ? {name, ...l} : false; }}]});
  if (!v) return false;
  const r = await api('dbs', {method: 'POST', body: v}); leaveDb();
  S.db = r.name; LS.set('db', S.db); await refreshDbs(); renderShell(); toast('Database created. Now add your sentences.', 'ok'); go('import'); return true;
}


Object.assign(ACT, {
  reload: () => route(),
  goimport: () => go('import'),
  godash: () => go('dashboard'),
  newdb: () => createDbDialog(),
  gopractice: () => { SES = null; go('practice'); },
  golib: () => go('library')
});
Object.assign(CHG, {
  dbsel: async el => { if (el.value === '__new') { el.value = S.db; return createDbDialog(); } S.db = el.value; LS.set('db', S.db); leaveDb(); renderShell(); route(); }
});

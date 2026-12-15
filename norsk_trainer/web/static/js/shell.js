'use strict';
/* Page frame, navigation and routing between views.
   Needs: util.js, state.js, ui.js */
const flag = '<svg viewBox="0 0 22 16" width="32" height="23" aria-hidden="true"><rect width="22" height="16" rx="2.5" fill="#ba0c2f"/><path d="M0 8h22M8 0v16" stroke="#fff" stroke-width="4"/><path d="M0 8h22M8 0v16" stroke="#00205b" stroke-width="2"/></svg>';
function renderShell() {
  $('#app').innerHTML = `<div class="app"><aside class="side"><div class="brand">${flag}<span>Norsk Trainer</span></div>
    <nav class="nav">${NAV.filter(n => n[0] !== 'words' || P.dict).map(n => `<a href="#/${n[0]}" data-v="${n[0]}">${ic(n[2])}<span>${n[1]}</span></a>`).join('')}</nav>
    <div class="foot">v${esc(S.info.version || '')}</div></aside>
    <main class="main"><div class="top"><h1 id="ptitle"></h1><button id="auchip" class="auchip" data-act="auopen" title="Audio being made: click for details" hidden></button><div class="dbbar">${dbPicker()}</div></div><div id="view"></div></main></div>`;
  drawAudio();
}
function dbPicker() {
  return `<span class="muted">${ic('database', 18)}</span><select id="dbsel" data-chg="dbsel" aria-label="Database">${S.dbs.map(d => `<option ${d.name === S.db ? 'selected' : ''}>${esc(d.name)}</option>`).join('')}<option value="__new">+ New database…</option></select>`;
}
const TITLES = {dashboard: 'Dashboard', practice: 'Practice', library: 'Library', words: 'Words', anki: 'Anki decks', import: 'Import', settings: 'Settings'};
function go(v) { if (location.hash !== '#/' + v) location.hash = '#/' + v; else route(); }
async function route() {
  const v = (location.hash.replace(/^#\/?/, '') || 'dashboard').split('/')[0];
  S.view = TITLES[v] ? v : 'dashboard';
  $$('.nav a').forEach(a => a.classList.toggle('on', a.dataset.v === S.view));
  if (!S.db) return renderWelcome();
  $('#ptitle').textContent = TITLES[S.view];
  $('#view').innerHTML = '<div class="loading"><div class="spin"></div></div>';
  try { await ({dashboard: vDashboard, practice: vPractice, library: vLibrary, words: vWords, anki: vAnki, import: vImport, settings: vSettings})[S.view](); }
  catch (e) { $('#view').innerHTML = `<div class="card empty"><h3>Something went wrong</h3><p class="muted">${esc(e.message)}</p><button class="btn" data-act="reload">Try again</button></div>`; }
}
async function refreshDbs() { const i = await api('info'); S.info = i; S.dbs = i.dbs; if (!S.dbs.find(d => d.name === S.db)) S.db = S.dbs[0]?.name || null; LS.set('db', S.db); }
function renderWelcome() {
  $('#ptitle').textContent = 'Welcome';
  $('#view').innerHTML = `<div class="card empty" style="max-width:560px;margin:30px auto"><div>${flag}</div><h3>Velkommen! Create your first database</h3>
    <p class="muted">A database holds your sentences and your progress. Create one, then import your Excel file into it.</p>
    <button class="btn primary lg" data-act="newdb">${ic('plus')} Create database</button></div>`;
}
async function createDbDialog() {
  const name = await modal({title: 'New database', body: `<label class="f">Name<span class="hint">For example "Norwegian A1". Every database keeps its own sentences and progress.</span><input class="input" id="mv" value="My Norwegian" maxlength="40"></label>`,
    actions: [{label: 'Cancel', value: null}, {label: 'Create', cls: 'primary', collect: el => $('#mv', el).value.trim() || false}]});
  if (!name) return false;
  const r = await api('dbs', {method: 'POST', body: {name}});
  S.db = r.name; LS.set('db', S.db); await refreshDbs(); renderShell(); toast('Database created. Now import your Excel file.', 'ok'); go('import'); return true;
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
  dbsel: async el => { if (el.value === '__new') { el.value = S.db; return createDbDialog(); } S.db = el.value; LS.set('db', S.db); SES = null; L.page = A.page = 1; L.all = A.all = false; L.sel.clear(); A.sel.clear(); route(); }
});

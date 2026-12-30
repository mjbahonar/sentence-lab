'use strict';
/* Programs and folders: everything that can be downloaded or that already is on the computer (extras.py).
   Shown in Settings, in a window on the first start, and where something is missing. Every .setupbox shows the same state.
   Needs: ui.js */
const SU = {st: null, dict: null, timer: null};
const suGb = n => n >= 1e9 ? (n / 1e9).toFixed(1) + ' GB' : Math.round(n / 1e6) + ' MB';
const suItem = id => SU.st.job.items.find(x => x.id === id);
const suBusy = id => ['waiting', 'running'].includes(suItem(id)?.state);

async function suLoad() {
  const was = SU.st; SU.st = await api('setup'); suDraw(); suWatch();
  if (!SU.dict) api('dict/status').then(d => { SU.dict = d; suDraw(); }).catch(() => {});
  if (was && !!was.edge.ok !== !!SU.st.edge.ok) await suInfo();
}
async function suInfo() { try { await refreshDbs(); } catch { /* shown again with the next page */ } }
/* while something is downloading: ask every second; at the end look again at what is there */
function suWatch() {
  clearTimeout(SU.timer); if (!SU.st?.job.running) return;
  SU.timer = setTimeout(async () => {
    const done = () => SU.st.job.items.filter(x => ['done', 'failed', 'stopped'].includes(x.state)).length, before = done();
    try { SU.st.job = await api('setup/job'); } catch { return suWatch(); }
    if (SU.st.job.running && done() === before) { suDraw(); return suWatch(); }
    const failed = SU.st.job.items.find(x => x.state === 'failed'); await suLoad(); await suInfo();
    if (!SU.st.job.running) {
      toast(failed ? 'Something could not be installed. See Settings → Programs and folders.' : 'Ready to use', failed ? 'bad' : 'ok');
    }
  }, 1000);
}

function suRow({title, text, state, buttons = '', id}) {
  return `<div class="surow"><div class="sutext"><b>${title}</b> ${state}<p class="hint">${text}</p>${id ? suNow(id) : ''}</div><div class="row subtns">${buttons}</div></div>`;
}
/* how the download of an item goes */
function suNow(id) {
  const j = suItem(id);
  return !j ? '' : j.state === 'waiting' ? '<p class="hint">Waiting…</p>'
    : j.state === 'running' ? `<div class="suprog"><div class="bar ${j.percent === null ? 'go' : ''}"><i style="width:${j.percent ?? 30}%"></i></div><span class="hint" dir="ltr">${j.percent === null ? esc(j.line || 'Starting…') : j.percent + '%'}</span></div>`
    : j.state === 'failed' ? `<p class="hint subad">${esc(j.error)}</p>` : j.state === 'stopped' ? '<p class="hint">Stopped.</p>' : '';
}
const suYes = t => `<span class="pill mastered">${t}</span>`, suNo = t => `<span class="pill">${t}</span>`;
const suGet = (id, label, first) => suBusy(id) ? '' : `<button class="btn sm ${first ? 'primary' : ''}" data-act="su-get" data-id="${id}">${ic('download', 14)} ${label}</button>`;
const suPath = (key, label) => `<button class="btn sm" data-act="su-path" data-key="${key}">${label}</button>`;
const suCode = p => p ? `<code>${esc(p)}</code>` : '';

/* "tiny" (Whisper) and "tinyasr" (Telegram) are two different models: always shown with their full name */
const suName = m => m === 'tinyasr' ? 'TinyASR' : m.startsWith('nb-whisper-') ? 'NB-Whisper ' + m.slice(11) : 'Whisper ' + m;
const SU_NOTES = {tiny: 'fastest, rough', base: 'fast, mishears a lot', small: 'quick, mishears more', medium: 'accurate, slow', 'large-v3-turbo': 'hears best for its speed', 'large-v3': 'best quality, slowest',
  'nb-whisper-medium': 'only for Norwegian, from the National Library of Norway', tinyasr: 'small and quick, by Telegram: only Norwegian, English and Persian; weak with an accent'};
/* the model a language uses now: the chosen one if it is here, else the automatic one */
const suHas = m => !!m && SU.st.models.list.some(x => x.ok && x.name === m);
const suAuto = l => { const a = SU.st.models.auto; return l in a ? a[l] : a['']; };
const suModelOf = l => suHas(P.models[l]) ? P.models[l] : suAuto(l);
function suModels() {
  const m = SU.st.models, langs = srLangs(), fits = (x, l) => x.ok && (!m.knows[x.name] || m.knows[x.name].includes(l)) && (l === 'no' || !x.name.startsWith('nb-whisper-') || x.name === P.models[l]);
  const row = x => { const id = 'model:' + x.name, used = x.ok ? langs.filter(l => suModelOf(l) === x.name).map(l => esc(LX.name(l))).join(', ') : '';
    return `<div class="sumodel"><span class="pill ${x.ok ? 'mastered' : ''}" aria-hidden="true">${x.ok ? '✓' : '–'}</span><div class="sutext"><b>${esc(suName(x.name))}</b> <span class="hint">${[x.size && suGb(x.size), SU_NOTES[x.name] || 'your own model'].filter(Boolean).join(' · ')}</span>${used ? ` <span class="suused">Used for ${used}</span>` : ''}
      <p class="hint">${x.ok ? 'Downloaded: ' : 'Not downloaded. Goes to: '}<span dir="ltr">${esc(x.path)}</span></p>${suNow(id)}</div>${x.ok ? '' : suGet(id, 'Download')}</div>`; };
  const pick = l => { const own = P.models[l], auto = suAuto(l);
    return `<label for="srm-${esc(l)}">${esc(LX.name(l))}</label><div><select id="srm-${esc(l)}" data-chg="srmodel" data-l="${esc(l)}"><option value="">Automatic: ${auto ? esc(suName(auto)) : 'none for this language yet'}</option>${m.list.filter(x => fits(x, l)).map(x => `<option value="${esc(x.name)}" ${x.name === own ? 'selected' : ''}>${esc(suName(x.name))}</option>`).join('')}</select>${own && !suHas(own) ? `<p class="hint subad">${esc(suName(own))} was chosen, but it is not on this computer.${auto ? ` ${esc(suName(auto))} is used.` : ''}</p>` : ''}</div>`; };
  const more = m.list.filter(x => !x.ok), here = m.list.filter(x => x.ok);      /* those that are here first, the others folded away */
  const rest = !here.length || !more.length ? more.map(row).join('') : `<details class="sumore" ${SU.more || more.some(x => suItem('model:' + x.name)) ? 'open' : ''} ontoggle="SU.more = this.open"><summary>${more.length} more to download</summary>${more.map(row).join('')}</details>`;
  return `<div class="sumodels">${here.map(row).join('')}${rest}<div class="suuse"><b>Which model is used for each language</b><div class="sulangs">${langs.map(pick).join('')}</div></div></div>`;
}
function suHtml(only) {
  const s = SU.st; if (!s) return '<p class="hint muted">Looking at what is installed…</p>';
  const rows = {
    edge: () => suRow({id: 'edge', title: 'Natural voices', state: s.edge.ok ? suYes('Installed') : suNo('Not installed'),
      text: `edge-tts${s.edge.version ? ' ' + esc(s.edge.version) : ''}: free neural voices for 76 languages. Without it the app uses Google Translate.`,
      buttons: suGet('edge', s.edge.ok ? 'Update' : 'Install', !s.edge.ok)}),
    whisper: () => suRow({id: 'whisper', title: 'Speech recognition', state: s.whisper.ok ? suYes('Installed') : suNo('Not installed'),
      text: `faster-whisper${s.whisper.version ? ' ' + esc(s.whisper.version) : ''}: hears what you say, on your own computer. It also needs a model. ${s.whisper.ok ? 'Python: ' + suCode(s.whisper.python) : 'About 200 MB.'}`,
      buttons: suGet('whisper', s.whisper.ok ? 'Update' : 'Install', !s.whisper.ok) + suPath('whisper', 'Choose…')}),
    models: () => suRow({title: 'Speech models', state: s.models.list.some(m => m.ok) ? '' : suNo('None yet'),
      text: `They hear what you say. One is enough.<br>Folder${s.models.own ? ' (chosen by you)' : ' of the app'}: ${suCode(s.models.folder)}, ${suGb(s.models.free)} free. New models are downloaded there.`, buttons: '<button class="btn sm" data-act="su-open" data-what="models">Open folder</button>' + suPath('models', 'Choose folder…')})
      + suModels(),
    ffmpeg: () => suRow({id: 'ffmpeg', title: 'ffmpeg', state: s.ffmpeg.ok ? suYes('Found') : suNo('Not found'),
      text: `Slow playback and your own recordings in the MP3 drill. ${s.ffmpeg.ok ? suCode(s.ffmpeg.path) : 'About 40 MB.'}`, buttons: (s.ffmpeg.ok ? '' : suGet('ffmpeg', 'Install', true)) + suPath('ffmpeg', 'Choose…')}),
    dict: () => suRow({title: 'Norwegian dictionary', state: !SU.dict ? '<span class="hint">Looking…</span>' : SU.dict.ok ? suYes('Connected') : suNo('Not connected'),
      text: `${SU.dict?.ok ? SU.dict.files.map(f => esc(f.name)).join(', ') + ' in ' + suCode(SU.dict.folder) : 'For the Words page. It cannot be downloaded here: the app Anki Card Generator makes it. Choose its Cache folder.'}`, buttons: suPath('dict', 'Choose folder…')}),
    data: () => suRow({title: 'Your data', state: '', text: `Databases, backups and settings: ${suCode(s.data)}`, buttons: '<button class="btn sm" data-act="su-open">Open folder</button>'}),
    icon: () => !s.icon ? '' : suRow({title: 'App icon', state: '', text: 'Starts the app with one click. To pin it to the taskbar: press the Windows key, type Sentence Lab, right-click it, <b>Pin to taskbar</b>.',
      buttons: [['menu', 'Start menu'], ['desktop', 'Desktop']].map(p => `<label class="switch"><input type="checkbox" data-chg="su-icon" data-place="${p[0]}" ${s.icon[p[0]] ? 'checked' : ''}> ${p[1]}</label>`).join('')}),
  };
  const missing = ['edge', 'whisper', 'ffmpeg'].filter(k => (!only || only.includes(k)) && !s[k].ok && !suBusy(k));
  const top = s.job.running ? '<button class="btn sm" data-act="su-stop">Stop downloading</button>' : missing.length > 1 ? `<button class="btn primary" data-act="su-get" data-id="${missing.join(',')}">${ic('download', 16)} Install everything missing</button>` : '';
  return (top ? `<div class="row" style="margin-bottom:8px">${top}</div>` : '') + (only || Object.keys(rows)).map(k => rows[k]()).join('');
}
const suBox = only => `<div class="setupbox" data-only="${only ? only.join(',') : ''}">${suHtml(only)}</div>`;
function suDraw() {
  $$('.setupbox').forEach(el => {
    const at = el.contains(document.activeElement) ? $$('button,input,select', el).indexOf(document.activeElement) : -1;
    el.innerHTML = suHtml(el.dataset.only ? el.dataset.only.split(',') : null);
    if (at >= 0) $$('button,input,select', el)[at]?.focus({preventScroll: true});
  });
}

/* a window with all of it, or only some rows */
function setupDialog(title, text, only) {
  const w = modal({title, wide: true, body: `<p>${text}</p>${suBox(only)}`, actions: [{label: 'Close', cls: 'primary'}]});
  suLoad().catch(e => toast(e.message, 'bad')); return w;
}
/* the first start: the server already installs what is missing */
async function firstStart() {
  let d; try { d = await api('setup/first', {method: 'POST', body: {}}); } catch { return; }
  if (d.show) await setupDialog('Getting Sentence Lab ready', 'The free packages the app uses are being installed. You can close this window and start; it goes on in the background. Choose a speech model too if you want the app to hear you. You find all of this later in <b>Settings → Programs and folders</b>.');
}

Object.assign(ACT, {
  'su-get': async b => { SU.st.job = await api('setup/install', {method: 'POST', body: {items: b.dataset.id.split(',')}}); suDraw(); suWatch(); },
  'su-stop': async () => { SU.st.job = await api('setup/cancel', {method: 'POST', body: {}}); suDraw(); suWatch(); },
  'su-open': b => api('setup/open', {method: 'POST', body: {what: b.dataset.what || ''}}),
  'su-path': async b => {
    const key = b.dataset.key, s = SU.st, x = {
      models: ['Folder with the speech models', 'Each model has its own folder in it: Whisper with a file model.bin, TinyASR in tinyasr.', s.models.folder],
      whisper: ['Python with faster-whisper', 'Choose python.exe (or its folder) when faster-whisper is already installed in another Python.', s.whisper.python],
      ffmpeg: ['Your ffmpeg', 'Choose the ffmpeg program or its folder.', s.ffmpeg.path],
      dict: ['Dictionary folder', 'The Cache folder of Anki Card Generator (Meaning-Ankidroid), with the *.sqlite3 files.', SU.dict?.folder || SU.dict?.guess]}[key];
    const path = await modal({title: x[0], body: `<p class="muted">${x[1]}</p><label class="f">Place<div class="row" style="flex-wrap:nowrap"><input class="input" id="supath" dir="ltr" style="flex:1;min-width:0" value="${esc(x[2] || '')}"><button class="btn" type="button" data-act="su-browse" data-key="${key}">Browse…</button></div></label>`,
      actions: [{label: 'Cancel', value: null}, {label: 'Find automatically', value: ''}, {label: 'Save', cls: 'primary', collect: el => $('#supath', el).value.trim()}]});
    if (path === null) return;
    SU.st = await api('setup/path', {method: 'POST', body: {key, path}}); suDraw(); toast('Saved', 'ok');
    if (key === 'dict') { SU.dict = await api('dict/status'); suDraw(); W.marks.clear(); }
  },
  'su-browse': async b => { const el = $('#supath'), r = await api('setup/pick', {method: 'POST', body: {key: b.dataset.key, current: el.value}}); if (r.path) el.value = r.path; }
});
CHG['su-icon'] = async el => {
  try { SU.st.icon = (await api('setup/icon', {method: 'POST', body: {place: el.dataset.place, on: el.checked}})).icon; toast(el.checked ? 'Icon added' : 'Icon removed', 'ok'); }
  finally { suDraw(); }
};

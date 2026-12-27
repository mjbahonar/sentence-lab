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
      if (S.view === 'settings') drawSpeech();
    }
  }, 1000);
}

function suRow({title, text, state, buttons = '', id}) {
  const j = id && suItem(id);
  const now = !j ? '' : j.state === 'waiting' ? '<p class="hint">Waiting…</p>'
    : j.state === 'running' ? `<div class="suprog"><div class="bar ${j.percent === null ? 'go' : ''}"><i style="width:${j.percent ?? 30}%"></i></div><span class="hint" dir="ltr">${j.percent === null ? esc(j.line || 'Starting…') : j.percent + '%'}</span></div>`
    : j.state === 'failed' ? `<p class="hint subad">${esc(j.error)}</p>` : j.state === 'stopped' ? '<p class="hint">Stopped.</p>' : '';
  return `<div class="surow"><div class="sutext"><b>${title}</b> ${state}<p class="hint">${text}</p>${now}</div><div class="row subtns">${buttons}</div></div>`;
}
const suYes = t => `<span class="pill mastered">${t}</span>`, suNo = t => `<span class="pill">${t}</span>`;
const suGet = (id, label, first) => suBusy(id) ? '' : `<button class="btn sm ${first ? 'primary' : ''}" data-act="su-get" data-id="${id}">${ic('download', 14)} ${label}</button>`;
const suPath = (key, label) => `<button class="btn sm" data-act="su-path" data-key="${key}">${label}</button>`;
const suCode = p => p ? `<code>${esc(p)}</code>` : '';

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
      text: `One is enough. Folder: ${suCode(s.models.folder)} (${suGb(s.models.free)} free)`, buttons: suPath('models', 'Choose folder…')})
      + s.models.list.map(m => suRow({id: 'model:' + m.name, title: esc(m.name), state: m.ok ? suYes('Here') : `<span class="hint">${suGb(m.size)}</span>`,
        text: {small: 'Quick, but mishears more. For any language', 'large-v3-turbo': 'Hears better, for any language', 'nb-whisper-medium': 'Made for Norwegian only'}[m.name] || 'Your own model',
        buttons: m.ok ? '' : suGet('model:' + m.name, 'Download')}).replace('class="surow"', 'class="surow sub"')).join(''),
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
    const at = el.contains(document.activeElement) ? $$('button,input', el).indexOf(document.activeElement) : -1;
    el.innerHTML = suHtml(el.dataset.only ? el.dataset.only.split(',') : null);
    if (at >= 0) $$('button,input', el)[at]?.focus({preventScroll: true});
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
  'su-open': () => api('setup/open', {method: 'POST', body: {}}),
  'su-path': async b => {
    const key = b.dataset.key, s = SU.st, x = {
      models: ['Folder with the Whisper models', 'Each model has its own folder in it, with a file model.bin.', s.models.folder],
      whisper: ['Python with faster-whisper', 'Choose python.exe (or its folder) when faster-whisper is already installed in another Python.', s.whisper.python],
      ffmpeg: ['Your ffmpeg', 'Choose the ffmpeg program or its folder.', s.ffmpeg.path],
      dict: ['Dictionary folder', 'The Cache folder of Anki Card Generator (Meaning-Ankidroid), with the *.sqlite3 files.', SU.dict?.folder || SU.dict?.guess]}[key];
    const path = await modal({title: x[0], body: `<p class="muted">${x[1]}</p><label class="f">Place<div class="row" style="flex-wrap:nowrap"><input class="input" id="supath" dir="ltr" style="flex:1;min-width:0" value="${esc(x[2] || '')}"><button class="btn" type="button" data-act="su-browse" data-key="${key}">Browse…</button></div></label>`,
      actions: [{label: 'Cancel', value: null}, {label: 'Find automatically', value: ''}, {label: 'Save', cls: 'primary', collect: el => $('#supath', el).value.trim()}]});
    if (path === null) return;
    SU.st = await api('setup/path', {method: 'POST', body: {key, path}}); suDraw(); toast('Saved', 'ok');
    if (key === 'dict') { SU.dict = await api('dict/status'); suDraw(); W.marks.clear(); }
    if (S.view === 'settings') drawSpeech();
  },
  'su-browse': async b => { const el = $('#supath'), r = await api('setup/pick', {method: 'POST', body: {key: b.dataset.key, current: el.value}}); if (r.path) el.value = r.path; }
});
CHG['su-icon'] = async el => {
  try { SU.st.icon = (await api('setup/icon', {method: 'POST', body: {place: el.dataset.place, on: el.checked}})).icon; toast(el.checked ? 'Icon added' : 'Icon removed', 'ok'); }
  finally { suDraw(); }
};

'use strict';
/* App state, saved preferences and the api() helper.
   Needs: util.js */
/* ---------- state + preferences ---------- */
const MODES = {
  listen:    {name: 'Listen',    sub: 'Hear the {t}, then say what it means', icon: 'headphones'},
  translate: {name: 'Translate', sub: 'Read the {s}, then say it in {t}', icon: 'edit'},
  dictation: {name: 'Dictation', sub: 'Hear the {t} and type what you heard', icon: 'keyboard'},
  read:      {name: 'Read',      sub: 'Read the {t} and recall the meaning', icon: 'eye'},
  cloze:     {name: 'Fill the gap', sub: 'One word is missing: type it', icon: 'gap'},
  order:     {name: 'Word order', sub: 'Put the mixed-up words in the right order', icon: 'shuffle'},
  shadow:    {name: 'Shadowing', sub: 'Repeat after the speaker, record yourself and compare', icon: 'mic'}
};
const MODE_KEYS = Object.keys(MODES);
const STRATS = [
  ['smart', 'Smart mix', 'Reviews that are due first, then new sentences.'],
  ['random', 'Random', 'Anything that matches your filters.'],
  ['new', 'Not tried yet', 'Sentences you have never practised.'],
  ['missed', 'Last answer was wrong', 'Your most recent attempt was marked wrong.'],
  ['never_correct', 'Never correct', 'Tried before, but never marked right.'],
  ['weakest', 'Weakest first', 'Lowest accuracy first.'],
  ['due', 'Due for review', 'Spaced-repetition reviews that are due now.'],
  ['wrong_since', 'Wrong recently', 'Marked wrong at least once in the last days.'],
  ['correct_since', 'Correct recently', 'Marked right in the last days. Good for revising.'],
  ['stale', 'Not seen for a while', 'Not practised in the last days.'],
  ['starred', 'Starred only', 'Your favourites.']
];
/* Themes: [id, name, description]. They share one layout (css/layout.css) and differ in colours and fonts:
   'classic' is the tokens in base.css, another id is css/theme-<id>.css. Each has a light and a dark version (P.theme). */
const SKINS = [['classic', 'Classic', 'Fjord blue'], ['calm', 'Calm', 'Soft sage green'], ['mac', 'macOS', 'Like a Mac app']];
const DEF = {theme: 'auto', skin: 'classic', engine: 'auto', voice: 'pernille', voices: {}, rate: 1, autoplay: true, autoAnswer: true, goal: 20, requeue: true, typeAnswer: true, sayMeaning: false, shTogether: false, shHide: false, shMelody: true, shRounds: 1, shNext: false, shEnds: true, shCheck: false, models: {}, fa: false, dict: true,
  cfg: {modes: ['listen'], lmin: 1, lmax: 10, tags: [], tag_mode: 'any', strategy: 'smart', days: 7, count: 20, shuffle: true}};
const P = Object.assign({}, DEF, LS.get('prefs', {}));
P.cfg = Object.assign({}, DEF.cfg, P.cfg || {});
/* older versions saved one mode ('mixed' meant all of them); now several can be ticked */
if (!Array.isArray(P.cfg.modes) || !P.cfg.modes.length || P.cfg.mode) {
  const m = P.cfg.mode; P.cfg.modes = m === 'mixed' ? MODE_KEYS.filter(k => k !== 'shadow') : MODES[m] ? [m] : (P.cfg.modes || []).filter(k => MODES[k]);
  if (!P.cfg.modes.length) P.cfg.modes = ['listen']; delete P.cfg.mode;
}
delete P.shModel;                          /* was one Whisper model for every language; now P.models */
const savePrefs = () => LS.set('prefs', P);
const S = {db: LS.get('db', null), dbs: [], view: 'dashboard', info: {}, tags: []};
const NAV = [['dashboard', 'Dashboard', 'dashboard'], ['practice', 'Practice', 'headphones'], ['library', 'Library', 'database'], ['words', 'Words', 'book'], ['anki', 'Anki', 'cards'], ['import', 'Import', 'upload'], ['settings', 'Settings', 'settings']];

function applyTheme() {
  const t = P.theme === 'auto' ? (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light') : P.theme;
  document.documentElement.dataset.theme = t;
  document.documentElement.dataset.skin = SKINS.some(s => s[0] === P.skin) ? P.skin : 'classic';
}
matchMedia('(prefers-color-scheme: dark)').addEventListener?.('change', applyTheme);

async function api(path, {method = 'GET', body, params = {}, raw = false} = {}) {
  const qs = new URLSearchParams({db: S.db || '', engine: P.engine === 'browser' ? 'auto' : P.engine, voice: voiceParam(), ...params});
  const opt = {method};
  if (body !== undefined) { if (raw) opt.body = body; else { opt.headers = {'Content-Type': 'application/json'}; opt.body = JSON.stringify(body); } }
  const r = await fetch(`/api/${path}?${qs}`, opt), t = await r.text();
  let j; try { j = JSON.parse(t); } catch { j = {error: t.slice(0, 200)}; }
  if (!r.ok) throw new Error(j.error || r.statusText);
  return j;
}

/* the number in a field, kept between its min and max (an emptied field gives the min) */
const numOf = el => { let n = +el.value || 0; if (el.type === 'number') { n = Math.min(+el.max || Infinity, Math.max(+el.min || 0, Math.round(n))); el.value = n; } return n; };

Object.assign(CHG, {
  pref: el => { const k = el.dataset.k; P[k] = el.type === 'checkbox' ? el.checked : el.dataset.num ? numOf(el) : el.value; savePrefs(); }
});

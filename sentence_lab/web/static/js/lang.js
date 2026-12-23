'use strict';
/* The two languages of the open database: LX.t = practice language, LX.s = translation language ('' = none).
   The table of languages comes from the server (languages.py). A sentence keeps its text in `norwegian` and its
   translation in `english`, whatever the languages are.
   Needs: state.js */
const LX = {
  get db() { return S.dbs.find(d => d.name === S.db) || {target: 'no', translation: 'en'}; },
  get t() { return this.db.target; },
  get s() { return this.db.translation; },
  info: code => (S.info.languages || {})[code] || {name: code, own: code, rtl: false, spaces: true, locale: code, google: false, voices: []},
  name: code => LX.info(code).name.split(' (')[0],
  get codes() { return [this.t, this.s].filter(Boolean); }
};
const tName = () => LX.name(LX.t), sName = () => LX.name(LX.s);
/* the translation of a sentence, '' when the database has no translation language */
const trOf = s => LX.s ? s.english || '' : '';
/* attributes for an element with text in a language: the browser picks font and direction */
const lng = code => `lang="${esc(LX.info(code).locale)}" dir="auto"`;
const tAttr = () => lng(LX.t), sAttr = () => lng(LX.s);
const tDir = () => LX.info(LX.t).rtl ? 'rtl' : 'ltr', tag = code => code.split('-')[0].toUpperCase();
const pairName = d => LX.info(d.target).name + (d.translation ? ' → ' + LX.info(d.translation).name : '');

/* ---------- voices: one per language ---------- */
const voiceOf = code => code === 'no' ? P.voice : (P.voices || {})[code] || '';
/* what the server gets: the chosen voices of both languages, separated by commas */
const voiceParam = () => LX.codes.map(voiceOf).filter(Boolean).join(',') || 'default';
const regionName = v => { try { return new Intl.DisplayNames(['en'], {type: 'region'}).of(v.split('-')[1]); } catch { return ''; } };
function voiceLabel(code, [v, sex]) {
  const n = code === 'no' ? v[0].toUpperCase() + v.slice(1) : v.split('-').pop().replace(/Neural$/, '').replace('Multilingual', ' (multilingual)');
  return `${n}, ${sex === 'f' ? 'female' : 'male'}${code === 'no' ? '' : ' · ' + regionName(v)}`;
}

/* ---------- comparing text ---------- */
const lower = s => s.toLocaleLowerCase(['tr', 'az', 'lt'].includes(LX.t) ? LX.t : undefined);
/* text without case, punctuation and the marks people do not type (short vowels in Arabic, Persian and Hebrew) */
function normTxt(s) {
  s = lower(String(s || '').normalize('NFC')).replace(/[\u064B-\u065F\u0670\u0640\u0591-\u05C7]/g, '');
  s = s.replace(/[يى]/g, 'ی').replace(/ك/g, 'ک').replace(/[أإٱ]/g, 'ا').replace(/[\u06F0-\u06F9]/g, d => d.charCodeAt(0) - 0x6F0).replace(/[\u0660-\u0669]/g, d => d.charCodeAt(0) - 0x660);
  return s.replace(/[\p{P}\p{S}\u200c\u200d\u200e\u200f]/gu, ' ').replace(/\s+/g, ' ').trim();
}
/* pieces to compare: words, or characters in a language written without spaces */
const pieces = s => LX.info(LX.t).spaces ? normTxt(s).split(' ').filter(Boolean) : [...normTxt(s).replace(/ /g, '')];
const pieceGap = () => LX.info(LX.t).spaces ? ' ' : '';
/* a word: letters with their marks, joined by - ' or a zero-width non-joiner */
const WRE = /\p{L}[\p{L}\p{M}]*(?:[-'’\u200c]\p{L}[\p{L}\p{M}]*)*/gu;

/* ---------- which practice modes and card types suit these languages ---------- */
const needsTranslation = k => k === 'translate' || k === 'read';
const modeOn = k => (LX.s || !needsTranslation(k)) && (LX.info(LX.t).spaces || !['cloze', 'order'].includes(k));
const modesNow = () => { const m = P.cfg.modes.filter(modeOn); return m.length ? m : ['listen']; };
/* {t} and {s} in a text become the names of the two languages */
const fill = text => text.replace(/\{t\}/g, tName()).replace(/\{s\}/g, LX.s ? sName() : 'translation');

/* ---------- choosing languages ---------- */
function langOptions(sel, none) {
  const all = Object.entries(S.info.languages).sort((a, b) => a[1].name.localeCompare(b[1].name));
  return `${none ? `<option value="" ${sel ? '' : 'selected'}>No translation</option>` : ''}${all.map(([c, l]) => `<option value="${c}" ${c === sel ? 'selected' : ''}>${esc(l.name)}${l.own !== l.name ? ' · ' + esc(l.own) : ''}</option>`).join('')}`;
}
const langFields = (t, s) => `<label class="f">I practise<select id="lt" style="width:100%">${langOptions(t)}</select></label>
  <label class="f">Translations in<select id="ls" style="width:100%">${langOptions(s, true)}</select><span class="hint">Choose “No translation” to use only the language you practise.</span></label><p class="hint" id="lnote"></p>`;
/* what does not work for the chosen language, shown under the fields */
function langNote(el) {
  const l = LX.info($('#lt', el).value), voice = !l.voices.length && !l.google ? 'There is no online voice for this language, so only your browser’s own voices can speak it.'
    : !l.google && !S.info.edge ? 'This language needs the free voices of edge-tts: run “pip install edge-tts” and start the app again.' : '';
  $('#lnote', el).textContent = [voice, l.spaces ? '' : 'It is written without spaces, so Fill the gap and Word order are not offered.'].filter(Boolean).join(' ');
}
function langPick(el) {
  const target = $('#lt', el).value, translation = $('#ls', el).value;
  if (target === translation) { toast('The translation must be in another language, or “No translation”.', 'bad'); return null; }
  return {target, translation};
}
async function langDialog(name) {
  const d = S.dbs.find(x => x.name === name); if (!d) return;
  const r = await modal({title: `Languages of “${name}”`, body: langFields(d.target, d.translation) + '<p class="hint">Only names, voices and card texts change. Your sentences are not translated.</p>',
    onOpen: el => { langNote(el); $('#lt', el).addEventListener('change', () => langNote(el)); },
    actions: [{label: 'Cancel', value: null}, {label: 'Save', cls: 'primary', collect: el => langPick(el) || false}]});
  if (!r || (r.target === d.target && r.translation === d.translation)) return;
  await api('dbs/languages', {method: 'POST', body: {name, ...r}}); if (name === S.db) leaveDb(); await refreshDbs(); renderShell(); toast('Languages saved', 'ok'); route();
}
ACT.dblang = b => langDialog(b.dataset.n);

'use strict';
/* Words: the dictionary word card, clickable words in sentences, and the Words view
   (vocabulary of the sentences, My words, sentences with one new word, word deck).
   Needs: shell.js, audio.js, practice_setup.js (beginSession) */
/* the dictionary is Norwegian only */
const dictOn = () => P.dict && LX.t === 'no';
const wnorm = w => String(w || '').normalize('NFC').toLowerCase();
const W = {marks: new Map(), marksDb: null, vocab: null, status: null, tab: 'all', q: '', more: 150, card: null, back: []};
const dsound = (f, e, n) => '/api/dict/sound?' + new URLSearchParams({f, e, n});

/* ---------- clickable words ---------- */
function nwords(text) {
  if (!dictOn()) return esc(text);
  text = String(text || ''); let out = '', pos = 0;
  for (const m of text.matchAll(WRE)) {
    out += esc(text.slice(pos, m.index)) + `<span class="wd" data-act="word" data-w="${esc(m[0])}">${esc(m[0])}</span>`;
    pos = m.index + m[0].length;
  }
  return out + esc(text.slice(pos));
}
/* colour the words in `root` that are in My words (to learn = amber) */
async function markWords(root = document) {
  if (!dictOn()) return;
  if (W.marksDb !== S.db) { W.marks.clear(); W.marksDb = S.db; }
  const els = $$('.wd', root); if (!els.length || !S.db) return;
  const want = [...new Set(els.map(e => wnorm(e.dataset.w)).filter(f => !W.marks.has(f)))];
  if (want.length) {
    try { const r = await api('words/marks', {method: 'POST', body: {forms: want}}); want.forEach(f => W.marks.set(f, r.marks[f] || '')); }
    catch { return; }
  }
  els.forEach(e => { const st = W.marks.get(wnorm(e.dataset.w)); e.classList.toggle('wl-learning', st === 'learning'); e.classList.toggle('wl-known', st === 'known'); });
}
/* load the marks of many sentences at once (Fill the gap hides words "to learn" first) */
async function prefetchMarks(texts) {
  if (!dictOn()) return;
  if (W.marksDb !== S.db) { W.marks.clear(); W.marksDb = S.db; }
  const want = [...new Set(texts.flatMap(t => [...String(t || '').matchAll(WRE)].map(m => wnorm(m[0]))))].filter(f => !W.marks.has(f));
  for (let i = 0; i < want.length; i += 2000) {
    const part = want.slice(i, i + 2000);
    try { const r = await api('words/marks', {method: 'POST', body: {forms: part}}); part.forEach(f => W.marks.set(f, r.marks[f] || '')); } catch { return; }
  }
}
const highlight = (text, forms) => { text = String(text || ''); let out = '', pos = 0;
  for (const m of text.matchAll(WRE)) { out += esc(text.slice(pos, m.index)) + (forms.has(wnorm(m[0])) ? `<mark>${esc(m[0])}</mark>` : esc(m[0])); pos = m.index + m[0].length; }
  return out + esc(text.slice(pos)); };
const faBtn = () => `<button class="chip fa-t ${P.fa ? 'on' : ''}" data-act="wfa" title="Show Persian meanings" aria-pressed="${P.fa}">فا</button>`;
const faLine = t => P.fa && t ? `<div class="fa" dir="rtl" lang="fa">${esc(t)}</div>` : '';

/* ---------- the word card ---------- */
async function openWord(word) {
  AU.stop();
  if ($('#wcard')) { if (W.card) W.back.push(W.card); }
  else { W.back = []; modal({title: 'Dictionary', wide: true, body: '<div id="wcard"></div>'}).then(() => { W.card = null; W.back = []; }); }
  $('#wcard').innerHTML = '<div class="loading" style="padding:40px"><div class="spin"></div></div>';
  try { W.card = {data: await api('dict/word', {params: {w: word}}), i: 0}; }
  catch (e) { if ($('#wcard')) $('#wcard').innerHTML = `<div class="empty"><div class="wc-ic">${ic('book', 30)}</div><h3>Look up “${esc(word)}”</h3><p class="muted">${esc(e.message)}</p>${/dictionary/i.test(e.message) ? '<button class="btn primary" data-act="wgosetup">Set up the dictionary</button>' : ''}</div>`; return; }
  drawWord();
}
const KINDS = [['forklaring', 'Meaning'], ['tilleggsforklaring', 'Also'], ['eksempel', 'Examples'], ['uttrykk', 'Expressions'], ['sammensetning', 'Compounds'], ['grammatikk', 'Grammar'], ['kommentar', 'Note']];
function wItems(m) {
  const by = {}; m.items.forEach(it => (by[it.kind] = by[it.kind] || []).push(it));
  const known = KINDS.map(k => k[0]), extra = Object.keys(by).filter(k => !known.includes(k));
  return [...KINDS, ...extra.map(k => [k, k])].filter(k => by[k[0]]).map(([k, label]) => {
    const list = by[k];
    if (k === 'forklaring' || k === 'tilleggsforklaring') return list.map(it => `<div class="wc-expl">${it.nb ? `<span lang="nb">${esc(it.nb)}</span>` : ''}${it.en ? `<span class="muted"> — ${esc(it.en)}</span>` : ''}${faLine(it.fa)}</div>`).join('');
    return `<div class="wc-sec"><h5>${label}</h5><ul>${list.map(it => `<li>${it.nb ? `<button class="icon-btn sm" data-play="${esc(it.nb.replace(/\s*\(.*?\)\s*/g, ' ').trim())}" data-lang="no" aria-label="Play">${ic('volume', 14)}</button><span><b lang="nb">${esc(it.nb)}</b>` : '<span>'}${it.en ? ` <span class="muted">${esc(it.en)}</span>` : ''}${faLine(it.fa)}</span></li>`).join('')}</ul></div>`;
  }).join('');
}
function drawWord() {
  const el = $('#wcard'); if (!el || !W.card) return;
  const {data, i} = W.card, L = data.lemmas[i];
  const back = W.back.length ? `<button class="btn sm ghost" data-act="wback">← ${esc(W.back[W.back.length - 1].data.word)}</button>` : '';
  $('.overlay .mh h3') && ($('.overlay .mh h3').textContent = data.word);
  if (!L) {
    const c = data.compound, used = data.used || {rows: [], total: 0};
    el.innerHTML = `<div class="wc-top"><div>${back}<div class="wc-word">${esc(data.word)} ${copyBtn(data.word)}</div><div class="wc-sub">${c ? 'compound word' : data.name ? 'name' : 'not in the dictionary'}</div></div>${faBtn()}</div>
      ${c ? `<div class="wc-comp">${c.parts.map((p, j) => `${j ? `<span class="wc-plus">${c.link ? `+ <i>${esc(c.link)}</i> +` : '+'}</span>` : ''}<button class="wc-part ${p.status ? 'st-' + p.status : ''}" data-act="word" data-w="${esc(p.headword)}"><b>${esc(p.headword)}</b><small>${esc(p.gloss_en)}</small>${faLine(p.gloss_fa)}${p.status ? `<span class="pill ${p.status === 'known' ? 'mastered' : 'learning'}">${p.status === 'known' ? 'Known' : 'To learn'}</span>` : ''}</button>`).join('')}</div>
        <p class="muted">Norwegian writes compounds as one word. This one is not in the dictionary by itself, but its parts are: tap a part to see it${c.link ? `, the <b>${esc(c.link)}</b> only links them` : ''}. The meaning usually follows from the last part.</p>`
      : data.name ? `<p>“${esc(data.word)}” looks like a name (it is always written with a capital letter). Names are not in the dictionary and do not count as new words.</p>`
      : `<p>“${esc(data.word)}” is not in your dictionary.</p><p class="muted">It is listed on the Words page under <b>Not in the dictionary</b>. Look it up in Anki Card Generator and it shows up here by itself.</p>`}
      ${used.total ? `<div class="wc-used"><h5>In your sentences <span class="muted">(${used.total})</span></h5>${used.rows.map(s => sentLine(s, new Set([data.key]))).join('')}</div>` : ''}`;
    return markWords(el);
  }
  const forms = new Set((L.all_forms || []).concat([L.key, data.key]));
  const lbl = L.form_label;
  el.innerHTML = `<div class="wc-top"><div>${back}<div class="wc-head"><button class="icon-btn wc-say" data-act="wsay" title="Play" aria-label="Play">${ic('volume', 22)}</button>
      <div><div class="wc-word">${L.article ? `<span class="wc-art">${esc(L.article)}</span> ` : ''}${esc(L.headword)} ${copyBtn(L.headword)}</div><div class="wc-sub">${[L.pron, L.cls_en].filter(Boolean).map(esc).join(' · ')}</div></div></div></div>${faBtn()}</div>
    ${lbl ? `<div class="wc-form"><b>${esc(data.word)}</b> is the <b>${esc(lbl.label_en || 'a')}</b> form of <b>${esc(L.headword)}</b> <span class="muted">(${esc(lbl.label)})</span></div>`
      : data.key !== L.key ? `<div class="wc-form"><b>${esc(data.word)}</b> → <b>${esc(L.headword)}</b></div>` : ''}
    ${data.lemmas.length > 1 ? `<div class="wc-alt"><span class="muted">“${esc(data.word)}” can be:</span>${data.lemmas.map((l, j) => `<button class="chip ${j === i ? 'on' : ''}" data-act="wpick" data-i="${j}">${esc(l.headword)} <small>${esc(l.cls_en)}</small></button>`).join('')}
      ${data.choice === L.key ? '<span class="pill mastered">Used for this word</span>' : `<button class="btn sm ghost" data-act="wchoose" title="Use this meaning wherever “${esc(data.key)}” appears in your sentences">Use this one for “${esc(data.key)}”</button>`}</div>` : ''}
    <div class="wc-status"><button class="wbtn ${L.status === 'learning' ? 'on l' : ''}" data-act="wstatus" data-st="learning">${ic('target', 17)} To learn</button><button class="wbtn ${L.status === 'known' ? 'on k' : ''}" data-act="wstatus" data-st="known">${ic('check', 17)} I know it</button></div>
    <ol class="wc-means">${L.meanings.map(m => `<li><div class="wc-gloss">${esc(m.gloss_en || m.gloss_fa ? m.gloss_en : '–')}${m.cls_en && m.cls_en !== L.cls_en ? ` <span class="chip">${esc(m.cls_en)}</span>` : ''}</div>${faLine(m.gloss_fa)}${wItems(m)}</li>`).join('')}</ol>
    ${L.tables.length ? `<details class="wc-forms" open><summary>Word forms</summary>${L.tables.map((t, j) => { const m = L.meanings.find(x => x.table === j) || L.meanings[0]; return `<div class="wc-table" data-f="${esc(L.file)}" data-e="${esc(m.id)}">${t}</div>`; }).join('')}</details>` : ''}
    <div class="wc-used"><h5>In your sentences <span class="muted">(${L.used.total})</span></h5>${L.used.total ? L.used.rows.map(s => sentLine(s, forms)).join('') + (L.used.total > L.used.rows.length ? `<p class="muted">and ${L.used.total - L.used.rows.length} more</p>` : '') : '<p class="muted">Not in your sentences yet.</p>'}</div>`;
}
const sentLine = (s, forms) => `<div class="it"><button class="icon-btn sm" data-play="${esc(s.norwegian)}" data-lang="no" aria-label="Play">${ic('volume', 16)}</button><div><div>${highlight(s.norwegian, forms)}</div>${s.english ? `<div class="muted">${esc(s.english)}</div>` : ''}</div></div>`;
const wItem = L => ({key: L.key, headword: L.headword, ids: L.ids || [], gloss_en: L.gloss_en || '', gloss_fa: L.gloss_fa || '', cls_en: L.cls_en || '', article: L.article || '', forms: L.all_forms || L.forms || []});
async function setWords(items, status) {
  await api('words/set', {method: 'POST', body: {status, items}});
  W.marks.clear(); markWords(); if (S.view === 'words' && W.vocab) loadVocab(true);
}
/* the dictionary's recording plays inside a table */
document.addEventListener('click', e => {
  const b = e.target.closest('.wd-say'); if (!b) return; const w = b.closest('[data-e]'); if (!w) return;
  e.preventDefault(); AU.url(dsound(w.dataset.f, w.dataset.e, b.dataset.snd), b, (b.closest('td, th')?.textContent || '').trim());
});

/* ---------- Words view ---------- */
async function vWords() {
  if (LX.t !== 'no') return $('#view').innerHTML = `<div class="card empty"><h3>Words works with Norwegian databases</h3><p class="muted">The dictionary behind this page is Norwegian. This database is for ${tName()}.</p><button class="btn" data-act="golib">Open the Library</button></div>`;
  if (!P.dict) return $('#view').innerHTML = `<div class="card wsetup"><div class="wc-ic">${ic('book', 30)}</div><h3>The dictionary is turned off</h3>
    <p class="muted">Turn it on to click words in your sentences, keep a list of the words you know and practise sentences with one new word. You can turn it off again in Settings.</p>
    <div class="row"><button class="btn primary" data-act="dicton">${ic('check', 16)} Turn the dictionary on</button></div></div>`;
  const here = onPage('words'); W.status = await api('dict/status'); if (!here()) return;
  if (!W.status.ok) return drawSetup();
  $('#view').innerHTML = '<div id="wtop"><div class="loading"><div class="spin"></div></div></div>';
  await loadVocab();
}
async function loadVocab(keep) {
  /* the first visit parses many dictionary entries (later visits use the cache in norsk_data) */
  const slow = setTimeout(() => { const sp = $('#view .spinner') || $('#view .loading'); if (sp && S.view === 'words') sp.insertAdjacentHTML('afterend', '<p class="muted" style="text-align:center">Reading the dictionary for the first time. This takes a few seconds once; after that the page opens at once.</p>'); }, 1500);
  const here = onPage('words'); let v; try { v = await api('words/vocab'); } finally { clearTimeout(slow); }
  if (!here()) return;
  if (!v.dict) return vWords();
  W.vocab = v; if (!keep) W.more = 150; drawWords(keep);
}
function drawSetup() {
  const st = W.status || {};
  $('#view').innerHTML = `<div class="card wsetup"><div class="wc-ic">${ic('book', 30)}</div><h3>Connect your dictionary</h3>
    <p>Sentence Lab can read the dictionaries saved by <b>Anki Card Generator</b>: Lexin with English and Persian meanings, examples, word forms and recorded pronunciation. Then every word in your sentences can be clicked, and you can keep a list of the words you know.</p>
    <p class="muted">It only reads the files, while Anki Card Generator keeps working. Nothing goes online.</p>
    <label class="f">Folder with the dictionary files (*.sqlite3)<input class="input" id="wfolder" value="${esc(st.folder || st.guess || '')}" placeholder="D:\\…\\Meaning-Ankidroid\\Cache"><span class="hint">Usually the <b>Cache</b> folder of Anki Card Generator (Meaning-Ankidroid).</span></label>
    ${st.exists && st.skipped?.length ? `<p class="muted">Files there without Norwegian words: ${st.skipped.map(s => esc(s.name)).join(', ')}</p>` : ''}
    <div class="row"><button class="btn primary" data-act="wconnect">${ic('link', 16)} Connect</button></div></div>`;
}
const WTABS = [['all', 'All'], ['new', 'Not marked'], ['learning', 'To learn'], ['known', 'Known'], ['missing', 'Not in the dictionary']];
function drawWords(keep) {
  const v = W.vocab, ws = v.words, nps = v.new_per_sentence, cnt = k => +(nps[k] || 0);
  const known = ws.filter(w => w.status === 'known').length, learning = ws.filter(w => w.status === 'learning').length;
  const missing = v.unknown.filter(u => !u.name && !u.parts).length;
  const s0 = cnt('0'), s1 = cnt('1'), s2 = cnt('2'), s3 = v.sentences - s0 - s1 - s2;
  const seg = [['0', 'All words known', s0, 'ch-ok'], ['1', '1 new word', s1, 'ch-one'], ['2', '2 new words', s2, 'ch-mid'], ['3', '3 or more', s3, 'ch-far']];
  const top = `<div class="stats" style="margin-top:0">
      <div class="stat">${ic('book')}<b>${ws.filter(w => w.sentences).length}</b><span>words in your sentences</span></div>
      <div class="stat">${ic('check')}<b>${known}</b><span>known</span></div>
      <div class="stat">${ic('target')}<b>${learning}</b><span>to learn</span></div>
      <div class="stat">${ic('search')}<b>${missing}</b><span>not in the dictionary</span></div></div>
    <div class="card wready"><h3>Sentences ready for you</h3>
      <p class="sub">A sentence with just one new word is the best next step: you understand the rest, so the new word sticks. Mark the words you already know and this gets more precise.</p>
      <div class="wbar">${seg.map(s => s[2] ? `<i style="flex:${s[2]};background:var(--${s[3]})" title="${s[1]}: ${s[2]}"></i>` : '').join('')}</div>
      <div class="wlegend">${seg.map(s => `<span><i style="background:var(--${s[3]})"></i>${s[1]} <b>${s[2]}</b></span>`).join('')}</div>
      <div class="row" style="margin-top:12px"><button class="btn primary" data-act="wiplus" data-n="1" ${s1 ? '' : 'disabled'}>${ic('play', 16)} Practise the ${s1} with one new word</button><button class="btn" data-act="wiplus" data-n="0" ${s0 ? '' : 'disabled'}>Review the ${s0} I fully understand</button></div></div>`;
  if (!keep || !$('#wlist')) {
    const search = `<div class="grow">${ic('search', 18)}<input class="input" data-inp="wq" placeholder="Search words, forms or meanings" value="${esc(W.q)}"></div>`;
    const tabs = `<div class="seg" id="wtabs">${WTABS.map(t => `<button class="${W.tab === t[0] ? 'on' : ''}" data-act="wtab" data-v="${t[0]}">${t[1]}</button>`).join('')}</div>`;
    const fa = `<span class="wfa">${faBtn()}</span>`, deck = `<button class="btn" data-act="wanki">${ic('cards', 16)} Anki deck</button>`;
    const dict = `<p class="muted wdictline">${ic('book', 15)} Dictionary: ${W.status.files.map(f => `${esc(f.name)} (${(f.words || 0).toLocaleString()} words)`).join(', ')} · <a href="#" data-act="wchange">change folder</a> · <a href="#" data-act="dictoff">turn the dictionary off</a></p>`;
    $('#view').innerHTML = cols(`<div class="psearch">${search}</div>` + fold('w-show', 'Show', tabs) + fold('w-persian', 'Persian meanings', `<div class="row">${fa}<span class="muted">Show or hide Persian</span></div>`) + fold('w-dict', 'Dictionary', dict, {open: false}),
        `<div id="wtop">${top}</div><div class="toolbar wtool">${deck}</div><div id="wlist"></div>`);
  } else $('#wtop').innerHTML = top;
  drawWordList();
}
function wFiltered() {
  const q = wnorm(W.q.trim()), ws = W.vocab.words;
  return ws.filter(w => (W.tab === 'all' ? w.sentences || w.status : W.tab === 'new' ? !w.status && w.sentences : w.status === W.tab)
    && (!q || wnorm(w.headword).includes(q) || (w.forms || []).some(f => f.includes(q)) || wnorm(w.gloss_en).includes(q) || (w.gloss_fa || '').includes(W.q.trim())));
}
function drawWordList() {
  const el = $('#wlist'); if (!el) return;
  $$('#wtabs button').forEach(b => b.classList.toggle('on', b.dataset.v === W.tab));
  if (W.tab === 'missing') return drawMissing(el);
  const rows = wFiltered(), shown = rows.slice(0, W.more);
  el.innerHTML = rows.length ? `${W.tab === 'new' || W.q ? `<div class="bulk"><b>${rows.length} words</b><span style="flex:1"></span><button class="btn sm" data-act="wbulk" data-st="known">${ic('check', 15)} Mark all ${rows.length} as known</button><button class="btn sm" data-act="wbulk" data-st="learning">Add all to learn</button></div>` : ''}
    <div class="tblwrap"><table class="tbl wtbl"><thead><tr><th>Word</th><th>Meaning</th><th class="wcls">Type</th><th class="wn" title="Sentences that use it">Sentences</th><th>Status</th></tr></thead><tbody>
    ${shown.map(w => `<tr class="${w.status ? 'st-' + w.status : ''}"><td><div class="row" style="gap:4px;flex-wrap:nowrap"><button class="icon-btn sm" data-act="wsayrow" data-k="${esc(w.key)}" aria-label="Play">${ic('volume', 16)}</button>
        <div><a href="#" class="wlink" data-act="word" data-w="${esc(w.headword)}">${w.article ? `<span class="muted">${esc(w.article.split('/')[0])}</span> ` : ''}${esc(w.headword)}</a>${(w.forms || []).filter(f => f !== w.key).length ? `<div class="wforms">${(w.forms || []).filter(f => f !== w.key).slice(0, 4).map(esc).join(', ')}</div>` : ''}</div></div></td>
      <td><span>${esc(w.gloss_en)}</span>${faLine(w.gloss_fa)}${w.others?.length ? `<div class="wforms">also: ${w.others.map(esc).join(', ')}</div>` : ''}</td><td class="muted wcls">${esc(w.cls_en)}</td><td class="wn">${w.sentences || '–'}</td>
      <td style="white-space:nowrap"><button class="wst ${w.status === 'learning' ? 'on l' : ''}" data-act="wset" data-k="${esc(w.key)}" data-st="learning" title="To learn" aria-label="To learn">${ic('target', 16)}</button><button class="wst ${w.status === 'known' ? 'on k' : ''}" data-act="wset" data-k="${esc(w.key)}" data-st="known" title="I know it" aria-label="I know it">${ic('check', 16)}</button></td></tr>`).join('')}</tbody></table></div>
    ${rows.length > shown.length ? `<div class="pager"><span>${shown.length} of ${rows.length}</span><button class="btn sm" data-act="wmore">Show more</button></div>` : ''}`
    : `<div class="card empty"><h3>${W.q ? 'No words found' : W.tab === 'learning' ? 'No words to learn yet' : W.tab === 'known' ? 'No known words yet' : 'Nothing here'}</h3><p class="muted">${W.tab === 'learning' || W.tab === 'known' ? 'Click a word in any sentence, or use the buttons in the list, to sort words into “To learn” and “Known”.' : 'Try another search.'}</p></div>`;
}
function drawMissing(el) {
  const u = W.vocab.unknown, q = wnorm(W.q.trim()), f = x => !q || x.form.includes(q);
  const miss = u.filter(x => !x.name && !x.parts && f(x)), comp = u.filter(x => x.parts && f(x)), names = u.filter(x => x.name && f(x));
  const chip = x => `<button class="chip" data-act="word" data-w="${esc(x.form)}">${esc(x.form)}${x.sentences > 1 ? ` <small>×${x.sentences}</small>` : ''}</button>`;
  el.innerHTML = `<div class="card"><div class="row spread"><div><h3 style="margin-bottom:4px">Not in the dictionary (${miss.length})</h3><p class="sub" style="margin:0">Look these up in Anki Card Generator (it fetches them online); afterwards they show up here by themselves.</p></div>
      ${miss.length ? `<a class="btn" href="/api/words/missing?${new URLSearchParams({db: S.db})}">${ic('download', 16)} Download list</a>` : ''}</div>
      <div class="row wchips">${miss.map(chip).join('') || '<span class="muted">Every word of your sentences is in the dictionary.</span>'}</div></div>
    ${comp.length ? `<div class="card" style="margin-top:14px"><h3>Compound words (${comp.length})</h3><p class="sub">Not in the dictionary as one word, but made of words that are. They count as known once all their parts are.</p>
      <div class="wcomp">${comp.map(x => `<div><a href="#" data-act="word" data-w="${esc(x.form)}"><b>${esc(x.form)}</b></a> = ${x.parts.parts.map(p => `<a href="#" data-act="word" data-w="${esc(p.headword)}">${esc(p.headword)}</a>`).join(x.parts.link ? ` + <i>${esc(x.parts.link)}</i> + ` : ' + ')} <span class="muted">${x.parts.parts.map(p => esc(p.gloss_en.split(/[;,]/)[0])).join(' + ')}</span></div>`).join('')}</div></div>` : ''}
    ${names.length ? `<div class="card" style="margin-top:14px"><h3>Names (${names.length})</h3><p class="sub">Always written with a capital letter. They do not count as new words.</p><div class="row wchips">${names.map(chip).join('')}</div></div>` : ''}`;
}
async function wordsDeckDialog() {
  const d = LS.get('wdeck', {name: 'Norsk::Words', which: 'learning', types: ['recognize', 'produce'], example: true, order: 'sequential'});
  const ws = W.vocab?.words || [], n = {learning: ws.filter(w => w.status === 'learning').length, known: ws.filter(w => w.status === 'known').length};
  n.all = n.learning + n.known;
  const res = await modal({title: 'Anki deck from My words', body: `
    <label class="f">Deck name<input class="input" id="wd-name" value="${esc(d.name)}" maxlength="150"><span class="hint">Use :: for a sub-deck, for example Norsk::Words. Exporting again with the same name updates the same cards.</span></label>
    <div class="f"><span>Which words</span><div class="seg" id="wd-which">${[['learning', 'To learn'], ['known', 'Known'], ['all', 'Both']].map(o => `<button type="button" class="${d.which === o[0] ? 'on' : ''}" data-v="${o[0]}">${o[1]} (${n[o[0]]})</button>`).join('')}</div></div>
    <div class="f"><span>Cards</span><label class="switch"><input type="checkbox" id="wd-rec" ${d.types.includes('recognize') ? 'checked' : ''}> <span><b>Word → meaning</b> <span class="muted">see and hear the word, recall what it means</span></span></label>
      <label class="switch"><input type="checkbox" id="wd-pro" ${d.types.includes('produce') ? 'checked' : ''}> <span><b>Meaning → word</b> <span class="muted">see the meaning, say the Norwegian word</span></span></label></div>
    <label class="switch"><input type="checkbox" id="wd-fa" ${P.fa ? 'checked' : ''}> Add the Persian meaning</label>
    <label class="switch"><input type="checkbox" id="wd-ex" ${d.example ? 'checked' : ''}> Add an example from my sentences, with audio</label>
    <label class="switch"><input type="checkbox" id="wd-rand" ${d.order === 'random' ? 'checked' : ''}> Shuffle the cards</label>`,
    onOpen: el => $$('#wd-which button', el).forEach(b => b.addEventListener('click', () => $$('#wd-which button', el).forEach(x => x.classList.toggle('on', x === b)))),
    actions: [{label: 'Cancel', value: null}, {label: 'Download deck', cls: 'primary', collect: el => {
      const o = {name: $('#wd-name', el).value.trim(), which: $('#wd-which .on', el)?.dataset.v || 'learning', types: [$('#wd-rec', el).checked && 'recognize', $('#wd-pro', el).checked && 'produce'].filter(Boolean),
        persian: $('#wd-fa', el).checked, example: $('#wd-ex', el).checked, order: $('#wd-rand', el).checked ? 'random' : 'sequential'};
      if (!o.name) { toast('Give the deck a name.', 'bad'); return false; }
      if (!o.types.length) { toast('Choose at least one card type.', 'bad'); return false; }
      if (!n[o.which]) { toast('There are no words in that group yet.', 'bad'); return false; }
      return o; }}]});
  if (!res) return;
  LS.set('wdeck', {name: res.name, which: res.which, types: res.types, example: res.example, order: res.order});
  toast('Building the deck… (audio of new example sentences is downloaded first)');
  await downloadPost('words/anki', {...res, engine: P.engine === 'browser' ? 'auto' : P.engine, voice: P.voice}, 'words.apkg');
  toast('Deck downloaded. Open it with Anki to import it.', 'ok');
}
async function downloadPost(path, body, fallback) {
  const r = await fetch(`/api/${path}?` + new URLSearchParams({db: S.db || ''}), {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
  if (!r.ok) { let m; try { m = (await r.json()).error; } catch { m = r.statusText; } throw new Error(m); }
  const blob = await r.blob(), cd = r.headers.get('Content-Disposition') || '', m = /filename\*=UTF-8''([^;]+)/.exec(cd);
  const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = m ? decodeURIComponent(m[1]) : fallback;
  document.body.appendChild(a); a.click(); setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 2000);
}
const wRow = k => W.vocab?.words.find(w => w.key === k);


Object.assign(ACT, {
  word: b => openWord(b.dataset.w),
  wback: () => { W.card = W.back.pop(); drawWord(); },
  wpick: b => { W.card.i = +b.dataset.i; drawWord(); },
  wfa: () => { P.fa = !P.fa; savePrefs(); if ($('#wcard')) drawWord(); if (S.view === 'words' && W.vocab) drawWords(true); $$('.fa-t').forEach(x => x.classList.toggle('on', P.fa)); },
  wsay: b => { const L = W.card.data.lemmas[W.card.i]; if (L.sound) AU.url(dsound(L.sound.f, L.sound.e, L.sound.n), b, L.headword); else AU.play(L.headword, 'no', b); },
  wsayrow: b => { const w = wRow(b.dataset.k); if (!w) return; if (w.sound) AU.url(dsound(w.sound.f, w.sound.e, w.sound.n), b, w.headword); else AU.play(w.headword, 'no', b); },
  wstatus: async b => { const L = W.card.data.lemmas[W.card.i], st = L.status === b.dataset.st ? '' : b.dataset.st;
    await setWords([wItem(L)], st); L.status = st; drawWord();
    toast(st === 'learning' ? `“${L.headword}” is in your words to learn` : st === 'known' ? `“${L.headword}” marked as known` : `“${L.headword}” removed from My words`, 'ok'); },
  wchoose: async () => { const {data, i} = W.card; await api('words/choose', {method: 'POST', body: {form: data.key, key: data.lemmas[i].key}}); data.choice = data.lemmas[i].key; drawWord(); W.marks.clear(); markWords(); },
  wgosetup: () => { $$('.overlay').forEach(o => o.remove()); W.card = null; go('words'); },
  wconnect: async () => { W.status = await api('dict/folder', {method: 'POST', body: {folder: $('#wfolder').value}}); toast('Dictionary connected', 'ok'); vWords(); },
  wchange: async () => { const f = await askText('Dictionary folder', 'Folder with the dictionary files (*.sqlite3)', W.status?.folder || ''); if (f === null || f === false) return; W.status = await api('dict/folder', {method: 'POST', body: {folder: f}}); toast('Dictionary folder saved', 'ok'); vWords(); },
  wtab: b => { W.tab = b.dataset.v; W.more = 150; drawWordList(); },
  wmore: () => { W.more += 300; drawWordList(); },
  wset: async b => { const w = wRow(b.dataset.k); if (!w) return; const st = w.status === b.dataset.st ? '' : b.dataset.st; w.status = st; drawWordList(); await setWords([wItem(w)], st); },
  wbulk: async b => { const rows = wFiltered(), st = b.dataset.st;
    if (!await confirmBox(st === 'known' ? 'Mark as known' : 'Add to learn', `${rows.length} words will be marked as “${st === 'known' ? 'Known' : 'To learn'}”.`, 'Mark them')) return;
    for (let i = 0; i < rows.length; i += 200) await api('words/set', {method: 'POST', body: {status: st, items: rows.slice(i, i + 200).map(wItem)}});
    W.marks.clear(); toast(`${rows.length} words updated`, 'ok'); loadVocab(true); },
  wiplus: async b => { const r = await api('words/iplus', {method: 'POST', body: {max_new: +b.dataset.n}});
    if (!r.ids.length) return toast('No sentences match yet.');
    const q = await api('practice/queue', {method: 'POST', body: {ids: r.ids, strategy: 'random', count: P.cfg.count || 0}}); beginSession(q.rows); },
  wanki: () => wordsDeckDialog(),
  dicton: () => setDict(true),
  dictoff: () => setDict(false)
});
/* the whole dictionary feature (Words page, clickable words, marks) can be switched off */
function setDict(on) {
  P.dict = !!on; savePrefs(); W.marks.clear(); W.card = null;
  renderShell(); toast(on ? 'Dictionary turned on' : 'Dictionary turned off. Turn it on again in Settings.', 'ok');
  if (!on && S.view === 'words') go('dashboard'); else route();
}
CHG.dicttoggle = el => setDict(el.checked);
INP.wq = el => { W.q = el.value; W.more = 150; drawWordList(); };
/* the word card belongs to the page it was opened on */
window.addEventListener('hashchange', () => { const c = $('#wcard'); if (c) { c.closest('.overlay')?.remove(); W.card = null; W.back = []; AU.stop(); } });

'use strict';
/* Toasts and dialogs.
   Needs: util.js */
function toast(msg, type = '') {
  $$('#toasts .toast').forEach(x => { if (x.textContent === msg) x.remove(); });   // the same message once, not a pile
  const t = document.createElement('div'); t.className = 'toast ' + type; t.textContent = msg; $('#toasts').appendChild(t);
  setTimeout(() => t.classList.add('out'), 3400); setTimeout(() => t.remove(), 3900);
}
/* ---- page layout: side panel with the options | work area */
/* Replace the page and keep the side panel where it was scrolled to. */
function putView(html) {
  const top = $('#view .panel')?.scrollTop || 0; $('#view').innerHTML = html;
  const p = $('#view .panel'); if (p) p.scrollTop = top;
}
const cols = (panel, work) => `<div class="ws"><aside class="panel" aria-label="Options">${panel}</aside><div class="work">${work}</div></div>`;
/* A section of the side panel that folds; open or closed is remembered. In narrow windows sections start closed. */
function fold(id, title, body, {extra = '', open = true} = {}) {
  const saved = LS.get('folds', {})[id], on = saved === undefined ? open && !matchMedia('(max-width:900px)').matches : saved;
  return `<section class="fold ${on ? '' : 'closed'}"><div class="foldh"><h3><button data-act="fold" data-id="${id}" aria-expanded="${on}">${ic('chevron', 14)}<span>${title}</span></button></h3>${extra}</div><div class="foldb">${body}</div></section>`;
}
ACT.fold = b => {
  const closed = b.closest('.fold').classList.toggle('closed'), f = LS.get('folds', {});
  f[b.dataset.id] = !closed; LS.set('folds', f); b.setAttribute('aria-expanded', !closed);
};

function modal({title, body, actions = [], wide = false, onOpen}) {
  return new Promise(resolve => {
    const el = document.createElement('div'), before = document.activeElement; let down = null; el.className = 'overlay';
    el.innerHTML = `<div class="modal ${wide ? 'wide' : ''}" role="dialog" aria-modal="true" aria-label="${esc(title)}"><div class="mh"><h3>${esc(title)}</h3><button class="icon-btn" data-m="x" aria-label="Close">${ic('x')}</button></div><div class="mb">${body}</div>${actions.length ? `<div class="mf">${actions.map((a, i) => `<button class="btn ${a.cls || ''}" data-m="${i}">${esc(a.label)}</button>`).join('')}</div>` : ''}</div>`;
    const close = v => { el.remove(); document.removeEventListener('keydown', keys); if (before?.isConnected) before.focus?.({preventScroll: true}); resolve(v); };
    /* on the document, so Escape also works after a click on plain text; Tab stays inside the window */
    const keys = e => {
      if (!el.isConnected) return document.removeEventListener('keydown', keys);
      if ($('#modal-root').lastElementChild !== el) return;
      if (e.key === 'Escape') { e.preventDefault(); return close(null); }
      if (e.key !== 'Tab') return;
      const f = $$('button,a[href],input,select,textarea,summary,audio', el).filter(x => !x.disabled && x.offsetParent), a = f[0], z = f[f.length - 1], at = document.activeElement;
      if (a && (!el.contains(at) || at === (e.shiftKey ? a : z))) { e.preventDefault(); (e.shiftKey ? z : a).focus(); }
    };
    document.addEventListener('keydown', keys);
    el.addEventListener('pointerdown', e => { down = e.target; });
    el.addEventListener('click', e => {
      if (e.target === el) return down === el ? close(null) : undefined;       /* not when text was selected and the mouse let go outside */
      const b = e.target.closest('[data-m]'); if (!b) return; if (b.dataset.m === 'x') return close(null);
      const a = actions[+b.dataset.m]; if (a.collect) { const d = a.collect(el); if (d === false) return; return close(d); }
      close('value' in a ? a.value : true);
    });
    el.addEventListener('keydown', e => {
      if (e.key === 'Enter' && !e.isComposing && e.target.tagName === 'INPUT') { const p = $('.mf .btn.primary', el); p && p.click(); }
    });
    $('#modal-root').appendChild(el); ($('input,textarea,select', el) || $('[data-m=x]', el))?.focus(); onOpen?.(el);
  });
}
const askText = (title, label, value = '', list = []) => modal({title, body: `<label class="f">${esc(label)}<input class="input" id="mv" value="${esc(value)}" list="mlist"><datalist id="mlist">${list.map(t => `<option value="${esc(t)}">`).join('')}</datalist></label>`,
  actions: [{label: 'Cancel', value: null}, {label: 'Apply', cls: 'primary', collect: el => $('#mv', el).value.trim() || false}]});
const askLevel = () => modal({title: 'Set level', body: `<label class="f">Level (1 = easiest, 10 = hardest)<select id="mv">${[...Array(10)].map((_, i) => `<option value="${i + 1}">${i + 1}</option>`).join('')}</select></label>`,
  actions: [{label: 'Cancel', value: null}, {label: 'Apply', cls: 'primary', collect: el => $('#mv', el).value}]});
const confirmBox = (title, text, ok = 'Confirm', danger = false) => modal({title, body: `<p>${text}</p>`, actions: [{label: 'Cancel', value: false}, {label: ok, cls: danger ? 'bad' : 'primary', value: true}]});

/* ---- topic picker: choose several topics; a sentence needs any of them or all of them.
   TOPICS[id] = {st, changed}: st has `tags` (list) and `tag_mode`, changed() reloads the list. */
const TOPICS = {};
const topicParams = st => ({tags: st.tags.join(','), tag_mode: st.tag_mode});
function topicPicker(id) {
  const st = TOPICS[id].st; st.tags = st.tags.filter(t => S.tags.some(x => x.tag === t));   /* the list of another database */
  return `<div class="topics" id="tp-${id}">${topicInner(id)}</div>`;
}
function topicInner(id) {
  const st = TOPICS[id].st, n = st.tags.length;
  if (!S.tags.length) return '<span class="muted">No topics yet</span>';
  return `${n > 1 ? `<div class="seg">${[['any', 'Any of them'], ['all', 'All of them']].map(m => `<button class="${st.tag_mode === m[0] ? 'on' : ''}" data-act="tpmode" data-id="${id}" data-v="${m[0]}" aria-pressed="${st.tag_mode === m[0]}">${m[1]}</button>`).join('')}</div>` : `<span class="hint">${n ? 'Click more topics to combine them' : 'Click one or more topics'}</span>`}
    <div class="row tplist">${S.tags.map(t => `<button class="chip ${st.tags.includes(t.tag) ? 'on' : ''}" data-act="tptag" data-id="${id}" data-v="${esc(t.tag)}" aria-pressed="${st.tags.includes(t.tag)}">${esc(t.tag)} <span class="n">${t.n}</span></button>`).join('')}</div>`;
}
const drawTopics = id => { const el = $('#tp-' + id); if (el) el.innerHTML = topicInner(id); };
Object.assign(ACT, {
  tptag: b => { const {st, changed} = TOPICS[b.dataset.id], t = b.dataset.v; st.tags = st.tags.includes(t) ? st.tags.filter(x => x !== t) : [...st.tags, t]; drawTopics(b.dataset.id); return changed(); },
  tpmode: b => { const {st, changed} = TOPICS[b.dataset.id]; st.tag_mode = b.dataset.v; drawTopics(b.dataset.id); return changed(); },
  /* copy data-t to the clipboard; the icon turns into a tick for a moment */
  copy: async b => {
    try { await navigator.clipboard.writeText(b.dataset.t); }
    catch { const t = document.createElement('textarea'); t.value = b.dataset.t; (b.closest('.modal') || document.body).appendChild(t); t.select(); const ok = document.execCommand('copy'); t.remove(); if (!ok) throw new Error('Copying is not allowed in this browser.'); }
    b.innerHTML = ic('check', 18); b.classList.add('done'); setTimeout(() => { b.innerHTML = ic('copy', 18); b.classList.remove('done'); }, 1500);
  }
});
const copyBtn = text => `<button class="icon-btn sm copy" data-act="copy" data-t="${esc(text)}" title="Copy “${esc(text)}”" aria-label="Copy">${ic('copy', 18)}</button>`;

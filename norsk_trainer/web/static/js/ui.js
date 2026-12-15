'use strict';
/* Toasts and dialogs.
   Needs: util.js */
function toast(msg, type = '') {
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
    const el = document.createElement('div'); el.className = 'overlay';
    el.innerHTML = `<div class="modal ${wide ? 'wide' : ''}" role="dialog" aria-label="${esc(title)}"><div class="mh"><h3>${esc(title)}</h3><button class="icon-btn" data-m="x" aria-label="Close">${ic('x')}</button></div><div class="mb">${body}</div>${actions.length ? `<div class="mf">${actions.map((a, i) => `<button class="btn ${a.cls || ''}" data-m="${i}">${esc(a.label)}</button>`).join('')}</div>` : ''}</div>`;
    const close = v => { el.remove(); resolve(v); };
    el.addEventListener('click', e => {
      if (e.target === el) return close(null);
      const b = e.target.closest('[data-m]'); if (!b) return; if (b.dataset.m === 'x') return close(null);
      const a = actions[+b.dataset.m]; if (a.collect) { const d = a.collect(el); if (d === false) return; return close(d); }
      close('value' in a ? a.value : true);
    });
    el.addEventListener('keydown', e => {
      if (e.key === 'Escape') close(null);
      if (e.key === 'Enter' && e.target.tagName === 'INPUT') { const p = $('.mf .btn.primary', el); p && p.click(); }
    });
    $('#modal-root').appendChild(el); ($('input,textarea,select', el) || $('[data-m=x]', el))?.focus(); onOpen?.(el);
  });
}
const askText = (title, label, value = '', list = []) => modal({title, body: `<label class="f">${esc(label)}<input class="input" id="mv" value="${esc(value)}" list="mlist"><datalist id="mlist">${list.map(t => `<option value="${esc(t)}">`).join('')}</datalist></label>`,
  actions: [{label: 'Cancel', value: null}, {label: 'Apply', cls: 'primary', collect: el => $('#mv', el).value.trim() || false}]});
const askLevel = () => modal({title: 'Set level', body: `<label class="f">Level (1 = easiest, 10 = hardest)<select id="mv">${[...Array(10)].map((_, i) => `<option value="${i + 1}">${i + 1}</option>`).join('')}</select></label>`,
  actions: [{label: 'Cancel', value: null}, {label: 'Apply', cls: 'primary', collect: el => $('#mv', el).value}]});
const confirmBox = (title, text, ok = 'Confirm', danger = false) => modal({title, body: `<p>${text}</p>`, actions: [{label: 'Cancel', value: false}, {label: ok, cls: danger ? 'bad' : 'primary', value: true}]});

'use strict';
/* Toasts and dialogs.
   Needs: util.js */
function toast(msg, type = '') {
  const t = document.createElement('div'); t.className = 'toast ' + type; t.textContent = msg; $('#toasts').appendChild(t);
  setTimeout(() => t.classList.add('out'), 3400); setTimeout(() => t.remove(), 3900);
}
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

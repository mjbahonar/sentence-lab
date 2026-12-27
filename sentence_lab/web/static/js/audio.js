'use strict';
/* Playing sentences: server audio (Google/Edge) with a browser-voice fallback.
   Needs: lang.js */
const AU = {
  el: null, gen: 0,
  stop() { this.gen++; if (this.el) { this.el.pause(); this.el = null; } if ('speechSynthesis' in window) speechSynthesis.cancel(); $$('.playing').forEach(b => b.classList.remove('playing')); },
  async play(text, lang, btn) {
    this.stop(); if (!text) return; btn?.classList.add('playing');
    const rate = +P.rate || 1, gen = this.gen;
    if (P.engine === 'browser' && lang === LX.t) {   // a real recording (Sub Studio) still wins over the browser voice
      try { await this.file(text, lang, rate, true); btn?.classList.remove('playing'); return; } catch { if (gen !== this.gen) return; }
    }
    try { if (P.engine === 'browser') await this.speak(text, lang, rate); else await this.file(text, lang, rate); }
    catch { if (gen === this.gen) await this.speak(text, lang, rate); }   // fall back only if nothing else started meanwhile
    btn?.classList.remove('playing');
  },
  /* recOnly: only an imported recording, no computer voice */
  src: (text, lang, recOnly) => '/api/tts?' + new URLSearchParams({text, lang, db: S.db || '', engine: P.engine, voice: voiceParam(), ...(recOnly ? {rec: '1'} : {})}),
  file(text, lang, rate, recOnly) {
    return new Promise((res, rej) => {
      const a = new Audio(this.src(text, lang, recOnly));
      a.playbackRate = rate; this.el = a; a.onplaying = () => document.dispatchEvent(new CustomEvent('audio-saved', {detail: {text, lang}}));   /* the server saved it */
      a.onended = a.onpause = () => res(); a.onerror = () => rej(new Error('audio')); a.play().catch(rej);
    });
  },
  speak(text, lang, rate) {
    return new Promise(res => {
      if (!('speechSynthesis' in window)) return res();
      const u = new SpeechSynthesisUtterance(text); u.lang = LX.info(lang).locale; u.rate = rate;
      const all = speechSynthesis.getVoices(), is = (v, l) => v.lang.replace('_', '-').toLowerCase().startsWith(l.toLowerCase());
      const v = all.find(v => is(v, u.lang)) || all.find(v => lang === 'no' ? /^(nb|no|nn)/i.test(v.lang) : is(v, lang.split('-')[0] + '-')); if (v) u.voice = v;
      u.onend = u.onerror = () => res(); speechSynthesis.cancel(); speechSynthesis.speak(u);
    });
  },
  /* a recording from the dictionary (or any audio URL); say: Norwegian text for the computer voice when it is missing */
  async url(src, btn, say = '', rate = +P.rate || 1) {
    this.stop(); const gen = this.gen; btn?.classList.add('playing');
    try { await new Promise((res, rej) => { const a = new Audio(src); a.playbackRate = rate; this.el = a; a.onended = a.onpause = () => res(); a.onerror = () => rej(new Error('audio')); a.play().catch(rej); }); }
    catch { if (gen !== this.gen) return; if (say) return this.play(say, 'no', btn); toast('This recording could not be played.', 'bad'); }
    btn?.classList.remove('playing');
  },
  prefetch(text, lang) { if (text && lang && P.engine !== 'browser') fetch(this.src(text, lang)).catch(() => {}); }
};

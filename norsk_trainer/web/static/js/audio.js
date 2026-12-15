'use strict';
/* Playing sentences: server audio (Google/Edge) with a browser-voice fallback.
   Needs: state.js */
const AU = {
  el: null, gen: 0,
  stop() { this.gen++; if (this.el) { this.el.pause(); this.el = null; } if ('speechSynthesis' in window) speechSynthesis.cancel(); $$('.playing').forEach(b => b.classList.remove('playing')); },
  async play(text, lang, btn) {
    this.stop(); if (!text) return; btn?.classList.add('playing');
    const rate = +P.rate || 1, gen = this.gen;
    if (P.engine === 'browser' && lang === 'no') {   // a real recording (Subtitle Studio) still wins over the browser voice
      try { await this.file(text, lang, rate, true); btn?.classList.remove('playing'); return; } catch { if (gen !== this.gen) return; }
    }
    try { if (P.engine === 'browser') await this.speak(text, lang, rate); else await this.file(text, lang, rate); }
    catch { if (gen === this.gen) await this.speak(text, lang, rate); }   // fall back only if nothing else started meanwhile
    btn?.classList.remove('playing');
  },
  file(text, lang, rate, recOnly) {
    return new Promise((res, rej) => {
      const a = new Audio('/api/tts?' + new URLSearchParams({text, lang, db: S.db || '', engine: P.engine, voice: P.voice, ...(recOnly ? {rec: '1'} : {})}));
      a.playbackRate = rate; this.el = a; a.onplaying = () => document.dispatchEvent(new CustomEvent('audio-saved', {detail: {text, lang}}));   /* the server saved it */
      a.onended = a.onpause = () => res(); a.onerror = () => rej(new Error('audio')); a.play().catch(rej);
    });
  },
  speak(text, lang, rate) {
    return new Promise(res => {
      if (!('speechSynthesis' in window)) return res();
      const u = new SpeechSynthesisUtterance(text); u.lang = lang === 'no' ? 'nb-NO' : 'en-GB'; u.rate = rate;
      const v = speechSynthesis.getVoices().find(v => lang === 'no' ? /^(nb|no|nn)/i.test(v.lang) : /^en/i.test(v.lang)); if (v) u.voice = v;
      u.onend = u.onerror = () => res(); speechSynthesis.cancel(); speechSynthesis.speak(u);
    });
  },
  /* a recording from the dictionary (or any audio URL) */
  async url(src, btn) {
    this.stop(); btn?.classList.add('playing');
    try { await new Promise((res, rej) => { const a = new Audio(src); a.playbackRate = +P.rate || 1; this.el = a; a.onended = a.onpause = () => res(); a.onerror = () => rej(new Error('audio')); a.play().catch(rej); }); }
    catch { toast('This recording could not be played.', 'bad'); }
    btn?.classList.remove('playing');
  },
  prefetch(text, lang) { if (text && P.engine !== 'browser') fetch('/api/tts?' + new URLSearchParams({text, lang, db: S.db || '', engine: P.engine, voice: P.voice})).catch(() => {}); }
};

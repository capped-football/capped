// Capped: Transfermarkt market values. Runs in a browser tab on https://www.transfermarkt.com (any page).
// 1. Paste this file into the page. 2. tmStart(LIST) where LIST is [[name, birthYear, club], ...]. It returns at once.
// 3. Poll tmProgress() until done. 4. tmOut() returns lines "name|value in euros|transfermarkt id|club found|age found|confidence".
// One search page per player, 1.5 seconds apart. Rows already saved are skipped, so it can be restarted.
// Confidence 3 or more means the age and the club (or the exact name) both matched. Check anything lower by hand.
(() => {
  const norm = s => (s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9 ]/g, ' ').replace(/\s+/g, ' ').trim();
  const STOP = new Set(['fc', 'cf', 'sc', 'ac', 'club', 'de', 'united', 'city', 'ii', 'b', 'u21', 'u23', '2', 'the']);
  const toks = s => norm(s).split(' ').filter(t => t.length > 1 && !STOP.has(t));
  const val = s => { const m = /([\d.]+)\s*(m|k)/i.exec(s || ''); return m ? Math.round(parseFloat(m[1]) * (m[2].toLowerCase() === 'm' ? 1e6 : 1e3)) : 0; };
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const store = () => JSON.parse(localStorage.capped_tm || '{}');
  async function one(name, born, club) {
    const r = await fetch('/schnellsuche/ergebnis/schnellsuche?query=' + encodeURIComponent(name));
    if (!r.ok) throw new Error('http ' + r.status);
    const doc = new DOMParser().parseFromString(await r.text(), 'text/html');
    if (!doc.querySelector('header, .main-navbar, table.items, #main')) throw new Error('unexpected page');
    const rows = [...doc.querySelectorAll('table.items > tbody > tr')].map(tr => {
      const a = tr.querySelector('td.hauptlink a[href*="/profil/spieler/"]'); if (!a) return null;
      const tds = [...tr.querySelectorAll(':scope > td')].map(c => c.textContent.trim());
      const cl = (tr.querySelector('img.tiny_wappen') || {}).alt || '';
      const age = +tds.find(t => /^\d{2}$/.test(t)) || 0;
      const v = tds.find(t => /€/.test(t)) || '';
      let c = 0;
      if (born && age && Math.abs(age - (2026 - born)) <= 1) c += 2;
      const ct = toks(club), ft = toks(cl); if (ct.some(t => ft.includes(t))) c += 2;
      if (norm(a.textContent) === norm(name)) c += 1;
      return { id: +a.getAttribute('href').split('/').pop(), v: val(v), club: cl, age, c };
    }).filter(Boolean);
    if (!rows.length) return { v: 0, id: 0, club: '', age: 0, c: 0 };
    return rows.sort((x, y) => y.c - x.c)[0];
  }
  window.tmStart = list => {
    if (window.tmBusy) return 'already running';
    window.tmBusy = true; window.tmErrs = []; window.tmTotal = list.length;
    (async () => {
      for (const [name, born, club] of list) {
        const s = store(); if (s[name]) continue;
        try { s[name] = await one(name, born, club); localStorage.capped_tm = JSON.stringify(s); }
        catch (e) { window.tmErrs.push(name + ': ' + e.message); if (window.tmErrs.length >= 5) break; }
        await sleep(1500);
      }
      window.tmBusy = false;
    })();
    return 'started';
  };
  window.tmProgress = () => ({ saved: Object.keys(store()).length, total: window.tmTotal, done: !window.tmBusy, errs: window.tmErrs });
  window.tmOut = () => Object.entries(store()).map(([n, x]) => [n, x.v, x.id, x.club, x.age, x.c].join('|')).join('\n');
  window.tmReset = () => { localStorage.removeItem('capped_tm'); };
})();

// Capped: Opta Power Rankings pull. Runs in a browser tab on https://dataviz.theanalyst.com/opta-power-rankings/
// 1. Paste this file into the page. 2. await cappedOptaScrape()  reads the table page by page (top 2,000 clubs).
// 3. cappedOpta(CLUBS)  where CLUBS is the "clubs" object from pipeline/clubs.json. Returns lines "Club|rating|rank" (rank is the club's place in the world table).
//    Clubs are matched on their exact opta_name. If several clubs share that name, the highest rated one is taken.
(() => {
  const rows = () => [...document.querySelectorAll('tr')].map(r => [...r.querySelectorAll('td')].map(c => c.innerText.trim())).filter(c => c.length >= 3 && /^\d+$/.test(c[0]));
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  window.cappedOptaScrape = async () => {
    const out = [];
    for (let page = 0; page < 20; page++) {
      const rs = rows(); if (!rs.length) break;
      rs.forEach(c => out.push([+c[0], c[1], +c[2]]));
      const next = [...document.querySelectorAll('button')].find(b => b.innerText.trim() === '>' && !b.disabled);
      if (!next) break;
      const first = rs[0][1]; next.click();
      for (let t = 0; t < 40 && rows()[0] && rows()[0][1] === first; t++) await sleep(100);
      if (rows()[0][1] === first) break;
    }
    localStorage.opta_list = JSON.stringify(out);
    const upd = [...document.querySelectorAll('*')].map(e => e.childElementCount ? '' : e.textContent).find(t => /last updated/i.test(t)) || '';
    return { clubs: out.length, first: out[0], updated: upd.trim() };
  };
  window.cappedOpta = clubs => {
    const list = JSON.parse(localStorage.opta_list || '[]');
    return Object.entries(clubs).filter(([, v]) => v.opta_name).map(([club, v]) => {
      const hit = list.filter(x => x[1] === v.opta_name).sort((a, b) => b[2] - a[2])[0];
      return club + '|' + (hit ? hit[2] + '|' + hit[0] : 'NOT FOUND');
    }).join('\n');
  };
})();

// Capped: FotMob pull. Runs in a browser tab that is on www.fotmob.com (any player page).
// 1. Paste this whole file into the page once. It defines window.cappedPull and window.cappedDump.
// 2. Call  await cappedPull(PLAYERS, from, to)  in batches of about 17 players (PLAYERS = pipeline/players.json).
//    It fetches each player's public page about half a second apart and stores a summary row in localStorage.
// 3. Call  cappedDump()  to get the JSON for pipeline/fotmob.json.
// It reads only the normal player pages. If FotMob shows a verification check or returns errors, stop. Do not work around it.
(() => {
  const TEAM = { USA: 'USA', MEX: 'Mexico', CAN: 'Canada' };
  const SEASON_START = '2026-07-20';   // club matches after this count as "this season"
  const WC_ID = 77;                    // FotMob league id for the World Cup
  const WC_START = '2026-06-11', FALL_START = '2026-07-20';
  const FRIENDLY_ID = 114;
  const NOT_LEAGUE = /cup|copa|coupe|coppa|pokal|beker|friendl|champions league|europa|conference|qualif|play-?off|shield|trophy|super ?copa|campeones|taça|taca/i;
  const T = m => m.matchDate.utcTime;
  const rated = m => m.minutesPlayed > 0 && m.ratingProps && +m.ratingProps.rating > 0;
  const agg = ms => {
    const pl = ms.filter(m => m.minutesPlayed > 0), rt = pl.filter(rated);
    const mins = pl.reduce((s, m) => s + m.minutesPlayed, 0), rm = rt.reduce((s, m) => s + m.minutesPlayed, 0);
    const r = rm ? rt.reduce((s, m) => s + m.minutesPlayed * +m.ratingProps.rating, 0) / rm : 0;
    return [mins, pl.length, ms.filter(m => m.onBench && !m.minutesPlayed).length, +r.toFixed(2)];
  };
  const mainPos = d => {
    const ps = (d.positionDescription && d.positionDescription.positions) || [];
    const m = ps.find(x => x.isMainPosition) || ps.slice().sort((x, y) => (y.occurences || 0) - (x.occurences || 0))[0];
    return m && m.strPosShort ? m.strPosShort.label : '';
  };
  // Season totals from the career table: [season, appearances, average rating], newest first, up to three seasons.
  const seasons = d => {
    const es = ((((d.careerHistory || {}).careerItems || {}).senior || {}).seasonEntries) || [];
    const by = new Map();
    es.forEach(e => {
      const a = +e.appearances || 0, r = e.rating && +e.rating.rating || 0;
      const o = by.get(e.seasonName) || { a: 0, ra: 0, rs: 0 }; o.a += a; if (r && a) { o.ra += a; o.rs += a * r; } by.set(e.seasonName, o);
    });
    return [...by.entries()].slice(0, 3).map(([n, o]) => [n, o.a, o.ra ? +(o.rs / o.ra).toFixed(2) : 0]);
  };
  // Club matches of the last 12 months grouped by team: team -> [season minutes, season rating, earlier minutes, earlier rating, main league, awards].
  const byTeam = club => {
    const g = {}, out = {}; club.forEach(m => { (g[m.teamName] = g[m.teamName] || []).push(m); });
    Object.entries(g).forEach(([t, ms]) => {
      const lg = {}; ms.filter(m => m.minutesPlayed > 0 && !NOT_LEAGUE.test(m.leagueName)).forEach(m => { lg[m.leagueName] = (lg[m.leagueName] || 0) + m.minutesPlayed; });
      const top = Object.entries(lg).sort((a, b) => b[1] - a[1])[0], s = agg(ms.filter(m => T(m) > SEASON_START)), o = agg(ms.filter(m => T(m) <= SEASON_START));
      out[t] = [s[0], s[3], o[0], o[3], top ? top[0] : '', ms.filter(m => m.playerOfTheMatch).length];
    });
    return out;
  };
  // Career table rows with the team kept: [season, team, appearances, rating], newest first.
  const seasonTeams = d => (((((d.careerHistory || {}).careerItems || {}).senior || {}).seasonEntries) || []).slice(0, 8)
    .map(e => [e.seasonName, e.team, +e.appearances || 0, e.rating && +e.rating.rating || 0]);
  const summarise = (p, d) => {
    const rm = d.recentMatches || [];
    const nat = rm.filter(m => m.teamName === TEAM[p.nat]), club = rm.filter(m => !Object.values(TEAM).includes(m.teamName));
    const season = club.filter(m => T(m) > SEASON_START);
    const byLg = {};
    season.filter(m => !NOT_LEAGUE.test(m.leagueName)).forEach(m => { (byLg[m.leagueName] = byLg[m.leagueName] || []).push(m); });
    // League minutes come from the same match list as everything else, so all numbers cover the same matches.
    const lg = Object.entries(byLg).map(([n, ms]) => [n, agg(ms)[0]]).sort((a, b) => b[1] - a[1])[0] || ['', 0];
    const last6 = club.filter(rated).slice(0, 6);
    const S = agg(season), Y = agg(club), NP = agg(nat.filter(m => T(m) < WC_START && m.leagueId !== WC_ID));
    return {
      S: [S[0], S[3]], L: lg[1], Y: [Y[0], Y[3]],
      form: last6.length ? +(last6.reduce((s, m) => s + +m.ratingProps.rating, 0) / last6.length).toFixed(2) : 0,
      WC: agg(nat.filter(m => m.leagueId === WC_ID)),
      NF: agg(nat.filter(m => T(m) > FALL_START && m.leagueId !== FRIENDLY_ID && m.leagueId !== WC_ID)),
      FF: agg(nat.filter(m => T(m) > FALL_START && m.leagueId === FRIENDLY_ID)),
      NP: [NP[0], NP[3]],
      lg: lg[0], latest: rm[0] ? T(rm[0]).slice(0, 10) : '',
      pos: mainPos(d), born: d.birthDate && d.birthDate.utcTime ? +d.birthDate.utcTime.slice(0, 4) : 0,
      team: d.primaryTeam ? d.primaryTeam.teamName : '',
      cap: d.isCaptain ? 1 : 0,                                   // club captain
      pm: [club.filter(m => m.playerOfTheMatch).length, nat.filter(m => m.playerOfTheMatch).length],   // player of the match awards: club, country
      last: rm.filter(m => m.minutesPlayed > 0).slice(0, 5).map(m => [T(m).slice(0, 10), m.teamName, m.opponentTeamName, m.leagueName, m.minutesPlayed, m.ratingProps ? m.ratingProps.rating : '']),
      hist: seasons(d), sapps: S[1],
      by: byTeam(club), ht: seasonTeams(d),          // where the minutes were played, so ratings are valued at the club that earned them
    };
  };
  const load = () => JSON.parse(localStorage.capped_pull || '{}');
  window.cappedPull = async (players, from = 0, to = players.length) => {
    const errs = [];
    for (const p of players.slice(from, to)) {
      try {
        const html = await (await fetch('/players/' + p.id)).text();
        const m = html.match(/<script id="__NEXT_DATA__"[^>]*>([\s\S]*?)<\/script>/);
        if (!m) throw new Error('no page data');
        const rows = load(); rows[p.id] = summarise(p, JSON.parse(m[1]).props.pageProps.data);
        localStorage.capped_pull = JSON.stringify(rows);
      } catch (e) { errs.push(p.id + ' ' + p.name + ': ' + e.message); }
      await new Promise(r => setTimeout(r, 500));
    }
    localStorage.capped_errs = JSON.stringify(errs);
    return { stored: Object.keys(load()).length, errs };
  };
  // For a long list: cappedStart(players) returns at once and keeps going; poll cappedProgress() until done is true.
  window.cappedStart = players => { window.__capDone = false; localStorage.removeItem('capped_errs'); cappedPull(players).then(() => { window.__capDone = true; }); return 'started ' + players.length; };
  window.cappedProgress = () => ({ stored: Object.keys(load()).length, done: !!window.__capDone, errs: JSON.parse(localStorage.capped_errs || '[]') });
  window.cappedDump = () => JSON.stringify({ pulled: new Date().toISOString().slice(0, 10), rows: load() });
  // Compact form, one line per player: id,Sm,Sr,L,Ym,Yr,form,WC*4,NF*4,FF*4,NPm,NPr|pos|born|team|league|latest|clubCaptain|awardsClub|awardsCountry
  window.cappedCsv = (from = 0, to = 1e9) => Object.entries(load()).slice(from, to).map(([id, r]) =>
    [id, ...r.S, r.L, ...r.Y, r.form, ...r.WC, ...r.NF, ...r.FF, ...r.NP].join(',') + '|' + [r.pos, r.born, r.team, r.lg, r.latest, r.cap, r.pm[0], r.pm[1]].join('|')).join('\n');
  // Last five matches, one line per player: id|date;team;opponent;competition;minutes;rating|...
  window.cappedLast = (from = 0, to = 1e9) => Object.entries(load()).slice(from, to).map(([id, r]) => id + '|' + (r.last || []).map(m => m.join(';')).join('|')).join('\n');
  // To see what older seasons FotMob exposes for one player (for a 24-month window): await cappedProbe(688295)
  window.cappedProbe = async id => {
    const html = await (await fetch('/players/' + id)).text();
    const d = JSON.parse(html.match(/<script id="__NEXT_DATA__"[^>]*>([\s\S]*?)<\/script>/)[1]).props.pageProps.data;
    return JSON.stringify({ statSeasons: d.statSeasons, matchesUrl: d.matchesUrl, matchFilters: d.matchFilters, career: d.careerHistory }).slice(0, 6000);
  };
  window.cappedReset = () => { localStorage.removeItem('capped_pull'); return 'cleared'; };

  // ---- U20 pool: youth national team squads plus any senior-pool player born 2007 or later ----
  const YOUTH_TEAMS = [['USA', 'U20', 5876], ['USA', 'U19', 675263], ['USA', 'U18', 1846113], ['USA', 'U17', 5975], ['MEX', 'U20', 5880], ['MEX', 'U17', 5971], ['CAN', 'U20', 5869], ['CAN', 'U17', 265235]];
  const YNT = /^(USA|Mexico|Canada) U\d+$/;
  const pageData = async path => { const html = await (await fetch(path)).text(); return JSON.parse(html.match(/<script id="__NEXT_DATA__"[^>]*>([\s\S]*?)<\/script>/)[1]).props.pageProps; };
  window.cappedYouthSquads = async (minYear = 2007) => {
    const Y = {}, info = [];
    for (const [nat, lvl, id] of YOUTH_TEAMS) {
      try {
        const fd = Object.values((await pageData('/teams/' + id + '/squad')).fallback)[0]; let n = 0;
        for (const g of (fd.squad && fd.squad.squad) || []) {
          if (g.title === 'coach') continue;
          for (const m of g.members) {
            const yr = +(m.dateOfBirth || '0').slice(0, 4); if (yr < minYear) continue; n++;
            const o = Y[m.id] || (Y[m.id] = { id: m.id, nat, name: m.name, born: yr, dob: m.dateOfBirth, club: m.cname, grp: g.title, lv: [] }); o.lv.push(lvl);
          }
        }
        info.push(nat + ' ' + lvl + ': ' + n);
      } catch (e) { info.push(nat + ' ' + lvl + ' ERR ' + e.message); }
      await new Promise(r => setTimeout(r, 400));
    }
    localStorage.capped_youth = JSON.stringify(Y);
    const list = Object.values(Y).map(y => ({ id: y.id, nat: y.nat, name: y.name })), have = new Set(list.map(p => +p.id)), rows = load();
    for (const [id, r] of Object.entries(rows)) if (r.born >= minYear && !have.has(+id)) list.push({ id: +id, nat: r.nat || '', name: '' });
    localStorage.capped_ylist = JSON.stringify(list);
    return { info, pool: list.length };
  };
  const ysum = (p, d) => {
    const rm = d.recentMatches || [], a3 = ms => agg(ms).filter((_, i) => i !== 2);     // [minutes, appearances, rating]
    const sn = rm.filter(m => Object.values(TEAM).includes(m.teamName)), yn = rm.filter(m => YNT.test(m.teamName));
    const club = rm.filter(m => !Object.values(TEAM).includes(m.teamName) && !YNT.test(m.teamName));
    const by = {}; club.forEach(m => { const k = m.teamName + ' / ' + m.leagueName; (by[k] = by[k] || []).push(m); });
    const lg = Object.entries(by).map(([k, ms]) => [k, ...a3(ms)]).filter(x => x[1] > 0).sort((a, b) => b[1] - a[1]).slice(0, 4);
    return { C: a3(club), lg, YN: a3(yn), SN: a3(sn), pos: mainPos(d), dob: d.birthDate && d.birthDate.utcTime ? d.birthDate.utcTime.slice(0, 10) : '', team: d.primaryTeam ? d.primaryTeam.teamName : '' };
  };
  window.cappedYouthStart = () => {
    const players = JSON.parse(localStorage.capped_ylist || '[]'); window.__yDone = false; window.__yErrs = []; localStorage.removeItem('capped_ypull');
    (async () => {
      for (const p of players) {
        try { const d = (await pageData('/players/' + p.id)).data; const rows = JSON.parse(localStorage.capped_ypull || '{}'); rows[p.id] = ysum(p, d); localStorage.capped_ypull = JSON.stringify(rows); }
        catch (e) { window.__yErrs.push(p.id + ': ' + e.message); }
        await new Promise(r => setTimeout(r, 500));
      }
      window.__yDone = true;
    })();
    return 'started ' + players.length;
  };
  window.cappedYouthProgress = () => ({ stored: Object.keys(JSON.parse(localStorage.capped_ypull || '{}')).length, done: !!window.__yDone, errs: window.__yErrs || [] });

  // ---- Save everything as one file in the browser's Downloads folder (needs the owner's permission to download) ----
  window.cappedSave = () => {
    const g = k => JSON.parse(localStorage[k] || 'null');
    const text = JSON.stringify({ pulled: new Date().toISOString().slice(0, 10), senior: load(), youth: g('capped_youth') || {}, ypull: g('capped_ypull') || {}, ylist: g('capped_ylist') || [] });
    const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([text], { type: 'text/plain' })); a.download = 'capped_pull.txt';
    document.body.appendChild(a); a.click(); a.remove();
    return { bytes: text.length };
  };
})();

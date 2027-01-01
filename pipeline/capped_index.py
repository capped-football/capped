#!/usr/bin/env python3
"""Capped index. Reads players.json, clubs.json and fotmob.json in this folder and writes ../data.json.

Usage: python3 pipeline/capped_index.py [--check]
  --check  print the rankings and the biggest movers without writing data.json
"""
import json, os, sys, datetime
HERE = os.path.dirname(os.path.abspath(__file__))
load = lambda f: json.load(open(os.path.join(HERE, f), encoding='utf-8'))
VAL = load('values.json')['players'] if os.path.exists(os.path.join(HERE, 'values.json')) else {}   # market values, shown on pages, never scored

# league code: (strength 0-1, league games played so far this season). Update the game counts each run.
LG = {'PL': (1.0, 18), 'SA': (.92, 16), 'LL': (.92, 17), 'BL': (.92, 15), 'L1': (.85, 16), 'ER': (.68, 17), 'CH': (.55, 23),
      'MX': (.58, 17), 'SP': (.55, 15), 'ML': (.52, 20), 'RU': (.52, 18), 'SC': (.45, 18), 'DK': (.50, 18), 'GR': (.55, 15), 'PT': (.68, 15),
      'BE': (.62, 19), 'G2': (.55, 17), 'E2': (.55, 19), 'AT': (.48, 17), 'PO': (.48, 18), 'SE': (.42, 15), 'NO': (.42, 15), 'N2': (.40, 19),
      'E3': (.40, 22), 'RO': (.40, 20), 'CY': (.38, 15), 'AE': (.30, 10), 'US': (.28, 14), 'CP': (.25, 14), 'NP': (.22, 12), 'RG': (.22, 18), 'YT': (.15, 15),
      # leagues that only appear as a player's former club
      'TR': (.62, 17), 'I2': (.55, 18), 'SW': (.45, 18), 'HR': (.40, 18), 'P2': (.38, 15), 'G3': (.38, 19), 'B2': (.35, 17), 'E4': (.30, 22)}
LEAGUE_NAME = {'PL': 'Premier League', 'SA': 'Serie A', 'LL': 'LaLiga', 'BL': 'Bundesliga', 'L1': 'Ligue 1', 'ER': 'Eredivisie',
               'CH': 'Championship', 'MX': 'Liga MX', 'SP': 'Saudi Pro League', 'ML': 'MLS', 'RU': 'Russian Premier League',
               'SC': 'Scottish Premiership', 'DK': 'Danish Superliga', 'GR': 'Greek Super League', 'PT': 'Primeira Liga',
               'BE': 'Belgian Pro League', 'G2': '2. Bundesliga', 'E2': 'LaLiga 2', 'AT': 'Austrian Bundesliga', 'PO': 'Ekstraklasa',
               'SE': 'Allsvenskan', 'NO': 'Eliteserien', 'N2': 'Eerste Divisie', 'E3': 'League One', 'RO': 'Romanian Liga I',
               'CY': 'Cypriot First Division', 'AE': 'UAE Pro League', 'US': 'USL Championship', 'CP': 'Canadian Premier League',
               'NP': 'MLS Next Pro', 'RG': 'Regionalliga', 'YT': 'Youth league', 'TR': 'Süper Lig', 'I2': 'Serie B', 'SW': 'Swiss Super League',
               'HR': 'Croatian HNL', 'P2': 'Liga Portugal 2', 'G3': '3. Liga', 'B2': 'Belgian second division', 'E4': 'League Two'}
ADJ = {'C': .06, 'B': .01, 'M': -.04, 'A': -.01, 'G': .14}   # from the pool: 7.09 (outfield average, 12-month rating, 900+ minutes) minus each group's average. Recompute when the pool changes a lot.
POS = {'C': 'Centre back', 'B': 'Fullback', 'M': 'Midfielder', 'A': 'Attacker', 'G': 'Goalkeeper'}
CAPT = {'Tyler Adams', 'Edson Álvarez', 'Alphonso Davies'}
# National team strength (World Football Elo, eloratings.net, 31 Dec 2026). Used only where players from different countries
# are ranked together: country points are scaled by the team's level relative to the strongest of the three. Update a few times a year.
NT_ELO = {'MEX': 1842, 'USA': 1816, 'CAN': 1762}
NT_FACTOR = {n: round(((e - 1400) / 500) / max((x - 1400) / 500 for x in NT_ELO.values()), 2) for n, e in NT_ELO.items()}
cl = lambda x: max(0, min(1, x))


def slug(name):
    import unicodedata, re
    return re.sub(r'[^a-z0-9]+', '-', unicodedata.normalize('NFD', name).encode('ascii', 'ignore').decode().lower()).strip('-')


def older(f):
    """Estimated minutes and average rating for the year before the last 12 months, from season totals."""
    h = f.get('hist') or []
    if not h: return 0, 0
    mpa = min(90, f['S'][0] / f['sapps']) if f.get('sapps', 0) >= 5 else 75      # minutes per appearance
    split = '/' in h[0][0]                                                         # autumn-to-spring season
    cur = [x for x in h if x[0] == h[0][0] or ('/' in x[0]) != split and x[0][:4] == h[0][0][:4]]
    prev = [x for x in h if x not in cur]
    if split: parts = [(x[1] * .5, x[2]) for x in prev[:2]]                        # half of each of the two seasons before
    else: parts = [(x[1], x[2]) for x in prev[:1]]                                 # the whole previous calendar-year season
    parts = [(a, r) for a, r in parts if a and r]
    apps = sum(a for a, _ in parts)
    return (apps * mpa, sum(a * r for a, r in parts) / apps) if apps else (0, 0)


LG_BY_NAME = {v: k for k, v in LEAGUE_NAME.items()}
LG_BY_NAME.update({'LaLiga2': 'E2', 'Super League': 'GR', 'Superligaen': 'DK', 'Liga I': 'RO', 'Premiership': 'SC', 'Liga Portugal': 'PT', 'First Division A': 'BE'})
TEAMS = load('teams.json'); CLUBS = load('clubs.json')['clubs']
UNKNOWN = set()
import re
NOT_A_CLUB = re.compile(r'All-Stars|^(USA|Mexico|Canada|United States)( U\d+)?$|^Tunisia$')


def team_level(team, lg_name):
    """Level (0-1) of a team a player has minutes for: its club rating and league, from teams.json and clubs.json."""
    t = TEAMS.get(team)
    if not t:
        UNKNOWN.add(team + ' / ' + lg_name); return None
    opta = CLUBS.get(t['club'], {}).get('opta', 66.0)
    return .5 * cl((opta - 70) / 25) + .5 * LG[t['league']][0]


def earned_level(f, L, team_now):
    """Ratings are valued at the clubs where they were earned. Returns the blended level and the share of the weight earned elsewhere.
    Weights match the rating window: this season 3x, the rest of the last 12 months 1x, the year before 0.5x."""
    by = f.get('by'); w = {}
    if 'lw' in f:      # weights worked out in the browser: [match-minute weight, older-season appearance weight]
        mpa = min(90, f['S'][0] / f['sapps']) if f.get('sapps', 0) >= 5 else 75
        for t, v in f['lw'].items(): w[t] = (v[0] + v[1] * mpa, '')
    elif not by: return L, 0, ''
    else:
        for t, v in by.items(): w[t] = (3 * v[0] + v[2], v[4])
    w = {t: v for t, v in w.items() if not NOT_A_CLUB.search(t)}     # youth national teams and all-star games are not a club level
    ht = (f.get('ht') or []) if 'lw' not in f else []
    if ht:
        mpa = min(90, f['S'][0] / f['sapps']) if f.get('sapps', 0) >= 5 else 75
        split = '/' in ht[0][0]; names = []
        for x in ht:
            if x[0] not in names: names.append(x[0])
        cur = [n for n in names if n == names[0] or ('/' in n) != split and n[:4] == names[0][:4]]
        prev = [n for n in names if n not in cur][:2 if split else 1]
        for sn, t, apps, rt in ht:
            if sn in prev and apps and rt:
                o = w.get(t, (0, '')); w[t] = (o[0] + .5 * apps * mpa * (.5 if split else 1), o[1])
    tot = sum(x[0] for x in w.values())
    if not tot: return L, 0, ''
    lv = {t: team_level(t, lg) for t, (m, lg) in w.items() if m}
    away = sum(m for t, (m, lg) in w.items() if t != team_now) / tot
    Le = sum(m * (lv[t] if lv.get(t) is not None else L) for t, (m, lg) in w.items() if m) / tot
    top = max(w, key=lambda t: w[t][0])
    return Le, away, (top if top != team_now else '')


def score(p, f, club):
    Sm, Sr = f['S']; Lm = f['L']; Ym, Yr = f['Y']; form = f['form']
    WC, NF, FF, NP = f['WC'], f['NF'], f['FF'], f['NP']
    opta = club['opta']; lgL, G = LG[p['league']]
    L = .5 * cl((opta - 70) / 25) + .5 * lgL; adj = ADJ[p['pos']]
    Le, away, earned_at = earned_level(f, L, f.get('team', ''))   # level of the clubs where the ratings were earned
    # Club rating over about 24 months, weighted for recency: this season 3x, the rest of the last 12 months 1x,
    # the year before that 0.5x. The older year comes from season totals (appearances and average rating).
    old = max(Ym - Sm, 0); old_r = (Yr * Ym - Sr * Sm) / old if old else 0
    Mo, Ro = older(f)
    den = 3 * Sm + old + .5 * Mo
    r = (3 * Sm * Sr + old * old_r + .5 * Mo * Ro) / den if den else 0
    E = Ym + .5 * Mo                                    # effective minutes: older minutes count half
    perf = cl((r + adj - 6.3) / 1.5) if r else .4; conf = min(E / 1500, 1)
    q = (perf * conf + .4 * (1 - conf)) * min(E / 600, 1); quality = 40 * q * Le ** 1.5   # no club minutes, no club points
    share = min(Lm / (90 * G), 1); role = 15 * min(share / .8, 1) * L
    fm = 5 * cl(.5 + (form - r) / 2.0) if r and form and Ym else (2.5 if E >= 600 else 0)
    parts = [(3, WC[0], WC[3]), (1.5, NF[0], NF[3]), (1, FF[0], FF[3]), (.75, NP[0], NP[1])]
    Wm = sum(w * m for w, m, _ in parts); Wr = sum(w * m for w, m, rt in parts if rt)
    # For country, an adjusted 6.6 is a poor game and earns nothing; 7.8 earns full marks.
    Rn = sum(w * m * rt for w, m, rt in parts if rt) / Wr if Wr else 0
    nq = cl((Rn + adj - 6.6) / 1.2) if Rn else .4; real = WC[0] + NF[0] + FF[0] + NP[0]; sh = real / (real + 600)   # confidence follows real minutes, not weighted ones
    prior = cl(q * Le ** 1.5 / .75); vol = min(Wm / 1000, 1)
    # With little or no time for his country, a player still keeps 30% of what his club level projects.
    natperf = 30 * ((nq * sh + prior * (1 - sh)) * vol + .3 * prior * (1 - vol))
    stand = 8 * (.5 * min((NF[1] + NF[2] + FF[1] + FF[2]) / 3, 1) + .5 * (1 if WC[1] + WC[2] > 0 else 0))
    cap = 2 if p['name'] in CAPT else 0
    awards = 0
    if 'pm' in f:   # rows pulled since captaincy and awards were added
        # Captain: 2 for the national team captain, 1 for a club captain. Awards: player of the match, 0.4 each for club and 0.8 for country, up to 2.
        cap = 2 if p['name'] in CAPT else (1 if f.get('cap') else 0)
        awards = min(2, .4 * f['pm'][0] + .8 * f['pm'][1])
        stand = stand * 6 / 8   # Standing is worth 6 once awards take 2
    r1 = lambda v: round(v, 1)
    return dict(id=p['id'], nat=p['nat'], name=p['name'], slug=slug(p['name']), league_mins=Lm, year_mins=Ym, form_avg=form, share=round(share, 2), pm=f.get('pm', [0, 0]), wc_squad=WC[1] + WC[2] > 0, squads_fall=NF[1] + NF[2] + FF[1] + FF[2], older_mins=round(older(f)[0]), older_rating=round(older(f)[1], 2), caps_fall=NF[1] + FF[1], nat_mins=WC[0] + NF[0] + FF[0] + NP[0], pos=POS[p['pos']], grp=p['pos'], ps=p.get('fmpos') or p['pos'], club=p['club'], league=LEAGUE_NAME[p['league']],
                opta=opta, opta_est=bool(club.get('estimate')), born=p.get('born', 0), earned_at=earned_at, away=round(away, 2), nat_vol=round(vol, 2), club_rank=club.get('rank', 0), value=(lambda x: x.get('v', 0) if x.get('c', 0) >= 3 or x.get('fixed') else 0)(VAL.get(p['name'], {})), score=r1(quality + role + fm + natperf + stand + cap + awards), awards=r1(awards), v2='pm' in f,
                clubpts=r1(quality + role + fm), countrypts=r1(natperf + stand + cap + awards), quality=r1(quality), role=r1(role),
                form=r1(fm), natperf=r1(natperf), standing=r1(stand), cap=cap, rating=round(r, 2), mins=Sm,
                wc_min=WC[0], wc_rating=WC[3])


def main():
    players, clubs, fot = load('players.json'), load('clubs.json'), load('fotmob.json')
    missing = [p['name'] for p in players if str(p['id']) not in fot['rows'] or p['club'] not in clubs['clubs']]
    if missing: sys.exit('Missing FotMob row or club rating for: ' + ', '.join(missing))
    out = sorted((score(p, fot['rows'][str(p['id'])], clubs['clubs'][p['club']]) for p in players), key=lambda x: (-x['score'], x['name']))
    for o in out: o['reg'] = round(o['clubpts'] + o['countrypts'] * NT_FACTOR[o['nat']], 1)   # score used on cross-country lists
    if UNKNOWN: print('Teams with minutes but no entry in teams.json (valued at the current club for now):\n  ' + '\n  '.join(sorted(UNKNOWN)))
    path = os.path.join(HERE, '..', 'data.json')
    hist = os.path.join(HERE, '..', 'history')
    # Movement is measured against the latest snapshot from an earlier date.
    earlier = sorted(f for f in os.listdir(hist) if f.endswith('.json') and f[:10] < fot['pulled']) if os.path.isdir(hist) else []
    prev = json.load(open(os.path.join(hist, earlier[-1]), encoding='utf-8')) if earlier else {}
    for n in ['USA', 'MEX', 'CAN']:
        for i, o in enumerate([x for x in out if x['nat'] == n], 1):
            o['rank'] = i
            was = prev.get('players', {}).get(o['name'])
            if was: o['prev'], o['prank'] = was[0], was[1]
    for n in ['USA', 'MEX', 'CAN']:
        print(n + ': ' + ' | '.join('%d %s %.1f' % (o['rank'], o['name'], o['score']) for o in [x for x in out if x['nat'] == n][:12]))
    moves = sorted(((o['score'] - o['prev'], o['name']) for o in out if 'prev' in o), key=lambda t: -abs(t[0]))
    print('Biggest moves since %s: ' % (earlier[-1][:10] if earlier else 'n/a') + (', '.join('%s %+.1f' % (n, d) for d, n in moves[:10] if abs(d) >= .05) or 'none'))
    if '--check' in sys.argv: return
    json.dump(dict(updated=fot['pulled'], opta_updated=clubs['updated'], nt={n: dict(elo=NT_ELO[n], factor=NT_FACTOR[n]) for n in NT_ELO}, prev_date=earlier[-1][:10] if earlier else None, players=out),
              open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    os.makedirs(hist, exist_ok=True)
    json.dump(dict(date=fot['pulled'], players={o['name']: [o['score'], o['rank']] for o in out}),
              open(os.path.join(hist, fot['pulled'] + '.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    print('Wrote data.json and history/%s.json,' % fot['pulled'], len(out), 'players')


if __name__ == '__main__':
    main()

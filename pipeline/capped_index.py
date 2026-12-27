#!/usr/bin/env python3
"""Capped index. Reads players.json, clubs.json and fotmob.json in this folder and writes ../data.json.

Usage: python3 pipeline/capped_index.py [--check]
  --check  print the rankings and the biggest movers without writing data.json
"""
import json, os, sys, datetime
HERE = os.path.dirname(os.path.abspath(__file__))
load = lambda f: json.load(open(os.path.join(HERE, f), encoding='utf-8'))

# league code: (strength 0-1, league games played so far this season). Update the game counts each run.
LG = {'PL': (1.0, 17), 'SA': (.92, 16), 'LL': (.92, 17), 'BL': (.92, 14), 'L1': (.85, 15), 'ER': (.68, 17), 'CH': (.55, 23),
      'MX': (.58, 17), 'SP': (.55, 15), 'ML': (.52, 20), 'RU': (.52, 18), 'SC': (.45, 18), 'DK': (.50, 18), 'GR': (.55, 15), 'PT': (.68, 15)}
LEAGUE_NAME = {'PL': 'Premier League', 'SA': 'Serie A', 'LL': 'LaLiga', 'BL': 'Bundesliga', 'L1': 'Ligue 1', 'ER': 'Eredivisie',
               'CH': 'Championship', 'MX': 'Liga MX', 'SP': 'Saudi Pro League', 'ML': 'MLS', 'RU': 'Russian Premier League',
               'SC': 'Scottish Premiership', 'DK': 'Danish Superliga', 'GR': 'Greek Super League', 'PT': 'Primeira Liga'}
ADJ = {'C': .2, 'B': .05, 'M': .1, 'A': 0}          # rating adjustment by position group
POS = {'C': 'Centre back', 'B': 'Fullback', 'M': 'Midfielder', 'A': 'Attacker'}
CAPT = {'Tyler Adams', 'Edson Álvarez', 'Alphonso Davies'}
cl = lambda x: max(0, min(1, x))


def score(p, f, club):
    Sm, Sr = f['S']; Lm = f['L']; Ym, Yr = f['Y']; form = f['form']
    WC, NF, FF, NP = f['WC'], f['NF'], f['FF'], f['NP']
    opta = club['opta']; lgL, G = LG[p['league']]
    L = .5 * cl((opta - 70) / 25) + .5 * lgL; adj = ADJ[p['pos']]
    old = max(Ym - Sm, 0); den = 3 * Sm + old
    r = ((3 * Sm * Sr + old * ((Yr * Ym - Sr * Sm) / old if old else 0)) / den) if den else 0
    perf = cl((r + adj - 6.3) / 1.5) if r else .4; conf = min(Ym / 1500, 1)
    q = perf * conf + .4 * (1 - conf); quality = 40 * q * L ** 1.5
    share = min(Lm / (90 * G), 1); role = 15 * min(share / .8, 1) * L
    fm = 5 * cl(.5 + (form - r) / 2.0) if r and form else 2.5
    parts = [(3, WC[0], WC[3]), (1.5, NF[0], NF[3]), (1, FF[0], FF[3]), (.75, NP[0], NP[1])]
    Wm = sum(w * m for w, m, _ in parts); Wr = sum(w * m for w, m, rt in parts if rt)
    Rn = sum(w * m * rt for w, m, rt in parts if rt) / Wr if Wr else 0
    nq = cl((Rn + adj - 6.3) / 1.5) if Rn else .4; real = WC[0] + NF[0] + FF[0] + NP[0]; sh = real / (real + 600)   # confidence follows real minutes, not weighted ones
    prior = cl(q * L ** 1.5 / .75); natperf = 30 * (nq * sh + prior * (1 - sh)) * min(Wm / 1000, 1)
    stand = 8 * (.5 * min((NF[1] + NF[2] + FF[1] + FF[2]) / 3, 1) + .5 * (1 if WC[1] + WC[2] > 0 else 0))
    cap = 2 if p['name'] in CAPT else 0
    r1 = lambda v: round(v, 1)
    return dict(nat=p['nat'], name=p['name'], pos=POS[p['pos']], club=p['club'], league=LEAGUE_NAME[p['league']],
                opta=opta, opta_est=bool(club.get('estimate')), score=r1(quality + role + fm + natperf + stand + cap),
                clubpts=r1(quality + role + fm), countrypts=r1(natperf + stand + cap), quality=r1(quality), role=r1(role),
                form=r1(fm), natperf=r1(natperf), standing=r1(stand), cap=cap, rating=round(r, 2), mins=Sm,
                wc_min=WC[0], wc_rating=WC[3])


def main():
    players, clubs, fot = load('players.json'), load('clubs.json'), load('fotmob.json')
    missing = [p['name'] for p in players if str(p['id']) not in fot['rows'] or p['club'] not in clubs['clubs']]
    if missing: sys.exit('Missing FotMob row or club rating for: ' + ', '.join(missing))
    out = sorted((score(p, fot['rows'][str(p['id'])], clubs['clubs'][p['club']]) for p in players), key=lambda x: (-x['score'], x['name']))
    path = os.path.join(HERE, '..', 'data.json')
    try: prev = {x['name']: x['score'] for x in json.load(open(path, encoding='utf-8'))['players']}
    except Exception: prev = {}
    for n in ['USA', 'MEX', 'CAN']:
        print(n + ': ' + ' | '.join('%d %s %.1f' % (i, o['name'], o['score']) for i, o in enumerate([x for x in out if x['nat'] == n][:10], 1)))
    moves = sorted(((o['score'] - prev[o['name']], o['name']) for o in out if o['name'] in prev), key=lambda t: -abs(t[0]))
    print('Biggest moves: ' + ', '.join('%s %+.1f' % (n, d) for d, n in moves[:8] if abs(d) >= .05) or 'none')
    if '--check' in sys.argv: return
    json.dump(dict(updated=fot['pulled'], opta_updated=clubs['updated'], players=out), open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    print('Wrote data.json,', len(out), 'players')


if __name__ == '__main__':
    main()

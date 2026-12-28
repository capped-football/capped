#!/usr/bin/env python3
"""Build the U20 page from youth.json. Players born 2007 or later (the 2027 U-20 World Cup age group).

Prospect score, 0 to 100:
  Senior football 60: 35 for how much he plays, weighted by the level of each competition; 25 for how well, from match ratings.
  Age 15: the younger he is while doing it, the more it counts. Born 2009 or later 15, 2008 10, 2007 5. Scaled by how much he plays.
  National team 25: 20 for senior national team minutes, weighted by competition as in the senior index; 5 for youth national team minutes.
  Senior internationals also count as senior football in the first part: World Cup minutes at full level, others at 0.7.
"""
import html, json, os, re, unicodedata
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
E = html.escape
NATS = ['USA', 'MEX', 'CAN']
NAME = {'USA': 'United States', 'MEX': 'Mexico', 'CAN': 'Canada'}
# Level of each competition, Premier League = 1. Judgement calls, same scale as the senior index.
LEVEL = {'MLS': .52, 'Liga MX': .58, 'Championship': .55, 'MLS Next Pro': .22, 'Liga de Expansión MX': .28, 'Regionalliga': .22, 'Ettan': .18,
         'Premier League 2': .20, 'USL Championship': .28, 'UEFA Youth League': .20, 'Eliteserien': .42, '1. Division': .30, 'Premiership': .45,
         'Leagues Cup': .50, 'Open Cup': .35, 'CONCACAF Champions Cup': .55, 'Canadian Championship': .30, 'EFL Trophy': .25, 'DFB Pokal': .50,
         'Champions League': 1.0, 'Norgesmesterskapet': .30, 'USL Cup': .25, 'Club Friendlies': 0, 'MLS All-Star Game': 0,
         'Serie A': .92, 'LaLiga': .92, 'Bundesliga': .92, 'Ligue 1': .85, 'Eredivisie': .68, 'Liga Portugal': .68, 'Superligaen': .50, 'Allsvenskan': .42}
CPL = ('Ottawa', 'Vancouver FC', 'Inter Toronto', 'Forge', 'Cavalry', 'Pacific', 'Halifax', 'Valour', 'York')
cl = lambda x: max(0, min(1, x))


def level(entry):
    team, lg = entry.split(' / ', 1)
    if lg == 'Premier League': return .25 if any(c in team for c in CPL) else 1.0
    return LEVEL.get(lg, .2)


def slug(name):
    return re.sub(r'[^a-z0-9]+', '-', unicodedata.normalize('NFD', name).encode('ascii', 'ignore').decode().lower()).strip('-')


def score(p, senior_rows):
    # Senior national team minutes: split by competition when the player is in the senior pool, else counted as friendlies.
    f = senior_rows.get(str(p['id']))
    wc, other = (f['WC'][0], f['NF'][0] + f['FF'][0] + f['NP'][0]) if f else (0, p['SN'][0])
    caps = 3 * wc + 1.5 * f['NF'][0] + f['FF'][0] + .75 * f['NP'][0] if f else other        # same weights as the senior index
    # Level-weighted minutes: club competitions, plus senior internationals (World Cup at 1.0, the rest at 0.7).
    lm = sum(e[1] * level(e[0]) for e in p['lg']) + wc * 1.0 + other * .7
    vol = cl(lm / 1200)
    mins, _, r = p['C']
    perf = cl((r - 6.3) / 1.5) if r else .4
    conf = min(mins / 1500, 1)
    q = perf * conf + .4 * (1 - conf)
    senior = 35 * vol + 25 * q * vol ** .5
    age = {2007: 5, 2008: 10}.get(p['born'], 15) * cl(vol * 2)
    nat = 20 * cl(caps / 900) + 5 * cl(p['YN'][0] / 400)
    main = max(p['lg'], key=lambda e: e[1])[0].split(' / ', 1)[1] if p['lg'] else ''
    return dict(p, score=round(senior + age + nat, 1), senior=round(senior, 1), age=round(age, 1), natpts=round(nat, 1), main=main, slug=slug(p['name']))


def main():
    y = json.load(open(os.path.join(ROOT, 'pipeline', 'youth.json'), encoding='utf-8'))
    rows = json.load(open(os.path.join(ROOT, 'pipeline', 'fotmob.json'), encoding='utf-8'))['rows']
    P = sorted((score(p, rows) for p in y['players'] if p['born'] >= 2007), key=lambda x: (-x['score'], x['name']))
    import datetime
    t = datetime.date.fromisoformat(y['pulled']); date = '%d %s %d' % (t.day, t.strftime('%B'), t.year)
    cols = []
    for n in NATS:
        rows = []
        for i, p in enumerate([q for q in P if q['nat'] == n][:30], 1):
            page = os.path.exists(os.path.join(ROOT, 'players', p['slug'], 'index.html')) and p['senior_pool']
            tag, end = ('a class="row%s" href="/players/%s/"' % (' top' if i == 1 else '', p['slug']), 'a') if page else ('div class="row%s"' % (' top' if i == 1 else ''), 'div')
            rows.append('<li><%s><span class="rk">%d</span><span class="ps">%s</span><span class="nm">%s</span><span class="mt">%d %s</span><span class="sc">%d</span></%s></li>'
                        % (tag, i, E(p['pos']), E(p['name']), p['born'], E(p['team']), round(p['score']), end))
        cols.append('<div class="on"><h2 class="anton code" style="border:0;padding:0;margin-top:0" aria-label="%s">%s</h2><ol>%s</ol></div>' % (NAME[n], n, ''.join(rows)))
    page = '''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Capped U20: the best players born 2007 or later for USA, Mexico and Canada</title>
<meta name="description" content="A ranking of the under-20 player pools for the United States, Mexico and Canada, by how much senior football each player gets, at what level, and how young he is.">
<link rel="canonical" href="https://capped.football/u20/">
<meta property="og:title" content="Capped U20">
<meta property="og:image" content="https://capped.football/share.png">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="data:image/svg+xml,%%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%%3E%%3Crect width='32' height='32' fill='%%23111'/%%3E%%3Cpath d='M22 12a7 7 0 1 0 0 8' fill='none' stroke='%%23FFE14A' stroke-width='5'/%%3E%%3C/svg%%3E">
<link rel="stylesheet" href="/site.css">
<style>.u20 .three>div{display:block}div.row{cursor:default}@media (max-width:759px){.u20 .three{gap:36px}}</style>
</head>
<body>
<div class="wrap u20">
<header>
  <a class="anton" href="/">CAPPED</a>
  <nav><span class="date">%s</span><a href="/u20/">U20</a><a href="/#region">Region</a><a href="/#compare">Compare</a><a href="/method.html">Method</a></nav>
</header>
<main>
<div class="bar"><span><b style="font-weight:500">U20</b></span><span class="date">Born 2007 or later</span></div>
<section class="three" aria-label="U20 rankings by country">%s</section>
</main>
<footer><span>capped.football <a href="/method.html">Method</a></span></footer>
</div>
</body>
</html>
''' % (date, ''.join(cols))
    os.makedirs(os.path.join(ROOT, 'u20'), exist_ok=True)
    open(os.path.join(ROOT, 'u20', 'index.html'), 'w', encoding='utf-8').write(page)
    json.dump(dict(updated=y['pulled'], players=P), open(os.path.join(ROOT, 'u20', 'data.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    for n in NATS:
        print(n + ': ' + ' | '.join('%d %s (%d) %.0f' % (i, p['name'], p['born'], p['score']) for i, p in enumerate([q for q in P if q['nat'] == n][:12], 1)))
    unk = sorted({e[0].split(' / ', 1)[1] for p in P for e in p['lg']} - set(LEVEL) - {'Premier League'})
    if unk: print('Competitions on the default level:', ', '.join(unk))


if __name__ == '__main__':
    main()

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
    ordinal = lambda n: '%d%s' % (n, 'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th'))
    senior = {p['id']: p for p in json.load(open(os.path.join(ROOT, 'data.json'), encoding='utf-8'))['players']}
    by_nat = {n: [q for q in P if q['nat'] == n] for n in NATS}
    for n in NATS:
        for i, p in enumerate(by_nat[n], 1): p['rank'] = i

    def row(p, me=None):
        return ('<li><a class="row%s" href="/u20/%s/"><span class="rk">%d</span><span class="ps">%s</span><span class="nm">%s<span class="sub">%d. %s</span></span><span class="sc">%d</span></a></li>'
                % (' top' if p['rank'] == 1 and me is None else (' me' if p is me else ''), p['slug'], p['rank'], E(p['pos']), E(p['name']), p['born'], E(p['team']), round(p['score'])))

    head = '''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>%s</title>
<meta name="description" content="%s">%s
<link rel="canonical" href="https://capped.football%s">
<meta property="og:title" content="%s">
<meta property="og:image" content="https://capped.football/share.png">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="data:image/svg+xml,%%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%%3E%%3Crect width='32' height='32' fill='%%23111'/%%3E%%3Cpath d='M22 12a7 7 0 1 0 0 8' fill='none' stroke='%%23FFE14A' stroke-width='5'/%%3E%%3C/svg%%3E">
<link rel="stylesheet" href="/site.css">
</head>
<body>
<div class="wrap u20">
<header>
  <a class="anton" href="/">CAPPED</a>
  <nav><span class="date">%s</span><a href="/u20/">U20</a><a href="/#region">Region</a><a href="/#compare">Compare</a><a href="/method.html">Method</a></nav>
</header>
<main>
'''
    foot = '</main>\n<footer><span>capped.football <a href="/method.html">Method</a></span></footer>\n</div>\n</body>\n</html>\n'
    # one page per U20 player
    import shutil
    for d0 in os.listdir(os.path.join(ROOT, 'u20')) if os.path.isdir(os.path.join(ROOT, 'u20')) else []:
        if os.path.isdir(os.path.join(ROOT, 'u20', d0)): shutil.rmtree(os.path.join(ROOT, 'u20', d0))
    urls = []
    for p in P:
        pool = by_nat[p['nat']]; i = pool.index(p); around = pool[max(0, i - 2):i + 3]
        thin = p['C'][0] < 300 and p['SN'][0] + p['YN'][0] < 90
        kv = []
        add = lambda k, v: kv.append('<span>%s</span><span>%s</span>' % (k, v))
        add('Club minutes, last 12 months', '{:,}'.format(p['C'][0]))
        if p['C'][2]: add('Club rating', '%.2f' % p['C'][2])
        for e in p['lg']: add(E(e[0].replace(' / ', ', ')), '{:,} min{}'.format(e[1], ', %.2f' % e[3] if e[3] else ''))
        add('Senior national team minutes', '{:,}'.format(p['SN'][0]))
        add('Youth national team minutes', '{:,}'.format(p['YN'][0]))
        bars = '<div class="parts">' + ''.join('<span>%s</span><span class="bar2"><i style="width:%.0f%%"></i></span><span>%.1f / %d</span>' % (lab, max(0, min(100, v / mx * 100)), v, mx)
                                                for lab, v, mx in (('Senior football', p['senior'], 60), ('Age', p['age'], 15), ('National team', p['natpts'], 25))) + '</div>'
        sp = senior.get(p['id'])
        sen = '<li><a href="/players/%s/">Senior ranking: %s in the %s pool</a></li>' % (sp['slug'], ordinal(sp['rank']), p['nat']) if sp else ''
        title = '%s: Capped U20 score %d, %s in the %s under-20 pool' % (p['name'], round(p['score']), ordinal(p['rank']), p['nat'])
        desc = '%s, born %d, %s. %s of %d %s players born 2007 or later.' % (p['name'], p['born'], p['team'], ordinal(p['rank']), len(pool), NAME[p['nat']])
        body = ('<div class="who"><h1>%s</h1><p>%s. %s. Born %d.</p></div><div class="lead"><b>%d</b><ul><li>%s of %d in the %s U20 pool</li><li>%s of %d across USA, Mexico and Canada</li>%s</ul></div>'
                '<div class="two"><section><h2>Where the score comes from</h2>%s</section><section><h2>The numbers</h2><div class="kv">%s</div></section>'
                '<section><h2>Around him</h2><ol>%s</ol></section></div>') % (
                E(p['name']), E(NAME[p['nat']]), E(p['team']), p['born'], round(p['score']), ordinal(p['rank']), len(pool), p['nat'], ordinal(P.index(p) + 1), len(P), sen,
                bars, ''.join(kv), ''.join(row(q, p) for q in around))
        os.makedirs(os.path.join(ROOT, 'u20', p['slug']), exist_ok=True)
        open(os.path.join(ROOT, 'u20', p['slug'], 'index.html'), 'w', encoding='utf-8').write(
            head % (E(title), E(desc), '\n<meta name="robots" content="noindex">' if thin else '', '/u20/%s/' % p['slug'], E(title), date) + body + foot)
        if not thin: urls.append('https://capped.football/u20/%s/' % p['slug'])
    cols = ['<div class="on"><h2 class="anton code" style="border:0;padding:0;margin-top:0" aria-label="%s">%s</h2><ol>%s</ol></div>' % (NAME[n], n, ''.join(row(p) for p in by_nat[n][:30])) for n in NATS]
    listing = (head % ('Capped U20: the best players born 2007 or later for USA, Mexico and Canada',
                       'A ranking of the under-20 player pools for the United States, Mexico and Canada, by how much senior football each player gets, at what level, and how young he is.',
                       '', '/u20/', 'Capped U20', date)
               + '<div class="bar"><span><b style="font-weight:500">U20</b></span><span class="date">Born 2007 or later</span></div>\n<section class="three" aria-label="U20 rankings by country">%s</section>\n' % ''.join(cols) + foot)
    json.dump(urls, open(os.path.join(ROOT, 'pipeline', 'u20_urls.json'), 'w'))
    os.makedirs(os.path.join(ROOT, 'u20'), exist_ok=True)
    open(os.path.join(ROOT, 'u20', 'index.html'), 'w', encoding='utf-8').write(listing)
    json.dump(dict(updated=y['pulled'], players=P), open(os.path.join(ROOT, 'u20', 'data.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    for n in NATS:
        print(n + ': ' + ' | '.join('%d %s (%d) %.0f' % (i, p['name'], p['born'], p['score']) for i, p in enumerate([q for q in P if q['nat'] == n][:12], 1)))
    unk = sorted({e[0].split(' / ', 1)[1] for p in P for e in p['lg']} - set(LEVEL) - {'Premier League'})
    if unk: print('Competitions on the default level:', ', '.join(unk))


if __name__ == '__main__':
    main()

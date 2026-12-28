#!/usr/bin/env python3
"""Build one page per player from data.json and history/. Run after capped_index.py.

Every line on a page is a fact computed from the data. No generated prose.
Players with too little data get a page, but it is kept out of search (noindex) and out of sitemap.xml.
"""
import glob, html, json, os, shutil
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
SITE = 'https://capped.football'
E = html.escape
NAT = {'USA': 'United States', 'MEX': 'Mexico', 'CAN': 'Canada'}
GROUP = {'G': 'goalkeepers', 'C': 'centre backs', 'B': 'fullbacks', 'M': 'midfielders', 'A': 'attackers'}
PARTS = [('Club', None, 'clubpts', 60), ('Quality', 'quality', '', 40), ('Role', 'role', '', 15), ('Form', 'form', '', 5),
         ('Country', None, 'countrypts', 40), ('National team', 'natperf', '', 30), ('Standing', 'standing', '', 8), ('Captain', 'cap', '', 2)]


def ordinal(n):
    return '%d%s' % (n, 'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th'))


def day(d):
    import datetime
    t = datetime.date.fromisoformat(d)
    return '%d %s %d' % (t.day, t.strftime('%B'), t.year)


def short(d):
    import datetime
    t = datetime.date.fromisoformat(d)
    return '%d %s' % (t.day, t.strftime('%b'))


def parts(p):
    out = ['<div class="parts">']
    plist = [('Standing', 'standing', '', 6) if x[1] == 'standing' else x for x in PARTS] + [('Awards', 'awards', '', 2)] if p.get('v2') else PARTS
    for label, key, head, mx in plist:
        if not key:
            out.append('<div class="hd"><span>%s</span><span>%.1f of %d</span></div>' % (label, p[head], mx)); continue
        v = float(p[key])
        out.append('<span>%s</span><span class="bar2"><i style="width:%.0f%%"></i></span><span>%.1f / %d</span>' % (label, max(0, min(100, v / mx * 100)), v, mx))
    return ''.join(out) + '</div>'


def rows(players, me, rank_of):
    return '<ol>' + ''.join(
        '<li><a class="row%s" href="/players/%s/"><span class="rk">%d</span><span class="ps">%s</span><span class="nm">%s</span><span class="mt">%s</span><span class="sc">%d</span></a></li>'
        % (' me' if q is me else '', q['slug'], rank_of(q), E(q['ps']), E(q['name']), E(q['club']), round(q['score'])) for q in players) + '</ol>'


def page(p, P, hist, updated, last):
    nat = [q for q in P if q['nat'] == p['nat']]
    grp = [q for q in nat if q['grp'] == p['grp']]
    reg_rank = P.index(p) + 1
    grp_rank = grp.index(p) + 1
    i = nat.index(p)
    around = nat[max(0, i - 2):i + 3]
    thin = p['year_mins'] < 600 and p['nat_mins'] < 90
    title = '%s: Capped score %d, %s in the %s pool' % (p['name'], round(p['score']), ordinal(p['rank']), p['nat'])
    desc = '%s, %s, %s. %s of %d %s players, %s among %s. Club %.1f of 60, country %.1f of 40.' % (
        p['name'], p['pos'].lower(), p['club'], ordinal(p['rank']), len(nat), NAT[p['nat']], ordinal(grp_rank), GROUP[p['grp']], p['clubpts'], p['countrypts'])
    kv = []
    add = lambda k, v: kv.append('<span>%s</span><span>%s</span>' % (k, v))
    if p['mins']:
        add('Club rating, weighted to recent', '%.2f' % p['rating'])
        add('Minutes this season', '{:,}'.format(p['mins']))
        add('League minutes this season', '{:,}'.format(p['league_mins']))
        if p['form_avg']: add('Last six matches', '%.2f' % p['form_avg'])
    else:
        add('Minutes this season', '0')
    add('Club strength', '%s of 100%s' % (p['opta'], ', estimate' if p['opta_est'] else ''))
    if p['wc_min']: add('2026 World Cup', '%d minutes, %.2f' % (p['wc_min'], p['wc_rating']))
    add('Appearances since the World Cup', str(p['caps_fall']))
    add('National team minutes, 2026', '{:,}'.format(p['nat_mins']))
    ms = last.get(str(p.get('id')), [])
    last_html = ''
    if ms:
        last_html = '<section><h2>Last five matches</h2><div class="kv">' + ''.join(
            '<span>%s. %s v %s<br><span class="rk">%s</span></span><span>%s min%s</span>' % (short(m[0]), E(m[1]), E(m[2]), E(m[3]), m[4], ', %s' % m[5] if m[5] else '')
            for m in ms) + '</div></section>'
    track = [(d, h['players'][p['name']]) for d, h in hist if p['name'] in h['players']]
    hist_html = ''
    if len(track) > 1:
        hist_html = '<h2>Week by week</h2><div class="kv">' + ''.join(
            '<span>%s</span><span>%s, %.1f</span>' % (day(d), ordinal(v[1]), v[0]) for d, v in reversed(track[-12:])) + '</div>'
    moved = ''
    if p.get('prev') is not None and abs(p['score'] - p['prev']) >= .05:
        moved = '<li>%s %.1f since last week</li>' % ('Up' if p['score'] > p['prev'] else 'Down', abs(p['score'] - p['prev']))
    ld = json.dumps({'@context': 'https://schema.org', '@type': 'Person', 'name': p['name'], 'nationality': NAT[p['nat']],
                     'memberOf': {'@type': 'SportsTeam', 'name': p['club']}}, ensure_ascii=False)
    return '''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>%s</title>
<meta name="description" content="%s">%s
<link rel="canonical" href="%s/players/%s/">
<meta property="og:title" content="%s">
<meta property="og:description" content="%s">
<meta property="og:image" content="%s/share.png">
<meta property="og:type" content="profile">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="data:image/svg+xml,%%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%%3E%%3Crect width='32' height='32' fill='%%23111'/%%3E%%3Cpath d='M22 12a7 7 0 1 0 0 8' fill='none' stroke='%%23FFE14A' stroke-width='5'/%%3E%%3C/svg%%3E">
<link rel="stylesheet" href="/site.css">
<script type="application/ld+json">%s</script>
</head>
<body>
<div class="wrap">
<header>
  <a class="anton" href="/">CAPPED</a>
  <nav><span class="date">%s</span><a href="/u20/">U20</a><a href="/#region">Region</a><a href="/#compare">Compare</a><a href="/method.html">Method</a></nav>
</header>
<main>
<div class="who">
<h1>%s</h1>
<p>%s. %s, %s.%s</p>
</div>
<div class="lead">
<b>%d</b>
<ul>
<li>%s of %d in the %s pool</li>
<li>%s of %d %s %s</li>
<li>%s of %d across USA, Mexico and Canada</li>%s
</ul>
</div>
<div class="two">
<section><h2>Where the score comes from</h2>%s</section>
<section><h2>The numbers</h2><div class="kv">%s</div></section>
<section><h2>Around him</h2>%s</section>
<section><h2>%s %s</h2>%s</section>
%s
</div>
%s
</main>
<footer><span>capped.football <a href="/method.html">Method</a></span></footer>
</div>
</body>
</html>
''' % (E(title), E(desc), '\n<meta name="robots" content="noindex">' if thin else '', SITE, p['slug'], E(title), E(desc), SITE, ld,
       day(updated), E(p['name']), E(NAT[p['nat']]), E(p['club']), E(p['league']), ' Born %d.' % p['born'] if p.get('born') else '',
       round(p['score']), ordinal(p['rank']), len(nat), p['nat'], ordinal(grp_rank), len(grp), p['nat'], GROUP[p['grp']],
       ordinal(reg_rank), len(P), moved, parts(p), ''.join(kv),
       rows(around, p, lambda q: q['rank']), p['nat'], GROUP[p['grp']], rows(grp[:6] if p in grp[:6] else grp[:5] + [p], p, lambda q: grp.index(q) + 1), last_html,
       hist_html), thin


def main():
    d = json.load(open(os.path.join(ROOT, 'data.json'), encoding='utf-8'))
    P = sorted(d['players'], key=lambda x: (-x['score'], x['name']))
    hist = sorted((os.path.basename(f)[:10], json.load(open(f, encoding='utf-8'))) for f in glob.glob(os.path.join(ROOT, 'history', '*.json')))
    lp = os.path.join(ROOT, 'pipeline', 'last5.json')
    last = json.load(open(lp, encoding='utf-8'))['last'] if os.path.exists(lp) else {}
    out = os.path.join(ROOT, 'players')
    shutil.rmtree(out, ignore_errors=True)
    urls = [SITE + '/', SITE + '/u20/', SITE + '/method.html']
    thin_n = 0
    for p in P:
        text, thin = page(p, P, hist, d['updated'], last)
        os.makedirs(os.path.join(out, p['slug']), exist_ok=True)
        open(os.path.join(out, p['slug'], 'index.html'), 'w', encoding='utf-8').write(text)
        if thin: thin_n += 1
        else: urls.append('%s/players/%s/' % (SITE, p['slug']))
    up = os.path.join(ROOT, 'pipeline', 'u20_urls.json')
    if os.path.exists(up): urls += json.load(open(up))
    open(os.path.join(ROOT, 'sitemap.xml'), 'w').write(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' +
        ''.join('<url><loc>%s</loc><lastmod>%s</lastmod></url>\n' % (u, d['updated']) for u in urls) + '</urlset>\n')
    open(os.path.join(ROOT, 'robots.txt'), 'w').write('User-agent: *\nAllow: /\nSitemap: %s/sitemap.xml\n' % SITE)
    print('Built %d player pages (%d kept out of search for thin data), sitemap with %d URLs' % (len(P), thin_n, len(urls)))


if __name__ == '__main__':
    main()

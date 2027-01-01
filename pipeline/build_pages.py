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
THE = {'USA': 'the United States', 'MEX': 'Mexico', 'CAN': 'Canada'}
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


def eur(v):
    if not v: return ''
    if v >= 1e6: return '€%sm' % ('%.1f' % (v / 1e6)).rstrip('0').rstrip('.')
    return '€%dk' % round(v / 1e3)


def parts(p):
    """Each part of the score with the fact behind it, in plain words."""
    v2 = p.get('v2')
    def line(label, why, pts, mx):
        return '<span class="pl">%s</span><span class="py">%s</span><span class="pp">%.1f / %d</span>' % (label, why, pts, mx)
    plural = lambda n, w: '%d %s%s' % (n, w, '' if n == 1 else 's')
    if p['year_mins'] or p.get('older_mins'):
        q = '%.2f average rating, weighted to recent matches. %s, %s.' % (p['rating'], E(p['club']), E(p['league']))
        if p.get('earned_at') and p.get('away', 0) >= .5:
            q = '%.2f average rating, weighted to recent matches. Mostly earned at %s, so it is valued at that level.' % (p['rating'], E(p['earned_at']))
        elif p.get('away', 0) >= .25: q += ' Part of it was earned at a previous club and is valued at that level.'
        if p.get('club_rank'): q += ' Club ranked %s in the world.' % ordinal(p['club_rank'])
    else:
        q = 'No club matches in the last two years.'
    role = '%d%% of his club\'s league minutes this season.' % round(p['share'] * 100) if p['league_mins'] else 'No league minutes this season.'
    if p['form_avg'] and p['rating']:
        gap = p['form_avg'] - p['rating']
        form = '%.2f in his last six, %s his average.' % (p['form_avg'], 'above' if gap > .1 else 'below' if gap < -.1 else 'level with')
    else:
        form = 'No recent matches.'
    if p['nat_mins']:
        nt = ('%.2f at the World Cup. ' % p['wc_rating'] if p['wc_min'] and p['wc_rating'] else '') + '{:,} minutes for {} in 2026.'.format(p['nat_mins'], THE[p['nat']])
    else:
        nt = 'No minutes for %s in 2026.' % THE[p['nat']]
    if p.get('nat_vol', 1) < .5 and p['natperf'] >= 1: nt += ' Too little to judge, so most of this is projected from his club level.'
    stand = ('In the World Cup squad. ' if p['wc_squad'] else 'Not in the World Cup squad. ') + ('%s since.' % plural(p['squads_fall'], 'squad') if p['squads_fall'] else 'No call-ups since.')
    out = ['<div class="why">', '<div class="cols"><span>Part</span><span>Based on</span><span>Points</span></div>',
           '<div class="hd"><span>Club</span><span>%.1f of 60</span></div>' % p['clubpts'],
           line('Performance', q, p['quality'], 40), line('Playing time', role, p['role'], 15), line('Recent form', form, p['form'], 5),
           '<div class="hd"><span>Country</span><span>%.1f of 40</span></div>' % p['countrypts'],
           line('Performance', nt, p['natperf'], 30), line('Call-ups', stand, p['standing'], 6 if v2 else 8)]
    if v2:
        a, c = p['pm']
        aw = ('%s: %s for his club, %s for his country.' % (plural(a + c, 'player of the match award'), a, c)) if a + c else 'No player of the match awards in the last year.'
        out.append(line('Awards', aw, p['awards'], 2))
    if p['cap']: out.append(line('Captain', 'National team captain.', p['cap'], 2))
    return ''.join(out) + '</div>'


def compare(p, P):
    """His position across all three countries: the top eight, plus him if he is outside it."""
    # Ranked on the region score: country points weighed by national team strength, so the three countries compare fairly.
    grp = sorted([q for q in P if q['grp'] == p['grp']], key=lambda q: -q.get('reg', q['score']))
    show = grp[:8] if p in grp[:8] else grp[:7] + [p]
    hv = any(q.get('value') for q in P)   # the value column appears once market values have been pulled
    head = '<div class="ct hd2"><span>#</span><span></span><span>Player</span><span class="c1">Club</span><span class="c2">Rating</span><span class="c2">Value</span><span class="c2">Club</span><span class="c2">Country</span><span>Region</span></div>'
    body = ''.join('<a class="ct%s" href="/players/%s/"><span class="rk">%d</span><span class="ps">%s</span><span class="nm">%s</span><span class="c1 mt">%s</span><span class="c2">%s</span><span class="c2 vl">%s</span><span class="c2">%.0f</span><span class="c2">%.0f</span><span class="sc">%d</span></a>'
                   % (' me' if q is p else '', q['slug'], grp.index(q) + 1, q['nat'], E(q['name']), E(q['club']), '%.2f' % q['rating'] if q['rating'] else '', eur(q.get('value')), q['clubpts'], q.get('reg', q['score']) - q['clubpts'], round(q.get('reg', q['score']))) for q in show)
    if not hv:
        import re
        head = head.replace('<span class="c2">Value</span>', ''); body = body.replace('<span class="c2 vl">', '<span class="c2 vl" hidden>').replace('class="ct', 'class="ct nv'); head = head.replace('class="ct', 'class="ct nv')
    return head + body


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
    value_line = ''
    if p.get('value'):
        byval = sorted([q for q in nat if q.get('value')], key=lambda q: -q['value'])
        value_line = '\n<li>Market value %s, %s in the %s pool</li>' % (eur(p['value']), ordinal(byval.index(p) + 1), p['nat'])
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
<li>%s of %d across USA, Mexico and Canada</li>%s%s
</ul>
</div>
<section><h2>Where the score comes from</h2>%s</section>
<section><h2>%s across USA, Mexico and Canada</h2>%s</section>
<div class="two">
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
       ordinal(reg_rank), len(P), moved, value_line, parts(p), GROUP[p['grp']].capitalize(), compare(p, P), last_html,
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

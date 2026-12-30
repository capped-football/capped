#!/usr/bin/env python3
"""Turn the browser pull file into fotmob.json and last5.json, and refresh each player's club.

Usage: python3 pipeline/ingest.py capped_pull.txt
The file is what cappedSave() in pull_fotmob.js downloads: {"pulled": date, "senior": {id: row}, ...}.
teams.json maps FotMob team names to the club name and league code used on the site.
"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
path = lambda f: os.path.join(HERE, f)
players = json.load(open(path('players.json'), encoding='utf-8'))
teams = json.load(open(path('teams.json'), encoding='utf-8'))
clubs = json.load(open(path('clubs.json'), encoding='utf-8'))
pull = json.load(open(sys.argv[1], encoding='utf-8'))
KEEP = ('S', 'L', 'Y', 'form', 'WC', 'NF', 'FF', 'NP', 'cap', 'pm', 'hist', 'sapps', 'by', 'ht')
rows, last, notes = {}, {}, []
for p in players:
    r = pull['senior'].get(str(p['id']))
    if not r: notes.append('no row for ' + p['name']); continue
    rows[str(p['id'])] = {k: r[k] for k in KEEP if k in r}
    rows[str(p['id'])]['team'] = r.get('team', '')
    last[str(p['id'])] = r.get('last', [])
    if r.get('pos'): p['fmpos'] = r['pos']
    if r.get('born'): p['born'] = r['born']
    team = r.get('team', '')
    if team not in teams: notes.append('unknown team for %s: %s (add it to teams.json and clubs.json)' % (p['name'], team)); continue
    t = teams[team]
    if t['club'] != p['club']:
        notes.append('%s moved: %s -> %s' % (p['name'], p['club'], t['club'])); p['club'], p['league'] = t['club'], t['league']
    if t['club'] not in clubs['clubs']: notes.append('no Opta rating for %s' % t['club'])
dump = lambda o, f, **k: json.dump(o, open(path(f), 'w', encoding='utf-8'), ensure_ascii=False, **k)
dump(dict(pulled=pull['pulled'], rows=rows), 'fotmob.json', indent=0)
dump(dict(pulled=pull['pulled'], last=last), 'last5.json')
dump(players, 'players.json', indent=1)
print(len(rows), 'rows written for', pull['pulled']); print('\n'.join(notes) or 'no notes')

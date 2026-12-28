#!/usr/bin/env python3
"""Turn the browser dump into fotmob.json and refresh each player's club.

Usage: python3 pipeline/ingest.py pull.csv 2026-12-27
pull.csv is the text returned by cappedCsv() in the browser, one line per player.
teams.json maps FotMob team names to the club name and league code used on the site.
"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
path = lambda f: os.path.join(HERE, f)
players = json.load(open(path('players.json'), encoding='utf-8'))
teams = json.load(open(path('teams.json'), encoding='utf-8'))
clubs = json.load(open(path('clubs.json'), encoding='utf-8'))
by_id = {p['id']: p for p in players}
num = lambda x: int(float(x)) if float(x) == int(float(x)) else float(x)
rows, notes = {}, []
for line in open(sys.argv[1], encoding='utf-8').read().strip().split('\n'):
    f = line.split('|'); nums, pos, born, team, lg, latest = f[:6]; extra = f[6:]
    v = [num(x) if x else 0 for x in nums.split(',')]
    pid = int(v[0])
    if pid not in by_id: notes.append('not in players.json: %s (%s)' % (pid, team)); continue
    rows[str(pid)] = dict(S=[v[1], v[2]], L=v[3], Y=[v[4], v[5]], form=v[6], WC=v[7:11], NF=v[11:15], FF=v[15:19], NP=[v[19], v[20]])
    if len(extra) >= 3: rows[str(pid)].update(cap=int(extra[0] or 0), pm=[int(extra[1] or 0), int(extra[2] or 0)])
    p = by_id[pid]
    if pos: p['fmpos'] = pos
    if born: p['born'] = int(born)
    if team not in teams: notes.append('unknown team for %s: %s (add it to teams.json and clubs.json)' % (p['name'], team)); continue
    t = teams[team]
    if t['club'] != p['club']:
        notes.append('%s moved: %s -> %s' % (p['name'], p['club'], t['club'])); p['club'], p['league'] = t['club'], t['league']
    if t['club'] not in clubs['clubs']: notes.append('no Opta rating for %s' % t['club'])
missing = [p['name'] for p in players if str(p['id']) not in rows]
if missing: notes.append('no row for: ' + ', '.join(missing))
json.dump(dict(pulled=sys.argv[2], rows=rows), open(path('fotmob.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
json.dump(players, open(path('players.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(len(rows), 'rows written'); print('\n'.join(notes) or 'no notes')

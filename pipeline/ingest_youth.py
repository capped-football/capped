#!/usr/bin/env python3
"""Build youth.json (the U20 pool) from the pull file. Usage: python3 pipeline/ingest_youth.py capped_pull.txt"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
d = json.load(open(sys.argv[1], encoding='utf-8'))
senior = {p['id']: p for p in json.load(open(os.path.join(HERE, 'players.json'), encoding='utf-8'))}
GRP = {'keepers': 'GK', 'defenders': 'DEF', 'midfielders': 'MID', 'attackers': 'ATT'}
out = []
for e in d['ylist']:
    pid = str(e['id']); r = d['ypull'].get(pid); sq = d['youth'].get(pid, {}); sp = senior.get(int(pid))
    if not r: continue
    out.append(dict(id=int(pid), nat=(sp or e)['nat'], name=sp['name'] if sp else sq.get('name') or e['name'], born=int((r['dob'] or sq.get('dob') or '0')[:4]),
                    pos=r['pos'] or GRP.get(sq.get('grp'), ''), team=r['team'] or sq.get('club', ''), C=r['C'], lg=r['lg'], YN=r['YN'][:2], SN=r['SN'],
                    squads=sq.get('lv', []), senior_pool=bool(sp)))
json.dump(dict(pulled=d['pulled'], players=out), open(os.path.join(HERE, 'youth.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
print(len(out), 'U20 players written')

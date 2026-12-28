#!/usr/bin/env python3
"""Store market values from the text returned by tmOut() in pull_tm.js. Usage: python3 pipeline/tm_update.py tm.txt 2026-12-28
Lines are name|value in euros|transfermarkt id|club found|age found|confidence. Rows under confidence 3 are kept but not shown."""
import json, os, sys
p = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'values.json')
d = json.load(open(p, encoding='utf-8')) if os.path.exists(p) else {'players': {}}
low = []
for line in open(sys.argv[1], encoding='utf-8').read().strip().split('\n'):
    name, v, tid, club, age, c = line.split('|')
    old = d['players'].get(name, {})
    if old.get('fixed'): continue                      # a match corrected by hand stays
    d['players'][name] = dict(v=int(v), id=int(tid), club=club, c=int(c))
    if int(c) < 3 or not int(v): low.append('%s (%s, age %s, confidence %s, value %s)' % (name, club or 'no match', age, c, v))
d['updated'] = sys.argv[2]
json.dump(d, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('values.json updated, %d players' % len(d['players']))
if low: print('check by hand:\n  ' + '\n  '.join(low))

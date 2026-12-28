#!/usr/bin/env python3
"""Update clubs.json from the text returned by cappedOpta(). Usage: python3 pipeline/opta_update.py opta.txt 2026-12-27"""
import json, os, sys
p = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'clubs.json')
c = json.load(open(p, encoding='utf-8'))
for line in open(sys.argv[1], encoding='utf-8').read().strip().split('\n'):
    bits = line.split('|'); club, r = bits[0], bits[1]
    if len(bits) > 2 and r != 'NOT FOUND': c['clubs'][club]['rank'] = int(bits[2])
    if r == 'NOT FOUND': print('not found, kept old rating:', club); continue
    old = c['clubs'][club]['opta']; c['clubs'][club]['opta'] = float(r)
    if abs(float(r) - old) >= 2: print('big change: %s %.1f -> %s' % (club, old, r))
c['updated'] = sys.argv[2]
json.dump(c, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1); print('clubs.json updated')

import json, re
H = json.load(open('/home/claude/build/calque_hits.json'))
V = {}
for line in open('/home/claude/build/verdicts.txt'):
    line = line.strip()
    if not line or line.startswith('#'): continue
    k, rest = line.split(':', 1)
    d = {}; default = 'O'; flags = {}
    for part in rest.split():
        lab, idx = part.split(':') if ':' in part else part.split('=')
        if lab == '*': default = idx; continue
        for i in idx.split(','):
            if lab == 'A': flags[int(i)] = True
            else: d[int(i)] = lab
    V[k] = (default, d, flags)
out = {}
for k, hits in H.items():
    if k not in V: print('MISSING', k, len(hits)); continue
    default, d, flags = V[k]
    labs = [d.get(i, default) for i in range(len(hits))]
    out[k] = {'labels': ''.join(labs), 'anach': sorted(i for i in flags), 'ids': [h['id'] for h in hits]}
    c = {l: labs.count(l) for l in 'MOXE'}
    print(f"{k:13} n={len(hits):4}  M={c['M']:4} O={c['O']:4} X={c['X']:3} E={c['E']:3}  A={len(flags)}")
json.dump(out, open('/home/claude/build/aranj_verdicts.json', 'w'), ensure_ascii=False)

import json, re, sys
from collections import Counter, defaultdict
sys.argv=[sys.argv[0]]
H = json.load(open('calque_hits.json'))
src_t = open('aranj_stats.py').read()
# pull T from the stats script without running it
ns = {"re": re, "Counter": Counter, "defaultdict": defaultdict}
pre = src_t[:src_t.index('AR_STOP')]
pre = pre[pre.index("PRE = r"):]
pre = re.sub(r"dirs = .*\n", "", pre)
exec(pre, ns)
T = {t[0]: t for t in ns['T']}
AR_DIAC = re.compile(r'[\u064B-\u0652\u0640]')
def norm(s):
    s = AR_DIAC.sub('', s); s = re.sub('[إأآاٱ]', 'ا', s); s = re.sub(r'[^\u0621-\u064A ]', '', s); s = s.replace('ى','ي').replace('ة','ه').replace('ؤ','و').replace('ئ','ي')
    return s
SHORT = {'Ibn Battuta':'بطوطة'}
out = []
for key, hits in H.items():
    _, en_rx, ar_rx, calque, alts, page = T[key]
    erx = re.compile(en_rx, re.I)
    for i, h in enumerate(hits):
        toks = h['ar'].split(); nt = [norm(t) for t in toks]
        if ar_rx.pattern.startswith('^'):
            idx = [j for j, t in enumerate(nt) if ar_rx.match(t)]
        else:
            joined = ' '.join(nt); m = ar_rx.search(joined)
            idx = [joined[:m.start()].count(' ')] if m else []
        j = idx[0] if idx else 0
        miss = not idx
        a = re.sub(r'[\u064B-\u0652]', '', ' '.join(toks[max(0, j-5): j] + ['⟦' + (toks[j] if toks else '') + '⟧'] + toks[j+1: j+6]))
        en = h['en']; m = erx.search(en)
        e = en[max(0, (m.start() if m else 0) - 45): (m.end() if m else 0) + 40].replace('\n', ' ').replace('\r', ' ')
        out.append(('?' if miss else '') + f"{key}#{i} [{h['src'].split(' - ')[0][:10]}] {a} ‖ {e}")
open('kwic.txt', 'w').write('\n'.join(out))

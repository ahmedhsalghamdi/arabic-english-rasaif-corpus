"""Build aranj-mix.json: practice sentences composed from corpus pairs, with the pairs they came from."""
import json, re, sqlite3, sys
DB = '.wrangler/state/v3/d1/miniflare-D1DatabaseObject/0c21a280f8948177574d558e3463b0c7de8f190e274a19310e880b2dc64134e1.sqlite'
OUT = sys.argv[1]
c = sqlite3.connect(DB)
src = open('aranj_stats.py').read()
pre = src[:src.index('\n]\n', src.index('T = [')) + 3]
pre = pre.split("DB, OUT = sys.argv[1], sys.argv[2]")[0] + pre[pre.index('PRE = r'):]
ns = {}; exec(pre, ns)
EN = [e for _, e, *_ in ns['T']] + [r'\ba (?:large|great) number of\b', r'\bin order to\b', r'\btook place\b', r'\bpa(?:y|id) (?:no )?attention\b',
      r'\btake care\b', r'\bsuffer(?:s|ed|ing)? from\b', r'\bat the same time\b', r'\bthe fact that\b', r'\beach other\b', r'\b(?:despite|in spite of)\b',
      r'\b(?:regarding|with regard to|as for|concerning)\b', r'\bplans?\b|\bplanned\b', r'\b(?:consequently|as a result|therefore)\b', r'\bin fact\b|\bactually\b']
ENRX = re.compile('|'.join(f'(?:{e})' for e in EN), re.I)
AR = ['عصبيه', 'حلم', 'مروءه', 'ادب', 'ظرف', 'حياء', 'نجده', 'فتوه', 'زهد', 'ورع', 'حزم', 'كيس', 'عجز', 'سفه', 'جاه', 'خلق', 'اخلاق', 'همه', 'انفه', 'ذمه',
      'جوار', 'كريم', 'كرم', 'حيله', 'راي', 'تدبير', 'سياسه', 'دوله', 'ترف', 'ترفه', 'سرور', 'غم', 'غمه', 'هيهات', 'يكاد', 'تكاد', 'كادت', 'كاد', 'سكني', 'الا', 'انما', 'فاذا', 'اذا']
ARRX = re.compile(r'(?:^|(?<=\s))[وفبلك]?(?:ال)?(?:' + '|'.join(sorted(AR, key=len, reverse=True)) + r')(?:ه|ها|هم|ي|ك|نا)?(?=\s|$|[،؛.:!؟])')
DIA = re.compile(r'[\u064B-\u0652\u0670\u0640]')
NORM = str.maketrans({'أ': 'ا', 'إ': 'ا', 'آ': 'ا', 'ٱ': 'ا', 'ة': 'ه', 'ى': 'ي'})
def mark(t, rx, arabic):
    t = re.sub(r'\s+', ' ', t.replace('¶', '')).strip()
    keep = [i for i, ch in enumerate(t) if not (arabic and DIA.match(ch))]
    bare = ''.join(t[i] for i in keep)
    if arabic: bare = bare.translate(NORM)
    spans = []
    for m in rx.finditer(bare):
        if m.end() > m.start(): spans.append((keep[m.start()], keep[m.end() - 1] + 1))
    for a, b in reversed(spans):
        while b < len(t) and DIA.match(t[b]): b += 1
        t = t[:a] + '⟦' + t[a:b] + '⟧' + t[b:]
    return t
drills, srcs, bad = [], {}, []
for blk in open('drills/mix.txt').read().split('\n@')[0:]:
    blk = blk.strip().lstrip('@')
    if not blk: continue
    lang, *lines = blk.split('\n')
    f = {l[:1]: l[3:].strip() for l in lines if l[1:3] == ': '}
    ids = [int(x) for x in f['S'].split()]
    for i in ids:
        r = c.execute('select source, en, ar from pairs where id=?', (i,)).fetchone()
        if not r or r[0].startswith('Kitab al-Hiyal'): bad.append(i); continue
        en = mark(r[1], ENRX, False) if lang == 'en' else re.sub(r'\s+', ' ', r[1]).strip()
        ar = mark(r[2], ARRX, True) if lang == 'ar' else re.sub(r'\s+', ' ', r[2].replace('¶', '')).strip()
        srcs[i] = [r[0], en, ar]
    drills.append({'l': lang.strip(), 'q': f['Q'], 'm': f['M'], 's': ids})
if bad: sys.exit(f'bad ids: {bad}')
json.dump({'d': drills, 'src': srcs}, open(OUT, 'w'), ensure_ascii=False, separators=(',', ':'))
from collections import Counter
print(len(drills), Counter(d['l'] for d in drills), len(srcs), 'sources;', Counter(len(d['s']) for d in drills))

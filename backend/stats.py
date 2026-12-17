"""Rasaif — corpus statistics for translation studies and comparative linguistics.
Reads the analysed corpus (aligned token columns) and writes stats.json for the statistics page."""
import json, math, re, sqlite3, subprocess, sys
from collections import Counter, defaultdict

DB = sys.argv[1]; OUT = sys.argv[2]
c = sqlite3.connect(DB)
data = json.loads(subprocess.run(['node', '/home/claude/build/dump_meta.js'], capture_output=True, text=True, check=True).stdout)
META, INFO = data['meta'], data['info']
books = {s: (n, d) for s, n, d in c.execute('select source, n, dir from books')}

AR_STOP = set('''و ف ب ل ك من في علي الي عن ان ما لا لم لن قد هذا ذلك هو هي هم هما كان قال ثم او ام بل حتي اذا اذ الذي التي الذين كل
بعض عند مع بين غير يا اي انما لكن كي مما ممن منه فيه عليه اليه عنه به له لها لهم هن انا نحن انت انتم كم كيف متي اين ليس
عسي سوف لو لولا الا اما اذن ذا ذو هذه تلك هولاء اولئك هنا هناك لما مثل نحو قبل بعد فوق تحت دون حين اذ ايضا جدا كما كذلك
عض ه x _ ال يكون صار اصبح ظل امس قام جعل اخذ اتي'''.split())
EN_STOP = set('''the a an and or but of to in on at by for with from as is was were be been being are am it its this that these those
he she they we you i him her them us me my his their our your which who whom whose what when where why how not no nor so then than
there here all any some such into upon over under about after before up down out off again further once only own same too very can
will just should would could may might must shall do does did done have has had having also one two said say says if while until
because both each few more most other s t don now thee thou thy ye o let unto hath doth shalt'''.split())

WIN = 1000
def sttr(tokens):
    """standardised type/token ratio: the mean TTR over consecutive 1,000-token windows."""
    if len(tokens) < WIN: return None
    vals = [len(set(tokens[i:i + WIN])) / WIN for i in range(0, len(tokens) - WIN + 1, WIN)]
    return round(sum(vals) / len(vals), 4)

def pearson(xs, ys):
    n = len(xs)
    if n < 3: return None
    mx, my = sum(xs) / n, sum(ys) / n
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys)); sx = math.sqrt(sum((x - mx) ** 2 for x in xs)); sy = math.sqrt(sum((y - my) ** 2 for y in ys))
    return round(sxy / (sx * sy), 3) if sx and sy else None

def median(v):
    v = sorted(v); n = len(v)
    return (v[n // 2] if n % 2 else (v[n // 2 - 1] + v[n // 2]) / 2) if n else None

tok = lambda s: [t for t in (s or '').split() if t != '_']
PROC = re.compile(r'^[وف]')

per_book = {}
lex_freq, en_freq = Counter(), Counter()
lex_surface, en_surface = defaultdict(Counter), defaultdict(Counter)
cap = Counter()   # stem → occurrences written with a capital letter, not at the start of the pair
pair_lex, pair_en = [], []                     # for the lexicon: per pair, content lemmas and content stems
xpair_lex, xpair_en = [], []                   # the same, for the books translated into Arabic
hist_xx = Counter()
ratios_all = []
hist = Counter()
by_ar_text = defaultdict(dict)                 # normalised Arabic → {source: english}

for src, (n, d) in sorted(books.items()):
    ar_t = ar_l = en_t = 0
    ar_forms, ar_lexs, en_forms = [], [], []
    lens = []; wa = fa = 0; and_ = 0
    for ar, ar_norm, ar_lex, en, en_norm, en_stem in c.execute(
            'select ar, ar_norm, ar_lex, en, en_norm, en_stem from pairs where source=? order by seq', (src,)):
        an, al, en_n, es = (ar_norm or '').split(), (ar_lex or '').split(), (en_norm or '').split(), (en_stem or '').split()
        surf = (ar or '').split()
        a_ok = [i for i, t in enumerate(an) if t != '_']
        e_ok = [i for i, t in enumerate(en_n) if t != '_']
        la, le = len(a_ok), len(e_ok)
        if la == 0 or le == 0: continue
        ar_t += la; en_t += le
        ar_forms += [an[i] for i in a_ok]; en_forms += [en_n[i] for i in e_ok]
        lx = [al[i] for i in a_ok if i < len(al)]; ar_lexs += lx
        # coordination: a proclitic wa/fa is a token that begins with و/ف while its lemma does not
        for i in a_ok:
            if i < len(al) and PROC.match(an[i]) and len(an[i]) > 2 and not al[i].startswith(an[i][0]):
                if an[i][0] == 'و': wa += 1
                else: fa += 1
        and_ += sum(1 for i in e_ok if en_n[i] == 'and')
        src_len, tgt_len = (la, le) if d == 'ar' else (le, la)
        lens.append((src_len, tgt_len))
        r = math.log2(tgt_len / src_len); ratios_all.append(r)
        (hist if d == 'ar' else hist_xx)[max(-3.0, min(3.0, round(r * 4) / 4))] += 1
        # lexicon material (Arabic-source books only, so the direction is constant)
        if d == 'ar':
            cl = set(l for l in lx if len(l) >= 3 and l not in AR_STOP and 'x' not in l)
            ce = set(es[i] for i in e_ok if i < len(es) and en_n[i] not in EN_STOP and len(en_n[i]) > 2 and en_n[i].isalpha())
            pair_lex.append(cl); pair_en.append(ce)
            for i in a_ok:
                if i < len(al) and i < len(surf):
                    l = al[i]; lex_freq[l] += 1
                    s = re.sub(r'[^ء-يٱ]', '', surf[i])   # bare letters of the written form
                    if s: lex_surface[l][s] += 1
            eo = (en or '').split()
            for i in e_ok:
                if i < len(es):
                    en_freq[es[i]] += 1; en_surface[es[i]][en_n[i]] += 1
                    if i > 0 and i < len(eo) and any(ch.isupper() for ch in eo[i]): cap[es[i]] += 1
            if 3 <= la <= 40: by_ar_text[' '.join(an[i] for i in a_ok)][src] = en
        else:
            xpair_lex.append(set(l for l in lx if len(l) >= 3 and l not in AR_STOP and 'x' not in l))
            xpair_en.append(set(es[i] for i in e_ok if i < len(es) and en_n[i] not in EN_STOP and len(en_n[i]) > 2 and en_n[i].isalpha()))
            for i in a_ok:
                if i < len(al) and i < len(surf):
                    s_ = re.sub(r'[^ء-يٱ]', '', surf[i])
                    if s_: lex_surface[al[i]][s_] += 1
            for i in e_ok:
                if i < len(es): en_surface[es[i]][en_n[i]] += 1
    m = META.get(src, {}); i = INFO.get(src, {})
    xs, ys = [a for a, _ in lens], [b for _, b in lens]
    src_t, tgt_t = (ar_t, en_t) if d == 'ar' else (en_t, ar_t)
    per_book[src] = dict(
        dir=d, title_ar=m.get('title_ar'), title_en=m.get('title_en'), author_ar=m.get('author_ar'), author_en=m.get('author_en'),
        death=m.get('death_ah'), death_label_ar=m.get('death_label_ar'), death_label_en=m.get('death_label_en'), year_ce=m.get('year_ce'), tr_ar=i.get('tr_ar'), tr_en=i.get('tr_en'), tr_year=i.get('year'), title_tr=i.get('title_tr'),
        pairs=len(lens), ar_tokens=ar_t, en_tokens=en_t,
        ratio=round(tgt_t / src_t, 3) if src_t else None,
        ratio_median=round(2 ** median([math.log2(b / a) for a, b in lens]), 3),
        src_mean=round(src_t / len(lens), 1), tgt_mean=round(tgt_t / len(lens), 1),
        r=pearson(xs, ys),
        sttr_ar_form=sttr(ar_forms), sttr_ar_lemma=sttr(ar_lexs), sttr_en=sttr(en_forms),
        wa_k=round(1000 * wa / ar_t, 1), fa_k=round(1000 * fa / ar_t, 1), and_k=round(1000 * and_ / en_t, 1),
        and_per_coord=round(and_ / (wa + fa), 3) if wa + fa else None,
    )
    print(f'{src[:40]:40} pairs {len(lens):6} ratio {per_book[src]["ratio"]} r {per_book[src]["r"]}', file=sys.stderr)

# ── the lexicon of correspondences: Dice association between Arabic lemmas and English stems over aligned pairs
N = len(pair_lex)
df_l, df_e = Counter(), Counter()
for s in pair_lex: df_l.update(s)
for s in pair_en: df_e.update(s)
heads = [l for l, f in df_l.most_common(600) if l not in AR_STOP][:300]
H = set(heads); co = defaultdict(Counter)
for ls, es in zip(pair_lex, pair_en):
    for l in ls & H: co[l].update(es)
def show_ar(l):
    s = lex_surface[l]
    # prefer the written form that equals the lemma once normalised; otherwise the commonest form
    norm = lambda w: w.translate(str.maketrans({'أ':'ا','إ':'ا','آ':'ا','ى':'ي','ة':'ه','ؤ':'و','ئ':'ي'}))
    for w, _ in s.most_common(12):
        if norm(w) == l: return w
    return l
def show_en(st): return en_surface[st].most_common(1)[0][0] if en_surface[st] else st
# proper names are not translations: an English stem written with a capital most of the time is a name,
# save the few words of the faith that English always capitalises
KEEP_CAP = {'god', 'allah', 'prophet', 'messeng', 'muslim', 'sultan', 'caliph', 'koran', 'quran', 'islam', 'arab', 'christian', 'jew', 'persian', 'roman', 'turk', 'friday'}
BAD_LEMMA = {'راوند', 'تعالي'}           # lemmas the automatic analysis gets wrong
PARTICLES = {'ibn', 'bin', 'abu', 'abi', 'abd', 'umm', 'banu', 'bint', 'abdallah', 'abdullah'}
name_like = lambda e: e in PARTICLES or (e not in KEEP_CAP and en_freq[e] and cap[e] / en_freq[e] > 0.6) or (e.startswith('al') and len(e) > 4 and e not in en_surface.get(e, {}) and en_surface[e].most_common(1)[0][0].startswith('al'))
lexicon = []; seen_ar = set()
for l in heads:
    if l in BAD_LEMMA: continue
    scored = sorted(((2 * k / (df_l[l] + df_e[e]), e, k) for e, k in co[l].items() if k >= 8 and not name_like(e) and e not in {'pbuh', 'hundr', 'thousand'}), reverse=True)[:4]
    best_any = max(((2 * k / (df_l[l] + df_e[e]), e) for e, k in co[l].items() if k >= 8), default=(0, ''))
    if name_like(best_any[1]): continue        # the Arabic word is itself a name, or part of one
    scored = [s for s in scored if s[0] >= 0.08]
    if not scored or scored[0][0] < 0.2: continue
    disp = 'الله' if l in ('الل', 'الله') else show_ar(l)
    if disp in seen_ar: continue
    seen_ar.add(disp)
    lexicon.append(dict(ar=disp, lemma=l, pairs=df_l[l], eq=[dict(en=show_en(e), dice=round(dsc, 3), n=k) for dsc, e, k in scored]))

# ── the lexicon of the translators into Arabic: for each English word of their sources, the Arabic they set against it
xdf_l, xdf_e = Counter(), Counter()
for x in xpair_lex: xdf_l.update(x)
for x in xpair_en: xdf_e.update(x)
xheads = [e for e, f in xdf_e.most_common(400) if f >= 12][:220]
XH = set(xheads); xco = defaultdict(Counter)
for ls, es_ in zip(xpair_lex, xpair_en):
    for e in es_ & XH: xco[e].update(ls)
lexicon_xx = []
for e in xheads:
    if name_like(e): continue
    sc = sorted(((2 * k / (xdf_e[e] + xdf_l[l]), l, k) for l, k in xco[e].items() if k >= 4 and l not in BAD_LEMMA), reverse=True)[:4]
    sc = [x for x in sc if x[0] >= 0.1]
    if not sc or sc[0][0] < 0.2: continue
    lexicon_xx.append(dict(en=show_en(e), pairs=xdf_e[e], eq=[dict(ar=show_ar(l), dice=round(dsc, 3), n=k) for dsc, l, k in sc]))

# ── two translations of the same text: pairs whose Arabic is identical in both
twins = []
groups = defaultdict(list)
for s, b in per_book.items():
    if b['dir'] == 'ar': groups[b['title_ar']].append(s)
for title, srcs in groups.items():
    if len(srcs) != 2: continue
    a, b = srcs
    shared = [(t, v[a], v[b]) for t, v in by_ar_text.items() if a in v and b in v]
    la = [len(x[1].split()) for x in shared]; lb = [len(x[2].split()) for x in shared]
    samples = sorted([x for x in shared if 6 <= len(x[0].split()) <= 14], key=lambda x: -abs(len(x[1].split()) - len(x[2].split())))[:3]
    twins.append(dict(title_ar=title, title_en=per_book[a]['title_en'], a=a, b=b, shared=len(shared),
                      a_words=sum(la), b_words=sum(lb),
                      samples=[dict(ar=x[0], a=x[1], b=x[2]) for x in samples]))

# ── whole corpus and by century
def agg(srcs):
    P = [per_book[s] for s in srcs]
    a = sum(p['ar_tokens'] for p in P); e = sum(p['en_tokens'] for p in P)
    return dict(books=len(P), pairs=sum(p['pairs'] for p in P), ar_tokens=a, en_tokens=e)
overall = agg(per_book); overall['ar_types'] = None
overall_ar = agg([s for s, p in per_book.items() if p['dir'] == 'ar']); overall_xx = agg([s for s, p in per_book.items() if p['dir'] == 'xx'])
cent = defaultdict(list)
for s, p in per_book.items():
    if p['dir'] == 'ar' and p['death'] and p['death'] < 1500: cent[math.ceil(p['death'] / 100)].append(s)
by_century = {k: dict(agg(v), ratio=round(sum(per_book[s]['en_tokens'] for s in v) / sum(per_book[s]['ar_tokens'] for s in v), 3)) for k, v in sorted(cent.items())}

top_ar = [dict(ar='الله' if l == 'الل' else show_ar(l), n=f) for l, f in lex_freq.most_common(600) if l not in AR_STOP and l not in BAD_LEMMA and len(l) >= 3 and 'x' not in l][:60]
top_en = [dict(en=show_en(s), n=f) for s, f in en_freq.most_common(800) if show_en(s) not in EN_STOP and len(show_en(s)) > 2 and not name_like(s)][:60]

json.dump(dict(overall=overall, overall_ar=overall_ar, overall_xx=overall_xx, books=per_book, by_century=by_century, hist=sorted([[k, v] for k, v in hist.items()]), hist_xx=sorted([[k, v] for k, v in hist_xx.items()]), lexicon_xx=lexicon_xx,
               lexicon=lexicon, twins=twins, top_ar=top_ar, top_en=top_en), open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print('lexicon', len(lexicon), 'lexicon_xx', len(lexicon_xx), 'twins', [(t['title_ar'], t['shared']) for t in twins], file=sys.stderr)

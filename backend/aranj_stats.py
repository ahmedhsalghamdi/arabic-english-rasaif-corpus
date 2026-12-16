"""Rasaif — what the corpus says about the calques catalogued in al-ʿAranjiyya.
For each English word that modern Arabic tends to calque, count the rows of the Arabic-source books where the
translator used it, how often the Arabic original holds the modern calque, and what the Arabic says instead
(lemmas over-represented in those rows, by log-likelihood)."""
import json, math, re, sqlite3, sys
sys.path.insert(0, '/home/claude/build'); from aranj_pick import PICK
from collections import Counter, defaultdict

DB, OUT = sys.argv[1], sys.argv[2]
c = sqlite3.connect(DB)
dirs = {s: d for s, d in c.execute('select source, dir from books')}

PRE = r'(?:[وف]?(?:[بلك]|ال|لل|بال|كال|وال)?)'
SUF = r'(?:ا|ه|ها|هم|هما|هن|كم|كما|نا|ي|ك|ات|اتي|اته|اتها|اتهم|اتنا|اتك|اتكم|ان|ين|ون|يه|يا|يها)?'
def P(*stems):   # a token regex: optional proclitics + one of the stems + optional suffix
    return re.compile(r'^' + PRE + '(?:' + '|'.join(stems) + ')' + SUF + r'$')
def V(*forms):   # exact tokens (verbs), with optional و/ف
    return re.compile(r'^[وف]?(?:' + '|'.join(forms) + r')$')

# key, English regex (over en_norm), Arabic calque (token regex over ar_norm, or a phrase regex over the whole ar_norm),
# the modern calque as written, the eloquent alternatives the book gives, the book's page
T = [
 ('role',        r'\broles?\b',                         P('دور'), 'دَوْر، لعِب دورًا', 'أثرٌ، شأنٌ، بلاءٌ، غَناءٌ، قام مقامه', 140),
 ('idea',        r'\bideas?\b',                         P('فكره','فكرت','افكار'), 'فِكرة', 'رأيٌ، معنًى، قولٌ، ظنٌّ، خطَر له', 165),
 ('impression',  r'\bimpressions?\b',                   P('انطباع'), 'انطباع', 'سبق إلى وهمي، بادئ الرأي، أول وهلة', 97),
 ('information', r'\binformation\b',                    P('معلومات','معلومه'), 'معلومات', 'الخبر، الأخبار', 106),
 ('efforts',     r'\befforts\b',                        P('جهود'), 'جُهود', 'سعيٌ، عملٌ، بلاءٌ، مساعٍ', 106),
 ('according',   r'\baccording to\b',                   P('وفق','وفقا','طبقا'), 'وَفقًا لـ', 'ذكر فلان، قال، حكى، روى، زعم، عن', 113),
 ('through',     r'\bthrough\b',                        re.compile(r'من خلال|عبر'), 'من خلال، عبر', 'الباء', 55),
 ('against',     r'\bagainst\b',                        P('ضد'), 'ضِدّ', 'على، من', 55),
 ('towards',     r'\btowards?\b',                       P('تجاه','اتجاه'), 'تُجاه', 'إلى، لـ، على', 158),
 ('only',        r'\bonly\b',                           P('فقط'), 'فقط', 'إنما، ما … إلا', 62),
 ('simply',      r'\bsimply\b',                         P('ببساطه','بساطه'), 'ببساطة', 'إنما، إلا', 96),
 ('leader',      r'\bleaders?\b',                       P('قايد','قاده','قواد'), 'قائد، قادة', 'إمامٌ، كبيرٌ، سيّدٌ، رأسٌ، أمير', 124),
 ('called',      r'\b(?:called|named)\b',               re.compile(r'\b(?:يدعي|تدعي|المدعو|المدعوه)\b'), 'يُدعى', 'يقال له', 122),
 ('seem',        r'\b(?:seems?|seemed|appears?|appeared)\b', V('يبدو','تبدو','يبدوا'), 'يبدو', 'كأنّ، أحسب، أرى، استفعل', 163),
 ('personal',    r'\bpersonal(?:ly)?\b',                P('شخصي','شخصيا','شخصيه'), 'شخصيّ، شخصيًّا', '—', 221),
 ('lifestyle',   r'\b(?:lifestyle|way of life|ways of life)\b', re.compile(r'(?:نمط|اسلوب|طريقه) (?:ال)?حيا'), 'أسلوب حياة، نمط حياة', 'العيش، العيشة، المعيشة', 119),
 ('attractive',  r'\battractive\b',                     P('جذاب','جذابه'), 'جذّاب', '—', 221),
 ('victim',      r'\bvictims?\b',                       P('ضحيه','ضحايا'), 'ضحيّة', '—', 221),
 ('conviction',  r'\b(?:conviction|convictions|convinced|convince)\b', P('قناعه','مقتنع','اقتنع'), 'قناعة، اقتنع', 'أيقن، رأى، شدّته على دينه', 220),
 ('source',      r'\bsources?\b',                       P('مصدر','مصادر'), 'مَصدر', 'أصلٌ، منشأ، مورد، ينبوع', 151),
 ('level',       r'\blevels?\b',                        P('مستوي','مستويات'), 'مُستوى', 'حالٌ، منزلةٌ، طبقة', 87),
 ('activity',    r'\bactivit(?:y|ies)\b',               P('نشاط','انشطه'), 'نشاط', 'عملٌ، شأنٌ، أمرٌ، اشتغال', 97),
 ('positive',    r'\b(?:positive|negative)(?:ly)?\b',   P('ايجابي','سلبي','ايجابيه','سلبيه','ايجابيات','سلبيات'), 'إيجابيّ، سلبيّ', 'محاسن ومساوئ، محمود ومذموم', 70),
 ('favourite',   r'\bfavou?rites?\b',                   P('مفضل','مفضله'), 'المُفضَّل', 'أحبّ … إليه', 104),
 ('ignore',      r'\bignor(?:e|ed|es|ing)\b',           P('تجاهل','يتجاهل','تتجاهل'), 'تجاهَل', 'ترك، أعرض، دَعْ', 123),
 ('support',     r'\bsupport(?:s|ed|ing)?\b',           P('دعم','يدعم','تدعم','مدعوم'), 'دَعْم، يدعم', 'نصرٌ، ظهيرٌ، بيّنةٌ، شاهدٌ، أعان', 177),
 ('additional',  r'\b(?:additional|extra)\b',           P('اضافي','اضافيه'), 'إضافيّ', 'الزيادة، زائد، مزيد', 180),
 ('early',       r'\bearly\b',                          P('مبكر','مبكره','مبكرين','مبكرا'), 'مُبكِّر', 'المتقدّمون، السلف، صدر الملّة', 177),
 ('can',         r'\b(?:can|could|cannot)\b',            re.compile(r'\b[وف]?(?:يمكن|يمكنه|يمكنك|يمكنهم|يمكنها|يمكنني|يمكننا|يمكنكم|ممكن|بامكان|بامكانه)\b'), 'يُمكن', 'الفعل بنفسه، كيف يصحّ', 169),
 ('thereis',     r'\bthere (?:is|are|was|were)\b',      V('هناك'), 'هناك', 'الخبر المقدّم: في الدار رجل', 170),
 ('usedto',      r'\bused to\b',                        P('اعتاد','اعتادوا','يعتاد','معتاد'), 'اعتاد أن', 'كان يفعل', 173),
 ('wellknown',   r'\b(?:well known|well-known|very well)\b', P('جيدا'), 'جيّدًا', 'معروف، مشهور، لقد علمت', 169),
 ('when',        r'\bwhen\b',                           V('عندما','حينما'), 'عندما', 'إذا، لمّا، حين', 158),
 ('others',      r'\bothers\b',                         P('اخرين'), 'الآخرين', 'الناس، غيره', 158),
 ('person',      r'\bperson\b',                         P('شخص','الشخص'), 'الشخص', 'مَن، الرجل، أحد', 161),
 ('fail',        r'\bfail(?:s|ed|ing|ure)?\b',          P('فشل','يفشل'), 'فشِل', 'لم يقدر، لم يستطع، ذهبت ريحهم', 149),
 ('mature',      r'\b(?:mature|maturity)\b',            P('نضج','ناضج','ناضجه'), 'نُضج، ناضج', 'رُشد، بلغ أشُدَّه', 219),
 ('wealth',      r'\bwealth\b',                         P('ثروه','ثروات'), 'ثروة', 'المال', 150),
 ('practice',    r'\bpractic(?:e|es|ed|ing)\b',         P('ممارسه','ممارسات','يمارس','تمارس','مارس'), 'مارس، ممارسة', 'العمل، الاستعمال', 111),
 ('justify',     r'\bjustif(?:y|ied|ies|ication)\b',    P('تبرير','مبرر','يبرر','برر'), 'تبرير، مبرّر', 'عذرٌ، سببٌ، تعلّل', 102),
 ('adopt',       r'\badopt(?:s|ed|ing|ion)?\b',         P('تبني','يتبني','تبنت'), 'تبنّى', 'دان به، اتّبع، قال به، تقلّد', 101),
 ('reflect',     r'\breflect(?:s|ed|ing|ion)?\b',       P('يعكس','تعكس','انعكاس','انعكس','ينعكس'), 'يعكس', 'دلّ على، أنبأ عن، ظهر', 86),
 ('feelings',    r'\bfeelings?\b',                      P('مشاعر','شعور'), 'مشاعر', 'ما يجد، الوجد، كظم', 149),
 ('challenge',   r'\bchallenges?\b',                    P('تحدي','تحديات'), 'تحدٍّ', 'الخطوب، الشدائد، المحن', 111),
# ('attitude',    r'\battitudes?\b',                     P('موقف'), 'موقف', 'حالٌ، شأنٌ، تغيّر له', 158),
 ('plan',        r'\bplan(?:s|ned|ning)?\b',            P('خطه','خطط','يخطط','تخطيط'), 'خُطّة، يخطّط', 'التدبير، الكيد، المكر، الحيلة', 131),
]

STOPLEX = set('و ف ب ل ال _ x ك'.split())
AR_DIR_TOK = Counter(); AR_TOTAL = 0; EN_TOTAL = 0
rows = []
for src, ar, ar_norm, ar_lex, en, en_norm in c.execute('select source, ar, ar_norm, ar_lex, en, en_norm from pairs'):
    d = dirs.get(src, 'ar')
    rows.append((src, d, ar or '', ar_norm or '', ar_lex or '', en or '', en_norm or ''))
    if d == 'ar':
        lx = [t for t in (ar_lex or '').split() if t not in STOPLEX]
        AR_DIR_TOK.update(lx); AR_TOTAL += len([t for t in (ar_norm or '').split() if t != '_'])
        EN_TOTAL += len([t for t in (en_norm or '').split() if t != '_'])
LEX_N = sum(AR_DIR_TOK.values())

def has_calque(rx, ar_norm):
    if rx.pattern.startswith('^'):
        return any(rx.match(t) for t in ar_norm.split())
    return bool(rx.search(ar_norm))

def ctok(rx, an):
    return sum(1 for t in an.split() if rx.match(t)) if rx.pattern.startswith('^') else len(rx.findall(an))

def g2(a, b, c_, d_):   # a: count in subset, b: count in rest; c_: subset size, d_: rest size
    e1 = c_ * (a + b) / (c_ + d_); e2 = d_ * (a + b) / (c_ + d_)
    s = 0
    if a: s += a * math.log(a / e1)
    if b: s += b * math.log(b / e2)
    return 2 * s

out = []
for key, en_rx, ar_rx, calque, alts, page in T:
    erx = re.compile(en_rx)
    sub, books_hit = [], Counter()
    calq_in = calq_corpus = 0; en_hits = 0; calq_books = Counter(); calq_tok = 0; calq_in_books = Counter()
    xx_n = xx_c = 0; xx_hits = xx_ctok = 0; ar_ctok = 0
    for src, d, ar, an, al, en, en_n in rows:
        hit = erx.search(en_n)
        if d == 'ar':
            ch = has_calque(ar_rx, an)
            if ch:
                calq_corpus += 1; calq_books[src] += 1
                calq_tok += sum(1 for t in an.split() if ar_rx.match(t)) if ar_rx.pattern.startswith('^') else len(ar_rx.findall(an))
            if hit:
                en_hits += len(erx.findall(en_n))
                sub.append((src, ar, an, al, en)); books_hit[src] += 1
                if ch: calq_in += 1; calq_in_books[src] += 1
                ar_ctok += ctok(ar_rx, an)
        elif hit:
            xx_n += 1; xx_c += has_calque(ar_rx, an)
            xx_hits += len(erx.findall(en_n)); xx_ctok += ctok(ar_rx, an)
    n = len(sub)
    picks = []
    for lem, shown in PICK.get(key, []):
        if lem.startswith('~'):
            rx = re.compile(lem[1:]); has = lambda s_: bool(rx.search(s_[2]))
        else:
            has = lambda s_, l=lem: l in s_[3].split()
        hit_rows = [s_ for s_ in sub if has(s_)]
        p = {'lemma': lem, 'shown': shown, 'rows': len(hit_rows), 'share': round(len(hit_rows) / n, 4) if n else 0}
        if len(picks) < 2 and hit_rows:
            good = [s_ for s_ in hit_rows if 6 <= len(s_[2].split()) <= 28] or hit_rows
            ex = min(good, key=lambda s_: len(s_[1]) + len(s_[4]) / 2)
            p.update({'ex_ar': ex[1][:420], 'ex_en': ex[4][:520], 'ex_src': ex[0]})
        picks.append(p)
    picks.sort(key=lambda p: -p['rows'])
    top = picks
    out.append({'key': key, 'en_rx': en_rx, 'calque': calque, 'alts': alts, 'page': page,
                'rows': n, 'en_hits': en_hits, 'en_pm': round(en_hits / EN_TOTAL * 1e6, 1),
                'calque_rows': calq_in, 'calque_share': round(calq_in / n, 4) if n else None,
                'calque_rows_corpus': calq_corpus, 'calque_pm': round(calq_tok / AR_TOTAL * 1e6, 1), 'calque_books': calq_books.most_common(4), 'calque_in_books': calq_in_books.most_common(4),
                'xx_rows': xx_n, 'xx_calque': xx_c, 'xx_hits': xx_hits, 'xx_calque_tok': xx_ctok, 'calque_tok_in': ar_ctok,
                'books': len(books_hit), 'top': top})
    if 0: print(key, 'corpus', calq_corpus, round(calq_tok / AR_TOTAL * 1e6, 1), calq_books.most_common(3))
    print(f"{key:12} per100 ar={(ar_ctok/en_hits*100 if en_hits else 0):5.1f} xx={(xx_ctok/xx_hits*100 if xx_hits else 0):5.1f} ({xx_hits}) n={n:6} calque_in={calq_in:4} ({(calq_in/n*100 if n else 0):5.1f}%)  xx={xx_c}/{xx_n}  top: " +
          ' '.join(f"{t['shown']}:{t['rows']}" for t in top))

W = json.load(open('/home/claude/build/aranj_words.json'))
for it in out: it['word'] = W.get(it['key'], it['key'])
json.dump({'ar_words': AR_TOTAL, 'en_words': EN_TOTAL, 'items': out}, open(OUT, 'w'), ensure_ascii=False)

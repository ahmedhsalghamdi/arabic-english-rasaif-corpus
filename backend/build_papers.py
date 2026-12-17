"""Raṣāʾif read against two papers by its compiler:
 1. «تحميل اللفظ المتقدّم دلالة الاستعمال المتأخّر» — old Arabic words read in senses they acquired later; Raṣāʾif's English
    translations of Arabic books show the same, pair by pair.
 2. "Translating Collocations" — how the Nahḍa translators rendered English collocations that Arabic now calques.
Writes aranj-papers.json for analysis.html and aranjiyya.html."""
import json, re, sys
sys.path.insert(0, '/home/claude/build')
OUT = sys.argv[1]
H = json.load(open('/home/claude/build/calque_hits.json'))
A = json.load(open('/home/claude/build/anach_hits.json'))
C = json.load(open('/home/claude/build/colloc_hits.json'))
D = re.compile(r'[\u064B-\u0652\u0640]')

def find(t, rx):
    # search ignoring Arabic diacritics; return (start, end) in the original text
    keep = [i for i, ch in enumerate(t) if not D.match(ch)]
    bare = ''.join(t[i] for i in keep)
    m = re.search(rx, bare, re.I) if rx else None
    if not m: return None
    a, b = keep[m.start()], keep[m.end() - 1] + 1
    if re.match(r'[\u0621-\u0652\u0640]', t[a]):   # whole Arabic word
        while a > 0 and re.match(r'[\u0621-\u0652\u0640]', t[a - 1]): a -= 1
        while b < len(t) and re.match(r'[\u0621-\u0652\u0640]', t[b]): b += 1
    else:
        while b < len(t) and t[b].isalpha(): b += 1
    return a, b

def clip(t, rx, n, mark=True):
    t = t.replace('\r', ' ').replace('\n', ' ')
    f = find(t, rx)
    if f and mark: t = t[:f[0]] + '⟦' + t[f[0]:f[1]] + '⟧' + t[f[1]:]
    if len(t) <= n: return t
    pos = f[0] if f else 0
    st = max(0, pos - n // 2); en = min(len(t), st + n); st = max(0, en - n)
    a = t.rfind(' ', 0, st) + 1 if st else 0; b = t.find(' ', en); b = len(t) if b < 0 else b
    return ('… ' if a else '') + t[a:b].strip() + (' …' if b < len(t) else '')

def ex(h, ar_rx, en_rx):
    return {'ar': clip(h['ar'], ar_rx, 240), 'en': clip(h['en'], en_rx, 300), 'src': h['src'], 'seq': h.get('seq')}

# ── 1. the old word in its later sense, as the English translators read it
ANACH = [
 # key in the hit files, which hits to show, Arabic word, English rendering, old sense, late sense (ar, en), from the paper?
 dict(word='خُطّة', en='plan', src=('H', 'plan', [0]), ar_rx='خ[ُ]?ط[ّ]?ة', en_rx=r'plan', paper=True,
      old=('الخَصلةُ والأمرُ والحال', 'a case, an affair, a course'), late=('التدبير', 'a plan')),
 dict(word='غَداء، غَداة', en='lunch', src=('A', 'ghada', [1, 23]), ar_rx='غ[َ]?د[َ]?ا', en_rx=r'lunch', paper=True,
      old=('طعامُ أوّل النهار، والغَداةُ: البُكرة', 'the morning meal; ghadāt is early morning'), late=('طعامُ الظهيرة', 'the midday meal')),
 dict(word='حمارُ الوحش', en='zebra', src=('A', 'himar', [4]), ar_rx='حمار', en_rx=r'zebra', paper=True,
      old=('الحمارُ البرّيّ غيرُ المستأنَس', 'the wild ass, the untamed donkey'), late=('الحمارُ المخطَّط', 'the striped zebra')),
 dict(word='دولة', en='state', src=('A', 'dawla', [2]), ar_rx='دولة', en_rx=r'\bstate\b', paper=True,
      old=('الدَّورةُ والنَّوبةُ في الأمر والغلَبة', 'a turn of fortune, one’s turn in power'), late=('البلادُ يحكمها أهلُ سلطان', 'a state')),
 dict(word='مستبدّ', en='despot', src=('A', 'mustabidd', [0]), ar_rx='مستبد', en_rx=r'despot', paper=True,
      old=('المنفردُ برأيه لا يشاور', 'one who keeps his own counsel, consulting no one'), late=('الطاغيةُ المتجبّر', 'a despot')),
 dict(word='قائمة', en='catalogue', src=('A', 'qaima', [0]), ar_rx='قائمة', en_rx=r'catalogue', paper=True,
      old=('ظاهرةٌ ثابتةٌ مستقرّة', 'standing, established, well known'), late=('ثَبَتٌ تُكتب فيه الأسماء', 'a list')),
 dict(word='مجتمع', en='community', src=('A', 'mujtama', [1]), ar_rx='مجتمع', en_rx=r'communit', paper=True,
      old=('موضعُ الاجتماع', 'the place where people gather'), late=('الناسُ والقومُ والجماعة', 'a community, a society')),
 dict(word='فشل', en='failure', src=('H', 'fail', [0, 2]), ar_rx='فشل', en_rx=r'fail', paper=True,
      old=('الجُبنُ والضعفُ عند اللقاء', 'cowardice, losing heart'), late=('الإخفاقُ وخيبةُ السعي', 'failure')),
 dict(word='قناعة', en='conviction', src=('H', 'conviction', [0, 1]), ar_rx='قناعة', en_rx=r'conviction', paper=False,
      old=('الرضا بالقَسْم', 'contentment with one’s lot'), late=('اليقينُ والاعتقاد', 'conviction')),
 dict(word='حكومة', en='government', src=('A', 'hukuma', [0]), ar_rx='حكومة', en_rx=r'government', paper=False,
      old=('الحُكمُ بين الخصمين', 'judging between two parties'), late=('القائمون بأمر البلاد', 'a government')),
 dict(word='تقليد', en='tradition', src=('A', 'tawarikh', [11]), ar_rx='التّ?قليد', en_rx=r'tradition', paper=False,
      old=('اتّباعُ المجتهد من غير نظر', 'following an authority without inquiry'), late=('ما يتوارثه القومُ من العادات', 'tradition, custom')),
 dict(word='تجاهَل', en='ignored', src=('H', 'ignore', [0]), ar_rx='تَ?جَ?ا', en_rx=r'ignored', paper=False,
      old=('أظهر الجهلَ وهو عالم', 'feigned ignorance'), late=('أعرض عنه', 'ignored')),
 dict(word='إضافيّة', en='additional', src=('H', 'additional', [0]), ar_rx='إضافي', en_rx=r'additional', paper=False,
      old=('نِسبيّة', 'relative'), late=('زائدة', 'additional')),
 dict(word='المشاعر', en='feelings', src=('H', 'feelings', [2]), ar_rx='ومشاعره', en_rx=r'feelings', paper=False,
      old=('الحواسّ', 'the senses'), late=('العواطف', 'feelings')),
]
COUNTS = {'ghada': 'lunch', 'himar': 'zebra', 'fail': 'fail', 'conviction': 'conviction'}
anach = []
for a in ANACH:
    s, k, idx = a['src']
    pool = H[k] if s == 'H' else A[k]
    exs = [ex(pool[i], a['ar_rx'], a['en_rx']) for i in idx]
    # counted only where every such row was read: غداء (one row is غدًا, tomorrow), حمار الوحش, الفشل, القناعة
    keep = {'ghada': [i for i in range(len(pool)) if i != 6], 'himar': list(range(len(pool))), 'fail': list(range(len(pool))), 'conviction': list(range(len(pool)))}.get(k)
    books = sorted(set(pool[i]['src'] for i in keep)) if keep else []
    n = len(keep) if keep else None
    anach.append({'word': a['word'], 'en': a['en'], 'paper': a['paper'], 'old_ar': a['old'][0], 'old_en': a['old'][1],
                  'late_ar': a['late'][0], 'late_en': a['late'][1], 'n': n, 'n_books': len(books) if n else None, 'ex': exs})

# ── 2. English collocations in the Nahḍa translations: what the translator wrote, and what Arabic now writes
COLL = [
 # pattern in colloc_hits, row index, English phrase, the translator's words (as printed), the calque now usual
 ('competent idea', 0, 'give a competent idea', 'يفيد علمًا كافيًا', 'يعطي فكرةً كافية', 'يفيد علما كافيا'),
 ('human society', 0, 'familiar with human society', 'ألِف الناس', 'ألِف المجتمع الإنسانيّ', 'الف الناس'),
 ('human society', 1, 'delight in human society', 'يستأنس بهم', 'يأنس بالمجتمع البشريّ', 'يستانس بهم'),
 ('former conviction', 0, 'my former convictions', 'إقناعاتي الماضية', 'قناعاتي السابقة', 'اقناعاتي الماضية'),
 ('inevitable result', 0, 'an inevitable result', 'الأمر المقدور الذي لا بدّ من وقوعه', 'نتيجة حتميّة', 'الأمر المقدور الذي لا بد من وقوعه'),
 ('give (?:an?|some) idea', 1, 'give an idea of the cost', 'إبداء رأي في نفقات', 'إعطاء فكرة عن التكلفة', 'ابداء رأي في نفقات'),
 ('take(?:n)? into (?:account|consideration)', 0, 'have not been taken into account', 'لم يُعتدّ بها', 'لم تؤخذ في الحسبان', 'لم يعتد بها'),
 ('public opinion', 0, 'conformity to public opinion', 'الانقياد لأهواء الجمهور', 'مسايرة الرأي العامّ', 'الانقياد لأهواء الجمهور'),
 ('mother tongue', 1, 'its mother tongue', 'لغة قومه', 'لغته الأمّ', 'لغة قومه'),
 ('point of view', 2, 'from whatever point of view regarded', 'كيفما تأمّلتها، ومن أيّ الوجوه تدبّرتها', 'من أيّ وجهة نظر', 'ومن أي الوجوه تدبرتها'),
 ('play(?:s|ed)? (?:a|an|the) (?:\\w+ )?(?:part|role)', 2, 'plays the part of a friend', 'تجعل نفسها خليلًا حميمًا', 'تلعب دور الصديق', 'خليلا حميما'),
 ('chain of mountains', 0, 'that mighty chain of mountains', 'جبال البيرنيه', 'سلسلة الجبال العظيمة', 'جبال البيرنيه'),
 ('deep impression', 0, 'made a deep impression on the Emperor', 'حزن الإمبراطور حزنًا شديدًا', 'ترك أثرًا عميقًا في الإمبراطور', 'حزنا شديدا'),
 ('give (?:an?|some) idea', 2, 'give some idea of what met the eyes', 'يفيد في بيان', 'يعطي فكرة عمّا', 'يفيده في بيان'),
 ('civil war', 2, 'civil war was added to the calamities', 'الحرب الأهليّة', 'الحرب الأهليّة', 'الحرب الأهلية'),
 ('chain of mountains', 1, 'a chain of mountains', 'سلسلة من جبال نارية', 'سلسلة جبال', 'سلسلة من جبال'),
]
coll = []
for pat, i, phrase, tr, now, fnd in COLL:
    s, q, a, e = C[pat][i]
    a_ = D.sub('', a)
    lit = tr.replace('ّ', '').replace('ً', '').replace('ُ', '') == now.replace('ّ', '').replace('ً', '')
    coll.append({'phrase': phrase, 'tr': tr, 'now': now, 'literal': 'same' if lit else ('lit2' if pat in ('former conviction',) or i == 1 and pat == 'chain of mountains' else 'free'),
                 'src': s, 'seq': q, 'ar': clip(a, re.escape(fnd), 230), 'en': clip(e, pat, 280)})
json.dump({'anach': anach, 'coll': coll}, open(OUT, 'w'), ensure_ascii=False, indent=0)
print(len(anach), len(coll))
for c in coll: print(c['literal'], c['phrase'], '|', c['ar'][:90])

import json, re, sqlite3, sys
DB = '.wrangler/state/v3/d1/miniflare-D1DatabaseObject/0c21a280f8948177574d558e3463b0c7de8f190e274a19310e880b2dc64134e1.sqlite'
c = sqlite3.connect(DB)
dirs = {s: d for s, d in c.execute('select source, dir from books')}
PRE = r'(?:[وف]?(?:[بلك]|ال|لل|بال|كال|وال)?)'
SUF = r'(?:ا|ه|ها|هم|هما|هن|كم|كما|نا|ي|ك|ات|اتي|اته|اتها|اتهم|ان|ين|ون|يه|يا|يها)?'
def P(*s): return re.compile(r'^' + PRE + '(?:' + '|'.join(s) + ')' + SUF + r'$')
Q = [
 ('dawla',  P('دوله','دول'), r'\bstates?\b'),
 ('mujtama', P('مجتمع','مجتمعهم'), r'\b(?:society|societies|community|communities)\b'),
 ('mustabidd', P('مستبد','مستبدا','مستبدين'), r'\b(?:despot\w*|tyrant\w*|dictator\w*|authoritarian)\b'),
 ('murahiq', P('مراهق','مراهقا','مراهقه'), r'\b(?:adolescen\w*|teen\w*)\b'),
 ('qaima',  P('قايمه'), r'\b(?:list|catalogue|catalog|inventory)\b'),
 ('ghada',  P('غداء','غداوه','غدا','الغداء','غدايه'), r'\blunch\w*\b'),
 ('himar',  re.compile(r'^(?:ال)?(?:حمار|حمر|حمير)$'), r'\bzebra\w*\b'),
 ('qiyam',  P('قيم'), r'\bvalues\b'),
 ('hukuma', P('حكومه'), r'\bgovernments?\b'),
 ('iqtisad', P('اقتصاد'), r'\b(?:econom\w*)\b'),
 ('hizb',   P('حزب','احزاب'), r'\bpart(?:y|ies)\b'),
 ('jumhur', P('جمهور'), r'\b(?:public|masses|populace)\b'),
 ('shab',   P('شعب','شعوب'), r'\bnations?\b'),
 ('watan',  P('وطن','اوطان'), r'\b(?:homeland|nation|motherland|fatherland|country)\b'),
 ('thaqafa',P('ثقافه'), r'\bcultur\w*\b'),
 ('siyasa', P('سياسه'), r'\b(?:politics|policy|policies|political)\b'),
 ('jil',    P('جيل','اجيال'), r'\bgenerations?\b'),
 ('ilm',    P('علماء','العلماء'), r'\bscientists?\b'),
 ('fann',   P('فن','فنون'), r'\b(?:art|arts|artist\w*)\b'),
 ('taqaddum', P('تقدم'), r'\bprogress\w*\b'),
 ('mustawa', P('مستوي'), r'\blevel\b'),
 ('jarida', P('جريده','جرايد'), r'\b(?:newspaper\w*|journal\w*|register)\b'),
 ('madrasa', P('مدرسه','مدارس'), r'\bschools?\b'),
 ('ijtima', P('اجتماع','اجتماعي','اجتماعيه'), r'\b(?:social|society|meeting)\b'),
 ('ra_is',  P('رييس'), r'\bpresident\w*\b'),
 ('bitaqa', P('بطاقه'), r'\bcards?\b'),
 ('sayyara', P('سياره'), r'\b(?:car|cars|automobile)\b'),
 ('ihtilal', P('احتلال'), r'\boccupation\b'),
 ('ratib',  P('راتب','رواتب'), r'\bsalar\w*\b'),
 ('ishtirak', P('اشتراكي','اشتراكيه'), r'\bsocialis\w*\b'),
 ('mufakkir', P('مفكر','مفكرين'), r'\bthinkers?\b'),
 ('mabda', P('مبدا','مبادي'), r'\bprinciples?\b'),
 ('nizam', P('نظام'), r'\bsystems?\b'),
 ('nashat', P('نشاط'), r'\bactiv\w*\b'),
 ('sulta', P('سلطه'), r'\bauthorit\w*\b'),
 ('ilam', P('اعلام'), r'\bmedia\b'),
 ('mustaqbal', P('مستقبل'), r'\bfuture\b'),
 ('mawdui', P('موضوع','موضوعي'), r'\b(?:topic|subject|objective)\b'),
 ('ijra', P('اجراء','اجراءات'), r'\b(?:procedure|measures?)\b'),
 ('tajriba', P('تجربه','تجارب'), r'\bexperiment\w*\b'),
 ('hadara', P('حضاره'), r'\bcivili[sz]ation\w*\b'),
 ('tawarikh', P('تقليد','تقاليد'), r'\btraditions?\b'),
]
out = {}
rows = list(c.execute('select source, seq, ar, ar_norm, en from pairs'))
for key, arx, erx in Q:
    er = re.compile(erx, re.I); hits = []
    for src, seq, ar, an, en in rows:
        if dirs.get(src, 'ar') != 'ar': continue
        if not er.search(en or ''): continue
        toks = (an or '').split()
        idx = [j for j, t in enumerate(toks) if arx.match(t)]
        if not idx: continue
        hits.append({'src': src, 'seq': seq, 'ar': ar, 'en': en})
    out[key] = hits
    print(key, len(hits))
json.dump(out, open('anach_hits.json', 'w'), ensure_ascii=False)

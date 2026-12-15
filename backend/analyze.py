"""Rasaif — Arabic analysis stage.
Reads every CSV in a folder (columns: id, ar, en — in any order), and writes one JSON line per pair:
  {source, seq, ar, en, ar_norm, ar_lex, ar_root}
The three ar_* fields hold exactly one token per whitespace token of `ar` ('_' when a token has no letters),
so the server can mark the matching words in the original text precisely.
Also writes words.json: normalized form -> [lex, root], used to analyse search queries the same way.
Usage: python3 -I analyze.py <csv_folder> <out_dir>
"""
import csv, json, os, re, sys, unicodedata
from collections import Counter, defaultdict
from camel_tools.disambig.mle import MLEDisambiguator

DIAC = re.compile(r'[ؐ-ًؚ-ٰٟۖ-ۭـ]')
NON_AR = re.compile(r'[^ء-غف-يٱؐ-ًؚ-ٰٟ]')

def norm(s):
    s = DIAC.sub('', s)
    s = re.sub('[أإآٱ]', 'ا', s)
    return s.replace('ى', 'ي').replace('ة', 'ه').replace('ؤ', 'و').replace('ئ', 'ي')

def root_fmt(r, lex):
    if not r or r in ('O', 'NTWS', 'PUNC', 'DIGIT', 'FOREIGN'):
        return lex
    return r.replace('.', '').replace('#', 'x')

PREFIXES = ['وبال', 'وكال', 'فبال', 'وال', 'فال', 'بال', 'كال', 'ولل', 'لل', 'ال', 'و', 'ف', 'ب', 'ل', 'ك']
SUFFIXES = ['كما', 'هما', 'تما', 'ها', 'هم', 'هن', 'كم', 'كن', 'نا', 'ون', 'ين', 'ات', 'ان', 'ه', 'ي', 'ك']
def light(w):
    for p in PREFIXES:
        if w.startswith(p) and len(w) - len(p) >= 3:
            w = w[len(p):]; break
    for s in SUFFIXES:
        if w.endswith(s) and len(w) - len(s) >= 3:
            w = w[:-len(s)]; break
    return w

def has_ar(s): return sum(1 for ch in s if '؀' <= ch <= 'ۿ')

def read_book(path):
    with open(path, encoding='utf-8-sig', newline='') as f:
        rows = [r for r in csv.reader(f) if any(c.strip() for c in r)]
    if not rows: return []
    head = [h.strip().lower() for h in rows[0]]
    body = rows[1:] if not any(has_ar(h) for h in rows[0]) and not rows[0][0].strip().isdigit() else rows
    sample = body[:200]
    ncol = max(len(r) for r in sample)
    # pick the Arabic column and the English column by content, not by header
    score = [sum(has_ar(r[i]) for r in sample if i < len(r)) for i in range(ncol)]
    ar_i = max(range(ncol), key=lambda i: score[i])
    lat = [sum(1 for r in sample if i < len(r) and re.search('[A-Za-z]{3}', r[i])) for i in range(ncol)]
    en_i = max((i for i in range(ncol) if i != ar_i), key=lambda i: lat[i])
    id_i = next((i for i in range(ncol) if i not in (ar_i, en_i)), None)
    out = []
    for n, r in enumerate(body, 1):
        ar = r[ar_i].strip() if ar_i < len(r) else ''
        en = r[en_i].strip() if en_i < len(r) else ''
        if not ar and not en: continue
        seq = n
        if id_i is not None and id_i < len(r) and r[id_i].strip().isdigit():
            seq = int(r[id_i].strip())
        out.append((seq, ar, en))
    # keep order, guarantee unique increasing seq
    seen = set(); fixed = []
    for i, (seq, ar, en) in enumerate(out, 1):
        if seq in seen: seq = i
        seen.add(seq); fixed.append((seq, ar, en))
    fixed.sort(key=lambda x: x[0])
    return [(i, ar, en) for i, (_, ar, en) in enumerate(fixed, 1)]   # dense 1..n for reading & context

def main(folder, outdir):
    os.makedirs(outdir, exist_ok=True)
    mle = MLEDisambiguator.pretrained()
    cache = {}
    form_counts = defaultdict(Counter)
    files = sorted(f for f in os.listdir(folder) if f.lower().endswith('.csv'))
    report = []
    with open(os.path.join(outdir, 'pairs.jsonl'), 'w', encoding='utf-8') as out:
        for fn in files:
            source = unicodedata.normalize('NFC', fn[:-4])
            rows = read_book(os.path.join(folder, fn))
            report.append((source, len(rows)))
            for seq, ar, en in rows:
                toks = ar.split()
                cores = [NON_AR.sub('', t) for t in toks]
                idx = [i for i, c in enumerate(cores) if c]
                lex = ['_'] * len(toks); root = ['_'] * len(toks); nrm = ['_'] * len(toks)
                if idx:
                    words = [cores[i] for i in idx]
                    key = ' '.join(words)
                    d = cache.get(key) if len(cache) < 400000 else None
                    if d is None:
                        d = mle.disambiguate(words)
                        d = [(x.analyses[0].analysis if x.analyses else {}) for x in d]
                        if len(cache) < 400000: cache[key] = d
                    for j, i in enumerate(idx):
                        a = d[j]; n = norm(cores[i])
                        lx = norm(a.get('lex', '')) if a else ''
                        if not lx or a.get('pos') == 'noun_prop' and lx == n:
                            lx = light(n)           # unknown to the analyser: fall back to light stemming
                        rt = root_fmt(a.get('root'), lx) if a else lx
                        nrm[i] = n; lex[i] = lx; root[i] = rt
                        form_counts[n][(lx, rt)] += 1
                out.write(json.dumps({'source': source, 'seq': seq, 'ar': ar, 'en': en,
                    'ar_norm': ' '.join(nrm), 'ar_lex': ' '.join(lex), 'ar_root': ' '.join(root)}, ensure_ascii=False) + '\n')
            print(f'{source}: {len(rows)}', flush=True)
    words = {}
    for form, c in form_counts.items():
        (lx, rt), _ = c.most_common(1)[0]
        words[form] = [lx, rt]
    # a bare lemma typed as a query must find itself
    for form, (lx, rt) in list(words.items()):
        words.setdefault(lx, [lx, rt])
    json.dump(words, open(os.path.join(outdir, 'words.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    json.dump(report, open(os.path.join(outdir, 'report.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    print('books', len(report), 'pairs', sum(n for _, n in report), 'forms', len(words))

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])

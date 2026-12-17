"""Rasaif — a parallel .docx (one table: Arabic beside its translation) to the corpus CSV (id, ar, en).
Finds the Arabic column by its letters, drops the header row and the "no counterpart" placeholder,
joins line breaks inside a cell, and keeps a row with one side empty (the other side is still read).
Usage: python3 -I docx2csv.py <out.csv> <in1.docx> [<in2.docx> …]   (several files make one book, in order)"""
import csv, re, sys
from docx import Document
EMPTY = re.compile(r'^\s*\[?\s*لا مقابل في هذا الجانب\s*\]?\s*$')
AR = re.compile(r'[\u0600-\u06FF]')
HEAD = re.compile(r'^(النص العربي|العربية|English|Français)', re.I)
def clean(s):
    s = '' if EMPTY.match(s or '') else (s or '')
    return re.sub(r'\s+', ' ', s.replace('[لا مقابل في هذا الجانب]', '')).strip()
out, files = sys.argv[1], sys.argv[2:]
rows = []
for f in files:
    t = Document(f).tables[0]
    cells = [[c.text for c in r.cells] for r in t.rows]
    # the Arabic column: the one with the larger share of Arabic letters
    score = [sum(len(AR.findall(r[i])) / (len(r[i]) + 1) for r in cells if i < len(r)) for i in range(2)]
    a, e = (0, 1) if score[0] >= score[1] else (1, 0)
    for k, r in enumerate(cells):
        if len(r) < 2: continue
        if k == 0 and HEAD.match(r[a].strip()) and HEAD.match(r[e].strip()): continue
        ar, en = clean(r[a]), clean(r[e])
        if ar or en: rows.append((ar, en))
with open(out, 'w', newline='') as fh:
    w = csv.writer(fh); w.writerow(['id', 'ar', 'en'])
    for i, (ar, en) in enumerate(rows, 1): w.writerow([i, ar, en])
print(out.split('/')[-1], len(rows), 'pairs;', sum(1 for a, e in rows if not a), 'without Arabic;', sum(1 for a, e in rows if not e), 'without translation')
